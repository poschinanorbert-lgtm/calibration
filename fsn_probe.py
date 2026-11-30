"""Slice 1A-2 step 4a: does SEC's Financial Statement (and Notes) data set contain dei:TradingSymbol?
Downloads ONE quarter of each (cached, SHA-256 in source_doc via sec_fetch.download) and scans every member file.
Usage: python fsn_probe.py 2016q2"""
import os, sys, zipfile, json
import spine_db as S
import sec_fetch as F

Q = sys.argv[1] if len(sys.argv) > 1 else "2016q2"
URLS = [("%s_notes.zip" % Q, "https://www.sec.gov/files/dera/data/financial-statement-notes-data-sets/%s_notes.zip" % Q, "sec_fsn_notes"),
        ("%s.zip" % Q, "https://www.sec.gov/files/dera/data/financial-statement-data-sets/%s.zip" % Q, "sec_fs")]


def scan(p):
    out = dict(file=os.path.basename(p), size=os.path.getsize(p), members=[])
    with zipfile.ZipFile(p) as z:
        for info in z.infolist():
            m = dict(name=info.filename, size=info.file_size, lines=0, trading_symbol_lines=0, samples=[], header=None)
            with z.open(info) as f:
                for i, raw in enumerate(f):
                    if i == 0:
                        m["header"] = raw.decode("utf-8", "replace").strip()[:300]
                    m["lines"] += 1
                    if b"TradingSymbol" in raw:
                        m["trading_symbol_lines"] += 1
                        if len(m["samples"]) < 5:
                            m["samples"].append(raw.decode("utf-8", "replace").strip()[:300])
            out["members"].append(m)
    return out


def main():
    con = S.connect()
    d = os.path.join(S.BASE, "raw", "sec_fsn", Q)
    os.makedirs(d, exist_ok=True)
    res = []
    for name, url, kind in URLS:
        p = F.download(con, d, name, url, kind)
        res.append(scan(p))
    with open(os.path.join(S.BASE, "fsn_probe_%s.json" % Q), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    for r in res:
        print(r["file"], r["size"])
        for m in r["members"]:
            print("   %-20s %12d bytes %10d lines  TradingSymbol lines %d" % (m["name"], m["size"], m["lines"], m["trading_symbol_lines"]))
            for s in m["samples"][:3]:
                print("      sample:", s)


if __name__ == "__main__":
    main()
