"""Spec v1.8 known-answer inputs for the 9 F-score signals: 2 companies x 2 consecutive 10-Ks, values read from each filing's
own XBRL instance (NOT companyfacts) and searched in the primary HTML. Output kat_fscore_values.json.
Usage: python kat_fscore_fetch.py"""
import os, json, re, html as H
import xml.etree.ElementTree as ET
import spine_db as S
import kat_10k_fetch as K

PICKS = [49826, 27419]     # Illinois Tool Works (manufacturer), Target (retailer)
TAGS = {"us-gaap": ["NetIncomeLoss", "ProfitLoss", "NetCashProvidedByUsedInOperatingActivities", "Assets", "AssetsCurrent",
                    "LiabilitiesCurrent", "LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "GrossProfit", "Revenues",
                    "RevenueFromContractWithCustomerExcludingAssessedTax", "CostOfGoodsAndServicesSold", "CostOfRevenue",
                    "OperatingLeaseRightOfUseAsset", "StockholdersEquity"],
        "dei": ["EntityCommonStockSharesOutstanding"]}


def parse(p):
    root = ET.parse(p).getroot()
    nx = "{http://www.xbrl.org/2003/instance}"
    ctx = {}
    for c in root.iter(nx + "context"):
        seg = c.find(nx + "entity/" + nx + "segment")
        per = c.find(nx + "period")
        g = lambda t: (per.find(nx + t).text.strip() if per.find(nx + t) is not None else None)
        ctx[c.get("id")] = (seg is not None, g("startDate"), g("instant") or g("endDate"))
    out = {}
    for el in root:
        if "}" not in el.tag:
            continue
        ns, tag = el.tag[1:].split("}")
        fam = "dei" if "/dei/" in ns else ("us-gaap" if "us-gaap" in ns else None)
        if fam is None or tag not in TAGS[fam]:
            continue
        dim, start, end = ctx.get(el.get("contextRef"), (True, None, None))
        if dim or el.text is None:
            continue
        out.setdefault("%s|%s|%s" % (tag, start or "", end), set()).add(float(el.text))
    return {k: sorted(v) for k, v in out.items()}


def main():
    con = S.connect()
    res = {}
    for cik in PICKS:
        rows = con.execute("SELECT accn, filing_date, report_date FROM sec_10k WHERE cik=? AND filing_date BETWEEN '2023-01-01' AND '2024-06-30' "
                           "ORDER BY filing_date", (cik,)).fetchall()
        for accn, fd, rd in rows:
            folder = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (cik, accn.replace("-", ""))
            d = os.path.join(S.BASE, "raw", "sec_kat", accn)
            ip, _ = K.get(folder + "index.json", os.path.join(d, "index.json"), con)
            items = [i["name"] for i in json.load(open(ip, encoding="utf-8"))["directory"]["item"]]
            inst = [n for n in items if n.endswith("_htm.xml")]
            if len(inst) != 1:
                res[accn] = dict(error="instance not unique: %s" % inst); continue
            prim = inst[0].replace("_htm.xml", ".htm")
            xp, xsha = K.get(folder + inst[0], os.path.join(d, inst[0]), con)
            hp, hsha = K.get(folder + prim, os.path.join(d, prim), con)
            vals = parse(xp)
            text = H.unescape(re.sub(r"<[^>]+>", " ", open(hp, encoding="utf-8", errors="replace").read()))
            res[accn] = dict(cik=cik, filing_date=fd, report_date=rd, instance=inst[0], instance_sha256=xsha, primary=prim, primary_sha256=hsha,
                             values={k: dict(values=v, html=K.html_has(text, v[0]) if len(v) == 1 else []) for k, v in sorted(vals.items())})
            print(cik, accn, fd, rd)
            for k, v in sorted(vals.items()):
                print("   %-90s %s html=%s" % (k, v, res[accn]["values"][k]["html"]))
    json.dump(res, open(os.path.join(S.BASE, "kat_fscore_values.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
