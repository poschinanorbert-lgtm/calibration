"""Slice 1A-2 step 4a (bulk): download SEC Financial Statement and Notes data sets 2012q1..2019q4 (cached, SHA-256 in
source_doc) and extract every dei:TradingSymbol row (txt.tsv) joined to sub.tsv into raw\\sec_fsn\\<q>\\trading_symbol.tsv,
then load table fsn_trading_symbol. Value kept raw; ticker_norm = upper-case if it looks like a ticker, else NULL.
Usage: python fsn_bulk.py [download|load]"""
import os, sys, csv, io, re, zipfile
import spine_db as S
import sec_fetch as F

csv.field_size_limit(10**9)
QS = ["%dq%d" % (y, q) for y in range(2012, 2020) for q in range(1, 5)]
URL = "https://www.sec.gov/files/dera/data/financial-statement-notes-data-sets/%s_notes.zip"
TICKER_RX = re.compile(r"^[A-Za-z]{1,5}(?:[.\-][A-Za-z]{1,2})?$")


def extract(q, zp, out):
    z = zipfile.ZipFile(zp)
    sub = {}
    with z.open("sub.tsv") as f:
        for r in csv.DictReader(io.TextIOWrapper(f, "utf-8", errors="replace"), delimiter="\t"):
            sub[r["adsh"]] = (r["cik"], r["form"], r["filed"], r["period"])
    n = 0
    with z.open("txt.tsv") as f, open(out + ".part", "w", encoding="utf-8", newline="") as g:
        w = csv.writer(g, delimiter="\t")
        w.writerow(["quarter", "adsh", "cik", "form", "filed", "period", "value"])
        rd = csv.reader(io.TextIOWrapper(f, "utf-8", errors="replace"), delimiter="\t")
        hdr = next(rd)
        ia, it, iv = hdr.index("adsh"), hdr.index("tag"), hdr.index("value")
        for r in rd:
            if len(r) > iv and r[it] == "TradingSymbol" and r[ia] in sub:
                w.writerow([q, r[ia]] + list(sub[r[ia]]) + [r[iv].strip()])
                n += 1
    os.replace(out + ".part", out)
    return n


def download():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    for q in QS:
        d = os.path.join(S.BASE, "raw", "sec_fsn", q)
        os.makedirs(d, exist_ok=True)
        out = os.path.join(d, "trading_symbol.tsv")
        if os.path.exists(out):
            print(S.now_utc(), q, "already extracted", flush=True); continue
        zp = F.download(con, d, "%s_notes.zip" % q, URL % q, "sec_fsn_notes")
        n = extract(q, zp, out)
        print(S.now_utc(), q, "zip MB %.1f" % (os.path.getsize(zp) / 1e6), "TradingSymbol rows", n, flush=True)


def load():
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    con.executescript("DROP TABLE IF EXISTS fsn_trading_symbol; CREATE TABLE fsn_trading_symbol(quarter TEXT, adsh TEXT, cik INTEGER, form TEXT, "
                      "filed TEXT, period TEXT, value TEXT, ticker_norm TEXT, PRIMARY KEY(adsh, value))")
    tot = 0
    for q in QS:
        p = os.path.join(S.BASE, "raw", "sec_fsn", q, "trading_symbol.tsv")
        if not os.path.exists(p):
            print("missing", q); continue
        with open(p, encoding="utf-8") as f:
            rows = [(r["quarter"], r["adsh"], int(r["cik"]), r["form"], "%s-%s-%s" % (r["filed"][:4], r["filed"][4:6], r["filed"][6:8]),
                     r["period"], r["value"], r["value"].upper() if TICKER_RX.match(r["value"]) else None)
                    for r in csv.DictReader(f, delimiter="\t")]
        con.executemany("INSERT OR IGNORE INTO fsn_trading_symbol VALUES(?,?,?,?,?,?,?,?)", rows)
        tot += len(rows)
    con.commit()
    print("loaded", tot, "rows;", con.execute("SELECT COUNT(DISTINCT cik), SUM(ticker_norm IS NULL), SUM(value=lower(value) AND value!=upper(value)) FROM fsn_trading_symbol").fetchone(),
          "(distinct CIKs, non-ticker-looking values, all-lowercase values)")


if __name__ == "__main__":
    download() if (sys.argv[1:] or ["download"])[0] == "download" else load()
