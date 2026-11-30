"""Known-answer inputs for Slice 1A: fetch 3 real 10-K filings from EDGAR (filing index -> XBRL instance + primary HTML),
extract values from the filing documents themselves (NOT companyfacts). Cached raw + SHA-256 in source_doc.
Output: kat_10k_values.json. Usage: python kat_10k_fetch.py"""
import os, json, re, time, html as H
import xml.etree.ElementTree as ET
import requests
import spine_db as S

UA = {"User-Agent": "Norbert Stahl norbert@loop.local"}
PICKS = [(49826, "manufacturer"), (27419, "retailer"), (796343, "software")]
TAGS = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax",
        "GrossProfit", "CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold",
        "LongTermDebtNoncurrent", "LongTermDebt", "LongTermDebtAndCapitalLeaseObligations",
        "Liabilities", "LiabilitiesAndStockholdersEquity", "StockholdersEquity", "LiabilitiesCurrent", "Assets",
        "ShortTermBorrowings", "LongTermDebtCurrent"]


def get(url, path, con):
    if not os.path.exists(path):
        r = requests.get(url, headers=UA, timeout=60)
        r.raise_for_status()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(r.content)
        time.sleep(0.3)
    sha = S.sha256_file(path)
    con.execute("INSERT OR IGNORE INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                (url, S.now_utc()[:10], sha, os.path.relpath(path, S.BASE), "sec_kat_10k"))
    con.commit()
    return path, sha


def parse_instance(p, report_date):
    root = ET.parse(p).getroot()
    ns_x = "{http://www.xbrl.org/2003/instance}"
    ctx = {}
    for c in root.iter(ns_x + "context"):
        seg = c.find(ns_x + "entity/" + ns_x + "segment")
        per = c.find(ns_x + "period")
        g = lambda t: (per.find(ns_x + t).text.strip() if per.find(ns_x + t) is not None else None)
        ctx[c.get("id")] = dict(dim=seg is not None, start=g("startDate"), end=g("endDate"), instant=g("instant"))
    out = {}
    for el in root:
        tag = el.tag.split("}")[-1]
        ns = el.tag.split("}")[0][1:] if "}" in el.tag else ""
        if tag not in TAGS or "us-gaap" not in ns:
            continue
        c = ctx.get(el.get("contextRef"))
        if not c or c["dim"]:
            continue
        end = c["instant"] or c["end"]
        if end != report_date:
            continue
        if c["start"]:
            from datetime import date
            d = (date.fromisoformat(c["end"]) - date.fromisoformat(c["start"])).days
            if not 350 <= d <= 380:
                continue
        out.setdefault(tag, set()).add(float(el.text))
    return {k: sorted(v) for k, v in out.items()}


def html_has(text, val):
    """Is the value shown in the document in millions or thousands (with thousands separators)?"""
    hits = []
    for scale, lab in ((1e6, "millions"), (1e3, "thousands")):
        s = "{:,.0f}".format(abs(val) / scale)
        if abs(abs(val) / scale - round(abs(val) / scale)) < 1e-9 and re.search(r"(?<![\d,.])" + re.escape(s) + r"(?![\d,]|\.\d)", text):
            hits.append("%s:%s" % (lab, s))
    return hits


def main():
    con = S.connect()
    res = {}
    for cik, industry in PICKS:
        row = con.execute("SELECT accn, filing_date, report_date FROM sec_10k WHERE cik=? AND filing_date BETWEEN '2023-06-01' AND '2024-06-30' "
                          "ORDER BY filing_date DESC LIMIT 1", (cik,)).fetchone()
        name, sic = con.execute("SELECT name, sic FROM sec_filer WHERE cik=?", (cik,)).fetchone()
        accn, fd, rd = row
        folder = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (cik, accn.replace("-", ""))
        d = os.path.join(S.BASE, "raw", "sec_kat", accn)
        ip, _ = get(folder + "index.json", os.path.join(d, "index.json"), con)
        with open(ip, encoding="utf-8") as f:
            items = [i["name"] for i in json.load(f)["directory"]["item"]]
        inst = [n for n in items if n.endswith("_htm.xml")]
        if len(inst) != 1:
            res[accn] = dict(error="instance not found uniquely: %s" % inst); continue
        prim = inst[0].replace("_htm.xml", ".htm")
        xp, xsha = get(folder + inst[0], os.path.join(d, inst[0]), con)
        hp, hsha = get(folder + prim, os.path.join(d, prim), con)
        vals = parse_instance(xp, rd)
        with open(hp, encoding="utf-8", errors="replace") as f:
            text = H.unescape(re.sub(r"<[^>]+>", " ", f.read()))
        res[accn] = dict(cik=cik, name=name, sic=sic, industry=industry, filing_date=fd, report_date=rd,
                         instance=inst[0], instance_sha256=xsha, primary_doc=prim, primary_sha256=hsha,
                         values={k: dict(values=v, html=html_has(text, v[0]) if len(v) == 1 else []) for k, v in vals.items()})
        print(accn, name, sic, industry, fd, rd)
        for k, v in res[accn]["values"].items():
            print("   %-55s %s  html=%s" % (k, v["values"], v["html"]))
    with open(os.path.join(S.BASE, "kat_10k_values.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
