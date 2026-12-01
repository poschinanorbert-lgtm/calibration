"""Partition guard (FROZEN_SPEC_v2.md s1b + s11). Every CZ / KF / FRED / ALFRED series used from step 2 on is loaded
through this module. It cuts rows at the outcome_end of the requested partition (partitions.csv) at READ time, and
refuses sealed partitions (validation, final_confirm) unless BOTH decisions/UNSEAL_<partition>.flag contains a line
'unseal_approved_by: <id>' AND the caller passes unseal=True (same two-key design as m01/kf_loader.py lines 1-45).
live_forward has no outcome_end and is always refused here."""
import os, csv, re, hashlib, datetime as dt
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
PARTITIONS_CSV = os.path.join(BASE, "partitions.csv")
FLAG_DIR = os.path.join(BASE, "decisions")
SEALED = ("validation", "final_confirm")


class SealedPartitionError(PermissionError):
    pass


def partitions(path=PARTITIONS_CSV):
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out[r["partition"]] = {k: (dt.date.fromisoformat(r[k]) if r[k] else None)
                                   for k in ("decision_start", "decision_end", "outcome_end")}
    return out


def unsealed(partition, flag_dir=FLAG_DIR):
    f = os.path.join(flag_dir, "UNSEAL_%s.flag" % partition)
    if not os.path.exists(f):
        return False
    with open(f, encoding="utf-8") as fh:
        return any(re.match(r"^unseal_approved_by:\s*\S+", l) for l in fh)


def cutoff(partition, unseal=False, flag_dir=FLAG_DIR, partitions_csv=PARTITIONS_CSV):
    """Last date (inclusive) that may be loaded for `partition`."""
    parts = partitions(partitions_csv)
    if partition not in parts:
        raise ValueError("unknown partition %r" % partition)
    if partition in SEALED and not (unseal and unsealed(partition, flag_dir)):
        raise SealedPartitionError("partition %r is sealed: needs decisions/UNSEAL_%s.flag with 'unseal_approved_by: <id>' "
                                   "AND unseal=True" % (partition, partition))
    end = parts[partition]["outcome_end"]
    if end is None:
        raise SealedPartitionError("partition %r has no outcome_end; not loadable through the guard" % partition)
    return end


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_parquet(path, partition, columns=None, date_col="date", signals=None, unseal=False,
                 flag_dir=FLAG_DIR, partitions_csv=PARTITIONS_CSV, expected_sha256=None):
    """Read a long-format parquet (one row per series-date) keeping only rows with date_col <= cutoff(partition).
    The date filter is passed to pyarrow, so rows after the cutoff are dropped while reading.
    Returns (DataFrame, stamp) where stamp = partition, cutoff, max_date, rows, sha256 of the source file."""
    end = cutoff(partition, unseal, flag_dir, partitions_csv)
    sha = sha256_file(path)
    if expected_sha256 is not None and sha != expected_sha256:
        raise ValueError("sha256 mismatch for %s" % path)
    filters = [(date_col, "<=", end)]
    if signals is not None:
        filters.append(("signalname", "in", list(signals)))
    if columns is not None and date_col not in columns:
        columns = [date_col] + list(columns)
    df = pq.read_table(path, columns=columns, filters=filters).to_pandas()
    mx = None
    if len(df):
        mx = max(d if isinstance(d, dt.date) else d.date() for d in df[date_col].dropna().unique())
        if mx > end:
            raise AssertionError("guard failure: %s > %s" % (mx, end))
    return df, dict(file=os.path.basename(path), partition=partition, cutoff=end.isoformat(),
                    max_date=mx.isoformat() if mx else None, rows=int(len(df)), sha256=sha)


def filter_alfred(df, partition, unseal=False, flag_dir=FLAG_DIR, partitions_csv=PARTITIONS_CSV,
                  date_col="date", vintage_col="realtime_start"):
    """ALFRED rows are kept only if the observation date AND the vintage (realtime_start) are <= cutoff, so no later
    revision can leak into an earlier partition."""
    end = cutoff(partition, unseal, flag_dir, partitions_csv)
    d = df[date_col].map(lambda x: x if isinstance(x, dt.date) and not isinstance(x, dt.datetime) else x.date())
    v = df[vintage_col].map(lambda x: x if isinstance(x, dt.date) and not isinstance(x, dt.datetime) else x.date())
    return df[(d <= end) & (v <= end)].copy()


def load_firm_parquet(path, partition, columns, ym_col="yyyymm", unseal=False, flag_dir=FLAG_DIR,
                      partitions_csv=PARTITIONS_CSV, expected_sha256=None, check_sha=True):
    """Firm-level OSAP files (permno, yyyymm int, signals...). Keeps rows with yyyymm <= YYYYMM of cutoff(partition);
    the filter is applied by pyarrow while reading. Returns (DataFrame, stamp)."""
    end = cutoff(partition, unseal, flag_dir, partitions_csv)
    lim = end.year * 100 + end.month
    sha = sha256_file(path) if (check_sha or expected_sha256) else None
    if expected_sha256 is not None and sha != expected_sha256:
        raise ValueError("sha256 mismatch for %s" % path)
    cols = list(columns)
    if ym_col not in cols:
        cols = [ym_col] + cols
    df = pq.read_table(path, columns=cols, filters=[(ym_col, "<=", lim)]).to_pandas()
    mx = int(df[ym_col].max()) if len(df) else None
    if mx is not None and mx > lim:
        raise AssertionError("guard failure: %s > %s" % (mx, lim))
    return df, dict(file=os.path.basename(path), partition=partition, cutoff_yyyymm=lim, max_yyyymm=mx,
                    rows=int(len(df)), sha256=sha)


def parquet_columns(path):
    """Header only: column names of a parquet file (no values)."""
    return list(pq.ParquetFile(path).schema_arrow.names)
