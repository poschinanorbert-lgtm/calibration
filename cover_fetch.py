"""Slice 1A-2 step 4b/4c: historical tickers from the 10-K cover page (first 32 KB of the primary document only).
Modes: python cover_fetch.py pilot | rest | kat
- Targets: eligible CIK-years (formation 2013-2019, latest 10-K filed 2012-2019) whose CIK has no current single verified ticker.
- Range: bytes=0-32767; if ignored, stream and stop at 32 KB. SEC UA, <= ~7 req/s, cached in raw\\cover32k\\ + SHA-256 in source_doc.
- Parsed tickers are tagged source='cover_html_inferred'."""
import os, sys, re, json, time, random, zipfile, html as H
import requests
import spine_db as S

UA = {"User-Agent": "Norbert Stahl norbert@loop.local"}
LIMIT = 32768
SLEEP = 0.14
DAY = "2026-11-30"
STOP = {"NYSE", "NASDAQ", "AMEX", "OTC", "THE", "INC", "CORP", "LLC", "LP", "N", "A", "I", "NONE", "NA", "USD", "MKT", "ARCA", "CIK", "SEC", "US", "USA"}
EXCH = r"(?:NYSE\s*(?:MKT|American|Arca|Amex)?|NASDAQ(?:\s*(?:GS|GM|CM|Global\s+Select\s+Market|Global\s+Market|Capital\s+Market))?|Nasdaq(?:\s*(?:GS|GM|CM))?|AMEX|OTC\s*(?:QB|QX|BB|Markets|Pink)?|OTCQB|OTCQX|OTCBB)"
TK = r"([A-Z]{1,5}(?:[.\-][A-Z]{1,2})?)"
PATTERNS = [
    ("paren_exchange", re.compile(r"\(\s*" + EXCH + r"\s*:\s*" + TK + r"\s*\)")),
    ("trading_symbol_label", re.compile(r"Trading\s+Symbol(?:\(s\)|s)?\s*[:\-]?\s+" + TK + r"(?![A-Za-z])")),
    ("under_the_symbol", re.compile(r"(?:under|with)\s+the\s+(?:trading\s+|ticker\s+)?symbol\s*[\"\u201c'\u2018]?" + TK + r"[\"\u201d'\u2019]?(?![A-Za-z])")),
    ("symbol_colon", re.compile(r"\b(?:Ticker\s+)?Symbol\s*:\s*" + TK + r"(?![A-Za-z])")),
]
SCHEMA = """CREATE TABLE IF NOT EXISTS cover_ticker(accn TEXT PRIMARY KEY, cik INTEGER, form_year INTEGER, filing_date TEXT, url TEXT,
  http_status INTEGER, bytes INTEGER, range_honored INTEGER, sha256 TEXT, ticker TEXT, pattern TEXT, snippet TEXT, source TEXT, batch TEXT, error TEXT)"""


def to_text(b):
    t = b.decode("utf-8", "replace")
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    t = H.unescape(t).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t)


def parse(text):
    """First pattern (in order) with a non-stopword ticker. Returns (ticker, pattern, snippet) or (None, None, None)."""
    for name, rx in PATTERNS:
        for m in rx.finditer(text):
            tk = m.group(1)
            if tk.upper() in STOP:
                continue
            a, b = max(0, m.start() - 80), min(len(text), m.end() + 40)
            return tk, name, text[a:b].strip()
    return None, None, None


def fetch(url, path):
    if os.path.exists(path):
        with open(path, "rb") as f:
            return 200, f.read(), None
    r = requests.get(url, headers=dict(UA, Range="bytes=0-%d" % (LIMIT - 1)), stream=True, timeout=60)
    buf = b""
    for chunk in r.iter_content(8192):
        buf += chunk
        if len(buf) >= LIMIT:
            break
    r.close()
    buf = buf[:LIMIT]
    time.sleep(SLEEP)
    if r.status_code in (200, 206):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(buf)
    return r.status_code, buf, r.status_code == 206


def primary_docs(ciks):
    z = zipfile.ZipFile(os.path.join(S.BASE, "raw", "sec", DAY, "submissions.zip"))
    names = set(z.namelist())
    out = {}

    def take(cols):
        for a, d in zip(cols.get("accessionNumber", []), cols.get("primaryDocument", [])):
            out[a] = d
    for cik in ciks:
        n = "CIK%010d.json" % cik
        if n not in names:
            continue
        d = json.loads(z.read(n))
        take(d.get("filings", {}).get("recent", {}))
        for f in d.get("filings", {}).get("files", []):
            if f.get("name") in names:
                take(json.loads(z.read(f["name"])))
    return out


def targets(con):
    import sec_coverage as C
    th = con.execute("SELECT cik, COUNT(DISTINCT ticker), SUM(status!='ok') FROM ticker_history_rec GROUP BY cik").fetchall()
    one_ok = {c for c, n, bad in th if n == 1 and not bad}
    t = {}
    for y in range(2013, 2020):
        _, e = C.universe(con, y)
        for r in e.itertuples():
            if int(r.cik) not in one_ok and "2012-01-01" <= r.filing_date <= "2019-12-31":
                t[r.accn] = (int(r.cik), r.filing_date)
    return t


