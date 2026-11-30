"""Slice 1 step 0: download SEC bulk files once (cached, SHA-256 in source_doc). Resumable by file; progress in
raw\\sec\\<date>\\progress.txt. User-Agent per SEC fair-access policy. Run detached: python sec_fetch.py"""
import os, sys, time, hashlib, json
import requests
import spine_db as S

UA = "Norbert Stahl norbert@loop.local"
FILES = [
    ("company_tickers.json", "https://www.sec.gov/files/company_tickers.json", "sec_company_tickers"),
    ("submissions.zip", "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip", "sec_submissions_zip"),
    ("companyfacts.zip", "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip", "sec_companyfacts_zip"),
]


def sec_dir(day):
    d = os.path.join(S.BASE, "raw", "sec", day)
    os.makedirs(d, exist_ok=True)
    return d


def progress(d, msg):
    line = "%s %s" % (S.now_utc(), msg)
    print(line, flush=True)
    with open(os.path.join(d, "progress.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def download(con, d, name, url, kind):
    p = os.path.join(d, name)
    rel = os.path.relpath(p, S.BASE)
    if os.path.exists(p):
        row = con.execute("SELECT sha256 FROM source_doc WHERE path=?", (rel,)).fetchone()
        h = S.sha256_file(p)
        if row and row[0] != h:
            raise RuntimeError("IMMUTABILITY VIOLATION %s" % rel)
        if not row:
            con.execute("INSERT INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                        (url, os.path.basename(d), h, rel, kind)); con.commit()
        progress(d, "%s cached sha256=%s" % (name, h))
        return p
    part = p + ".part"
    r = requests.get(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"}, stream=True, timeout=120)
    if r.status_code != 200:
        progress(d, "%s HTTP %s (UA %r) body: %s" % (name, r.status_code, UA, r.text[:300].replace("\n", " ")))
        raise SystemExit(2)
    total = int(r.headers.get("Content-Length") or 0)
    h, n, t0, last = hashlib.sha256(), 0, time.time(), 0
    with open(part, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk); h.update(chunk); n += len(chunk)
            if time.time() - last > 30:
                progress(d, "%s %.0f MB / %.0f MB (%.1f MB/s)" % (name, n / 1e6, total / 1e6, n / 1e6 / max(1, time.time() - t0)))
                last = time.time()
    if total and n != total:
        raise RuntimeError("%s incomplete: %d of %d bytes" % (name, n, total))
    os.replace(part, p)
    con.execute("INSERT INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                (url, os.path.basename(d), h.hexdigest(), rel, kind)); con.commit()
    progress(d, "%s done %.1f MB sha256=%s" % (name, n / 1e6, h.hexdigest()))
    time.sleep(1)
    return p


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else S.now_utc()[:10]
    d = sec_dir(day)
    con = S.connect()
    for name, url, kind in FILES:
        download(con, d, name, url, kind)
    progress(d, "ALL DONE")


if __name__ == "__main__":
    main()
