"""t116u data pinning (FRED + external free datasets). Downloads to raw/ext/<UTC date>/, records URL, file name,
SHA-256, size, download time (UTC and Europe/Bucharest), and HEADER-ONLY metadata: header line / column names / sheet
names and the first and last DATE stamps. No return or value column is read or summarised (pre-freeze rule).
Usage: python -m m01.data_pin_t116u <out.json>"""
import csv, datetime as dt, hashlib, io, json, os, sys, urllib.request, zipfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); BASE = os.path.dirname(HERE)
FRED = ["DGS10", "DGS3MO", "TB3MS", "T10Y2Y", "T10Y3M", "CPIAUCSL", "UNRATE", "INDPRO", "BAA", "AAA", "FEDFUNDS",
        "WALCL", "USREC", "VIXCLS"]
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s"
EXT = [
    ("shiller_ie_data", "https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/downloads/249997aa-1eef-4237-93ec-2d319f7881ab/ie_data.xls?ver=1794837439406", "ie_data.xls", "xls"),
    ("goyal_welch_zafirov_2025", "https://drive.google.com/uc?export=download&id=17mw_IpaiLFDrGnrPRQ2o1ugV5nJsZuD1", "GoyalWelch_data_up_to_2025.xlsx", "xlsx"),
    ("osap_signaldoc", "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/SignalDoc.csv", "OSAP_SignalDoc.csv", "csvdoc"),
    ("osap_release_notes", "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/Release%20Notes%202026.10.md", "OSAP_Release_Notes_2026.10.md", "text"),
    ("osap_predictor_ls_wide", "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/Portfolios/Full%20Sets%20OP/PredictorLSretWide.parquet", "OSAP_PredictorLSretWide.parquet", "parquet"),
    ("osap_predictor_ports_full", "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/Portfolios/Full%20Sets%20OP/PredictorPortsFull.parquet", "OSAP_PredictorPortsFull.parquet", "parquet"),
    ("osap_placebo_ports_full", "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/Portfolios/Full%20Sets%20OP/PlaceboPortsFull.parquet", "OSAP_PlaceboPortsFull.parquet", "parquet"),
    ("jkp_usa_all_factors_monthly_vw_cap", "https://jkpfactors-data.s3.amazonaws.com/public/%5Busa%5D_%5Ball_factors%5D_%5Bmonthly%5D_%5Bvw_cap%5D.zip", "jkp_usa_all_factors_monthly_vw_cap.zip", "zipcsv"),
]
PROBES = [("alfred_graph_csv_no_key", "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=UNRATE"),
          ("fred_api_no_key", "https://api.stlouisfed.org/fred/series/observations?series_id=UNRATE&file_type=json")]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (calibration data pinning)"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, r.headers.get("Content-Type"), r.read()


def scan_csv_dates(text, date_col=0):
    rows = [l for l in text.splitlines() if l.strip()]
    return dict(header=rows[0], first_date=rows[1].split(",")[date_col], last_date=rows[-1].split(",")[date_col],
                n_rows=len(rows) - 1)