def run(con, items, batch, docs):
    n = hit = 0
    for accn, (cik, fd) in items:
        if con.execute("SELECT 1 FROM cover_ticker WHERE accn=? AND error IS NULL", (accn,)).fetchone():
            continue
        doc = docs.get(accn)
        url = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, accn.replace("-", ""), doc) if doc else None
        row = dict(accn=accn, cik=cik, form_year=int(fd[:4]), filing_date=fd, url=url, http_status=None, bytes=0, range_honored=None,
                   sha256=None, ticker=None, pattern=None, snippet=None, source=None, batch=batch, error=None)
        try:
            if not doc:
                raise RuntimeError("no primaryDocument")
            p = os.path.join(S.BASE, "raw", "cover32k", accn + "_" + os.path.basename(doc))
            st, b, rng = fetch(url, p)
            row.update(http_status=st, bytes=len(b), range_honored=None if rng is None else int(rng))
            if st in (200, 206):
                row["sha256"] = S.sha256_bytes(b)
                con.execute("INSERT OR IGNORE INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                            (url, S.now_utc()[:10], row["sha256"], os.path.relpath(p, S.BASE), "sec_10k_cover_32k"))
                tk, pat, snip = parse(to_text(b))
                if tk:
                    row.update(ticker=tk, pattern=pat, snippet=snip, source="cover_html_inferred")
                    hit += 1
            else:
                row["error"] = "HTTP %s" % st
        except Exception as ex:
            row["error"] = repr(ex)[:300]
        con.execute("INSERT OR REPLACE INTO cover_ticker VALUES(:accn,:cik,:form_year,:filing_date,:url,:http_status,:bytes,:range_honored,"
                    ":sha256,:ticker,:pattern,:snippet,:source,:batch,:error)", row)
        con.commit()
        n += 1
        if n % 250 == 0:
            print(S.now_utc(), batch, n, "hits", hit, flush=True)
    return n, hit


def summary(con, batch=None):
    q = "SELECT form_year, COUNT(*), SUM(ticker IS NOT NULL), SUM(error IS NOT NULL), SUM(range_honored=1) FROM cover_ticker %s GROUP BY 1 ORDER BY 1"
    rows = con.execute(q % ("WHERE batch=?" if batch else ""), (batch,) if batch else ()).fetchall()
    tot = [0, 0, 0, 0]
    for y, n, h, e, r in rows:
        print("  %d: fetched %d, ticker found %d (%.1f%%), errors %d, range honored %d" % (y, n, h, 100.0 * h / n, e, r or 0))
        tot = [tot[0] + n, tot[1] + h, tot[2] + e, tot[3] + (r or 0)]
    if tot[0]:
        print("  TOTAL: %d fetched, %d hits (%.1f%%), %d errors, range honored %d" % (tot[0], tot[1], 100.0 * tot[1] / tot[0], tot[2], tot[3]))
    for p, c in con.execute("SELECT pattern, COUNT(*) FROM cover_ticker WHERE ticker IS NOT NULL %s GROUP BY 1" % ("AND batch=?" if batch else ""),
                            (batch,) if batch else ()):
        print("  pattern %s: %d" % (p, c))
    return tot


KAT = [(96289, "RadioShack"), (1271024, "LinkedIn"), (865436, "Whole Foods Market")]


def main(mode):
    con = S.connect()
    con.execute("PRAGMA busy_timeout=60000")
    con.execute(SCHEMA)
    if mode == "kat":
        for cik, label in KAT:
            r = con.execute("SELECT accn, filing_date FROM sec_10k WHERE cik=? AND filing_date BETWEEN '2013-01-01' AND '2016-12-31' ORDER BY filing_date DESC LIMIT 1", (cik,)).fetchone()
            name = con.execute("SELECT name FROM sec_filer WHERE cik=?", (cik,)).fetchone()
            docs = primary_docs([cik])
            run(con, [(r[0], (cik, r[1]))], "kat", docs)
            print(label, cik, name, r, con.execute("SELECT url, http_status, bytes, ticker, pattern, snippet FROM cover_ticker WHERE accn=?", (r[0],)).fetchone())
        return
    t = targets(con)
    items = sorted(t.items())
    rng = random.Random(20261130)
    pilot = rng.sample(items, min(200, len(items)))
    print(S.now_utc(), "targets (unmapped eligible CIK-year 10-Ks, filed 2012-2019):", len(items), flush=True)
    if mode == "pilot":
        docs = primary_docs(sorted({c for _, (c, _) in pilot}))
        run(con, pilot, "pilot", docs)
        summary(con, "pilot")
    elif mode == "rest":
        tot = summary(con, "pilot")
        if not tot[0] or tot[1] / tot[0] < 0.10:
            print("STOP: pilot hit rate < 10%"); return
        rest = [x for x in items if x not in pilot]
        docs = primary_docs(sorted({c for _, (c, _) in rest}))
        run(con, rest, "rest", docs)
        summary(con)
    print(S.now_utc(), "done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "pilot")
