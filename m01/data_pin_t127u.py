"""t127u: pin OSAP 2026.10 Firm Level Characteristics/Predictors.parquet. Header-only: file size, sha256, parquet schema
(column names + dtypes), row count, row-group count. No values or column statistics are read or printed.
Usage (repo root): python -m m01.data_pin_t127u"""
import os, json, hashlib, datetime as dt
import pyarrow.parquet as pq

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join("raw", "ext", "20261201", "OSAP_Predictors.parquet")
URL = ("https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/"
       "Firm%20Level%20Characteristics/Predictors.parquet")
HF_LFS_SHA = "8ed1aae86e820bfe0233dcc49d8bee057e087c64afabd3a15dbe016d96171edd"
HF_SIZE = 1934347395


def main():
    path = os.path.join(BASE, REL)
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 22), b""):
            h.update(c)
    pf = pq.ParquetFile(path)
    sch = pf.schema_arrow
    out = dict(osap_predictors_firm_level=dict(
        url=URL, file=REL, licence="CC-BY-4.0 (HF dataset card, ungated)", bytes=os.path.getsize(path),
        sha256=h.hexdigest(), hf_lfs_sha256=HF_LFS_SHA, hf_size=HF_SIZE,
        sha_matches_hf=h.hexdigest() == HF_LFS_SHA, size_matches_hf=os.path.getsize(path) == HF_SIZE,
        num_rows=pf.metadata.num_rows, num_row_groups=pf.metadata.num_row_groups, num_columns=len(sch.names),
        columns=[[n, str(sch.field(n).type)] for n in sch.names],
        has_BidAskSpread="BidAskSpread" in sch.names,
        pinned_bucharest=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        note="header only; values not read (t127u)"))
    with open(os.path.join(BASE, "m01", "data_pin_t127u.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    o = out["osap_predictors_firm_level"]
    print(json.dumps({k: v for k, v in o.items() if k != "columns"}, indent=1))
    print("first columns:", o["columns"][:4], "dtype counts:",
          {t: sum(1 for _, x in o["columns"] if x == t) for t in sorted({x for _, x in o["columns"]})})


if __name__ == "__main__":
    main()