def scan(kind, path):
    if kind == "xls":
        import xlrd
        wb = xlrd.open_workbook(path, on_demand=True); out = dict(sheets=wb.sheet_names())
        sh = wb.sheet_by_name("Data") if "Data" in wb.sheet_names() else wb.sheet_by_index(0)
        colA = [sh.cell_value(r, 0) for r in range(sh.nrows)]
        dates = [c for c in colA if isinstance(c, float) and 1800 < c < 2100]
        out.update(header_rows=[[str(sh.cell_value(r, c)) for c in range(min(sh.ncols, 25))] for r in range(min(8, sh.nrows))],
                   first_date=dates[0] if dates else None, last_date=dates[-1] if dates else None, date_col="A (yyyy.mm)")
        return out
    if kind == "xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True); out = dict(sheets=wb.sheetnames, per_sheet={})
        for s in wb.sheetnames:
            ws = wb[s]; first = last = None; header = None
            for i, row in enumerate(ws.iter_rows(min_col=1, max_col=1, values_only=True)):
                v = row[0]
                if i == 0:
                    continue
                if v is not None:
                    first = v if first is None else first; last = v
            header = [c for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
            out["per_sheet"][s] = dict(header=[str(h) for h in header], first_date=str(first), last_date=str(last))
        return out
    if kind == "parquet":
        import pyarrow.parquet as pq
        f = pq.ParquetFile(path); cols = f.schema_arrow.names
        dc = "date" if "date" in cols else ("yyyymm" if "yyyymm" in cols else None)
        out = dict(columns=cols, n_rows=f.metadata.num_rows)
        if dc:
            d = f.read(columns=[dc]).column(0).to_pylist()
            out.update(date_col=dc, first_date=str(min(d)), last_date=str(max(d)))
        return out
    if kind == "zipcsv":
        z = zipfile.ZipFile(path); names = z.namelist(); n = [x for x in names if x.endswith(".csv")][0]
        with z.open(n) as fh:
            rd = csv.reader(io.TextIOWrapper(fh, encoding="utf-8")); hdr = next(rd); di = hdr.index("date")
            ds = [row[di] for row in rd]
        z.close()
        return dict(inner=names, header=hdr, date_col="date", first_date=min(ds), last_date=max(ds), n_rows=len(ds))
    if kind == "csvdoc":
        with open(path, encoding="utf-8", errors="replace") as fh:
            rows = list(csv.reader(fh))
        return dict(header=rows[0], n_rows=len(rows) - 1, note="signal documentation (metadata, no returns)")
    if kind == "text":
        with open(path, encoding="utf-8", errors="replace") as fh:
            return dict(first_lines=fh.read().splitlines()[:5])
    raise ValueError(kind)


def main(out):
    now = dt.datetime.now(dt.timezone.utc); day = now.strftime("%Y%m%d")
    d_fred = os.path.join(BASE, "raw", "fred", day); d_ext = os.path.join(BASE, "raw", "ext", day)
    os.makedirs(d_fred, exist_ok=True); os.makedirs(d_ext, exist_ok=True)
    rec = dict(created_utc=now.isoformat(), fred={}, ext={}, probes={}, failures=[])
    for sid in FRED:
        url = FRED_URL % sid
        try:
            st, ct, b = get(url); p = os.path.join(d_fred, sid + ".csv"); open(p, "wb").write(b)
            t = dt.datetime.now(dt.timezone.utc)
            rec["fred"][sid] = dict(url=url, file=os.path.relpath(p, BASE), sha256=hashlib.sha256(b).hexdigest(), bytes=len(b),
                                    http=st, content_type=ct, downloaded_utc=t.isoformat(),
                                    downloaded_bucharest=t.astimezone(ZoneInfo("Europe/Bucharest")).isoformat(),
                                    **scan_csv_dates(b.decode("utf-8")))
        except Exception as e:
            rec["failures"].append([sid, repr(e)[:200]])
    for key, url, fn, kind in EXT:
        try:
            st, ct, b = get(url); p = os.path.join(d_ext, fn); open(p, "wb").write(b)
            t = dt.datetime.now(dt.timezone.utc)
            r = dict(url=url, file=os.path.relpath(p, BASE), sha256=hashlib.sha256(b).hexdigest(), bytes=len(b), http=st,
                     content_type=ct, downloaded_utc=t.isoformat(),
                     downloaded_bucharest=t.astimezone(ZoneInfo("Europe/Bucharest")).isoformat())
            try:
                r["header_scan"] = scan(kind, p)
            except Exception as e:
                r["header_scan_error"] = repr(e)[:300]
            rec["ext"][key] = r
        except Exception as e:
            rec["failures"].append([key, repr(e)[:200]])
    for key, url in PROBES:
        try:
            st, ct, b = get(url); rec["probes"][key] = dict(url=url, http=st, content_type=ct, first_200_bytes=b[:200].decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            rec["probes"][key] = dict(url=url, http=e.code, body_200=e.read()[:200].decode("utf-8", "replace"))
        except Exception as e:
            rec["probes"][key] = dict(url=url, error=repr(e)[:200])
    with open(out, "w") as fh:
        json.dump(rec, fh, indent=1, default=str)
    print("fred", len(rec["fred"]), "ext", len(rec["ext"]), "failures", rec["failures"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
