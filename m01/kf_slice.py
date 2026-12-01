"""v2.3 DRAFT (t136u): the ONLY path from the Ken French files to analysis code. NOT RUN before the owner's unlock.
slice_all(): verifies the owner's flag (m01/unlock_verify.verify('slice')), then streams Mkt-RF and RF of the pinned
monthly and daily F-F_Research_Data_Factors files through kf_loader.stream_first_section, stopping at the first row after
the train cut (rows after 2020-12 are never parsed or held), and writes
  raw/kf/sliced/mktrf_rf_through_2020.csv        (yyyymm, Mkt-RF, RF; percent, as in the source)
  raw/kf/sliced/mktrf_rf_through_2020_daily.csv  (yyyymmdd, Mkt-RF, RF)
plus m01/kf_slice_pin.json (sha256, rows, first/last DATE only, source sha256, flag sha256). No value is printed.
Code-enforced cut: MAX_MONTH = 202012 is a constant (partition_guard train cutoff, asserted); no flag can widen it.
2021+ (validation / final_confirm) is a separate, stronger lock: this module has no path to it at all; reading it needs a
new code version + new trial_log entry + partition_guard UNSEAL flags, created only after final_confirm rules are frozen.
load_slice(): analysis code reads ONLY the sliced CSV, after checking its sha256 against the pin and its last date."""
import os, csv, json, hashlib, datetime as dt
import pandas as pd
from m01 import kf_loader as KL, partition_guard as G, unlock_verify as U

MAX_MONTH, MAX_DAY = 202012, 20201231
SRC = {"monthly": ("F-F_Research_Data_Factors_CSV.zip", "b03d39e4bb253dda0f14893db3b78e64b40b8d6549a0fc0fd4111dae84c98618", MAX_MONTH,
                   "mktrf_rf_through_2020.csv", "yyyymm"),
       "daily": ("F-F_Research_Data_Factors_daily_CSV.zip", "96c23b88e651cbfff3740a53f8225e59ee39893371e96385a1d8125ec2cd9c89", MAX_DAY,
                 "mktrf_rf_through_2020_daily.csv", "yyyymmdd")}          # sha256: m01/kf_pinning.json ff3_monthly / ff3_daily
KF_DIR = os.path.join(G.BASE, "raw", "kf", "2026-12-01")
OUT_DIR = os.path.join(G.BASE, "raw", "kf", "sliced")
PIN = os.path.join(G.BASE, "m01", "kf_slice_pin.json")


def _assert_cut():
    c = G.cutoff("train")
    if (c.year * 100 + c.month) != MAX_MONTH:
        raise AssertionError("train cutoff changed: %s" % c)


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def slice_one(zip_path, zip_sha, max_date, out_csv, date_col, flag=KL.FLAG):
    """Writes date, Mkt-RF, RF rows <= max_date. Returns dict(rows, first_date, last_date, sha256) (dates only)."""
    if max_date > (MAX_MONTH if date_col == "yyyymm" else MAX_DAY):
        raise PermissionError("cut beyond 2020-12 is not allowed in this module")
    if _sha(zip_path) != zip_sha:
        raise ValueError("source sha256 mismatch: %s" % zip_path)
    n, first, last = 0, None, None
    os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([date_col, "Mkt-RF", "RF"])
        for row in KL.stream_first_section(zip_path, max_date, unfreeze=True, flag=flag):
            d = int(row[0])
            if d > max_date:                      # defensive: the generator already stops before such a row
                raise AssertionError("guard failure")
            w.writerow([row[0], row[1], row[4]])
            n += 1; first = first or row[0]; last = row[0]
    return dict(rows=n, first_date=first, last_date=last, sha256=_sha(out_csv), source_sha256=zip_sha)


def slice_all(verify_kwargs=None, kf_dir=KF_DIR, out_dir=OUT_DIR, pin=PIN):
    _assert_cut()
    info = U.verify("slice", **(verify_kwargs or {}))
    U.record_run(info, **({"ledger": verify_kwargs["ledger"]} if verify_kwargs and "ledger" in verify_kwargs else {}))
    flag = (verify_kwargs or {}).get("flag", KL.FLAG)
    res = dict(created_utc=dt.datetime.now(dt.timezone.utc).isoformat(), unlock=info, files={})
    for k, (zname, zsha, mx, oname, dcol) in SRC.items():
        res["files"][k] = dict(slice_one(os.path.join(kf_dir, zname), zsha, mx, os.path.join(out_dir, oname), dcol, flag),
                               file=oname, source=zname)
    with open(pin, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    return {k: dict(rows=v["rows"], last_date=v["last_date"]) for k, v in res["files"].items()}


def load_slice(kind="monthly", out_dir=OUT_DIR, pin=PIN):
    """Returns DataFrame indexed by Period (monthly, 'M') or Timestamp (daily) with columns mkt_rf, rf in DECIMAL
    (source is percent). Verifies sha256 against the pin and that the last date is <= the train cut."""
    with open(pin, encoding="utf-8") as fh:
        p = json.load(fh)["files"][kind]
    path = os.path.join(out_dir, p["file"])
    if _sha(path) != p["sha256"]:
        raise ValueError("slice sha256 mismatch")
    df = pd.read_csv(path, dtype=str)
    dcol = df.columns[0]
    d = df[dcol].astype(int)
    if d.max() > (MAX_MONTH if dcol == "yyyymm" else MAX_DAY):
        raise AssertionError("guard failure: slice beyond 2020-12")
    if dcol == "yyyymm":
        idx = pd.PeriodIndex([pd.Period(year=x // 100, month=x % 100, freq="M") for x in d])
    else:
        idx = pd.to_datetime(df[dcol], format="%Y%m%d")
    return pd.DataFrame({"mkt_rf": df["Mkt-RF"].astype(float).values / 100.0, "rf": df["RF"].astype(float).values / 100.0}, index=idx)


if __name__ == "__main__":
    print(json.dumps(slice_all()))       # prints row counts and last DATE only, never values
