"""M0.1 Ken French file & vintage pinning (MANDATORY item). Header-only access: for each downloaded CSV this script
records filename, URL, SHA-256 (zip and inner CSV), download timestamp (UTC), the header text lines (non-data lines),
the vintage line, and per-section first/last DATE STAMPS ONLY (first token of each data row). No return value is parsed,
kept, summarised or printed. Output: m01/kf_pinning.json (+ raw files under raw/kf/<UTC date>/).
Usage: python m01/kf_pin.py"""
import os, re, io, sys, json, hashlib, zipfile, datetime as dt, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
LIB = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"
ROOT = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/"
UA = {"User-Agent": "calibration-research norbert@loop.local"}
# wanted datasets, matched against the hrefs actually present on the data library page (names are NOT assumed)
WANT = [("ff3_monthly", r"F-F_Research_Data_Factors_CSV\.zip$"),
        ("ff3_daily", r"F-F_Research_Data_Factors_daily_CSV\.zip$"),
        ("ff5_2x3_monthly", r"F-F_Research_Data_5_Factors_2x3_CSV\.zip$"),
        ("ff5_2x3_daily", r"F-F_Research_Data_5_Factors_2x3_daily_CSV\.zip$"),
        ("mom_monthly", r"F-F_Momentum_Factor_CSV\.zip$"),
        ("mom_daily", r"F-F_Momentum_Factor_daily_CSV\.zip$"),
        ("ind48_monthly", r"48_Industry_Portfolios_CSV\.zip$"),
        ("ind48_daily", r"48_Industry_Portfolios_daily_CSV\.zip$"),
        ("ind49_monthly", r"49_Industry_Portfolios_CSV\.zip$"),
        ("ind49_daily", r"49_Industry_Portfolios_daily_CSV\.zip$"),
        ("prior_12_2_10port_monthly", r"10_Portfolios_Prior_12_2_CSV\.zip$"),
        ("prior_12_2_10port_daily", r"10_Portfolios_Prior_12_2_Daily_CSV\.zip$")]
DATE_RE = re.compile(r"^\s*(\d{4}|\d{6}|\d{8})\s*,")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def header_scan(text):
    """Return header lines (lines that are not data rows) and per-section first/last date stamps. A section starts at
    the header line preceding a run of data rows; only the first comma-separated token of data rows is read."""
    sections, header_lines, cur = [], [], None
    for i, line in enumerate(text.splitlines(), 1):
        m = DATE_RE.match(line)
        if m:
            if cur is None:
                cur = dict(title=(header_lines[-2]["text"] if len(header_lines) >= 2 and header_lines[-1]["text"].startswith(",") else
                                  header_lines[-1]["text"] if header_lines else ""),
                           column_header_line=header_lines[-1]["line"] if header_lines else None,
                           first_date=m.group(1), first_line=i, n_rows=0)
                sections.append(cur)
            cur["last_date"], cur["last_line"] = m.group(1), i
            cur["n_rows"] += 1
        else:
            cur = None
            s = line.strip()
            if s:
                header_lines.append(dict(line=i, text=s[:300]))
    return header_lines, sections


def main():
    now = dt.datetime.now(dt.timezone.utc)
    day = now.strftime("%Y-%m-%d")
    out_dir = os.path.join(BASE, "raw", "kf", day)
    os.makedirs(out_dir, exist_ok=True)
    page = get(LIB)
    page_sha = hashlib.sha256(page).hexdigest()
    open(os.path.join(out_dir, "data_library.html"), "wb").write(page)
    hrefs = sorted(set(re.findall(r'href="([^"]+_CSV\.zip)"', page.decode("latin-1"), flags=re.I)))
    rec = dict(library_url=LIB, library_html_sha256=page_sha, fetched_utc=now.isoformat(timespec="seconds"),
               n_csv_zip_links_on_page=len(hrefs), files={}, missing=[])
    for key, pat in WANT:
        hit = [h for h in hrefs if re.search(pat, h.split("/")[-1], flags=re.I)]
        if len(hit) != 1:
            rec["missing"].append(dict(key=key, pattern=pat, matches=hit)); continue
        url = hit[0] if hit[0].startswith("http") else ROOT + hit[0]
        ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        data = get(url)
        fn = url.split("/")[-1]
        open(os.path.join(out_dir, fn), "wb").write(data)
        z = zipfile.ZipFile(io.BytesIO(data))
        inner = []
        for n in z.namelist():
            raw = z.read(n)
            text = raw.decode("latin-1")
            hl, secs = header_scan(text)
            inner.append(dict(name=n, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw),
                              zip_datetime="%04d-%02d-%02d %02d:%02d:%02d" % z.getinfo(n).date_time,
                              header_lines=hl, sections=secs,
                              vintage_lines=[h for h in hl if re.search(r"CRSP database|created by", h["text"], re.I)],
                              rf_lines=[h for h in hl if re.search(r"Ibbotson|ICE|T-?Bill|Treasury", h["text"], re.I)]))
        rec["files"][key] = dict(href=hit[0], url=url, filename=fn, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                                 downloaded_utc=ts, http_last_modified=None, inner=inner)
    json.dump(rec, open(os.path.join(HERE, "kf_pinning.json"), "w"), indent=1)
    print("files", len(rec["files"]), "missing", [m["key"] for m in rec["missing"]])
    for k, v in rec["files"].items():
        for i in v["inner"]:
            print(k, v["filename"], v["sha256"][:16], i["name"], "| vintage:", [h["text"] for h in i["vintage_lines"]][:1],
                  "| sections:", [(s["title"][:40], s["first_date"], s["last_date"]) for s in i["sections"]][:3], "| rf lines:", len(i["rf_lines"]))
    return 0 if rec["files"] else 2


if __name__ == "__main__":
    sys.exit(main())
