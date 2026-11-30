"""Measure how useful FSN txt.tsv dei:TradingSymbol is for one quarter: per form type, filings with a TradingSymbol row;
and how many of the unmapped eligible CIKs (cover_fetch.targets) file in that quarter and carry a TradingSymbol.
Usage: python fsn_measure.py 2016q2"""
import os, sys, csv, io, zipfile, collections
import spine_db as S
import cover_fetch as CF

csv.field_size_limit(10**9)
Q = sys.argv[1] if len(sys.argv) > 1 else "2016q2"


def main():
    con = S.connect()
    p = os.path.join(S.BASE, "raw", "sec_fsn", Q, "%s_notes.zip" % Q)
    z = zipfile.ZipFile(p)
    sub = {}
    with z.open("sub.tsv") as f:
        for r in csv.DictReader(io.TextIOWrapper(f, "utf-8", errors="replace"), delimiter="\t"):
            sub[r["adsh"]] = (int(r["cik"]), r["form"], r["filed"])
    ts = collections.defaultdict(set)
    with z.open("txt.tsv") as f:
        rd = csv.reader(io.TextIOWrapper(f, "utf-8", errors="replace"), delimiter="\t")
        hdr = next(rd)
        i_adsh, i_tag, i_val = hdr.index("adsh"), hdr.index("tag"), hdr.index("value")
        for r in rd:
            if len(r) > i_val and r[i_tag] == "TradingSymbol":
                ts[r[i_adsh]].add(r[i_val].strip())
    by_form = collections.Counter(v[1] for v in sub.values())
    with_ts = collections.Counter(sub[a][1] for a in ts if a in sub)
    print("quarter", Q, "submissions", len(sub), "with TradingSymbol", len([a for a in ts if a in sub]))
    for form in ("10-K", "10-Q", "10-K/A", "10-Q/A", "20-F", "40-F"):
        print("  %-7s filings %5d  with TradingSymbol %5d" % (form, by_form[form], with_ts[form]))
    targets = CF.targets(con)
    tcik = {c for c, _ in targets.values()}
    filers = {v[0] for v in sub.values()}
    hit = {sub[a][0] for a in ts if a in sub and sub[a][0] in tcik}
    print("unmapped eligible CIKs (2013-2019 targets):", len(tcik), "| filing in", Q, ":", len(tcik & filers),
          "| with TradingSymbol in", Q, ":", len(hit))
    multi = sum(1 for a in ts if len(ts[a]) > 1)
    print("filings with >1 distinct TradingSymbol value:", multi)
    ex = [(sub[a][0], sub[a][1], sorted(ts[a])) for a in ts if a in sub and sub[a][0] in tcik][:8]
    print("examples (cik, form, symbols):", ex)


if __name__ == "__main__":
    main()
