"""t123u step 2: synthetic tests for m01/partition_guard.py (FROZEN_SPEC_v2 s1b test ideas 1-4). No real data."""
import os, re, glob, shutil, tempfile, unittest, datetime as dt
import pandas as pd, pyarrow as pa, pyarrow.parquet as pq
from m01 import partition_guard as G

PCSV = ("partition,decision_start,decision_end,outcome_end,tag\n"
        "train,2013-01-01,2019-12-31,2020-12-31,exploratory\n"
        "validation,2021-01-01,2022-12-31,2023-12-31,selection\n"
        "final_confirm,2024-01-01,2024-11-30,2025-11-30,semi-clean\n"
        "live_forward,,,,clean\n")


def month_ends(a, b):
    return [d.date() for d in pd.date_range(a, b, freq="ME")]


class TestGuard(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.pcsv = os.path.join(self.d, "partitions.csv")
        with open(self.pcsv, "w") as fh:
            fh.write(PCSV)
        self.flags = os.path.join(self.d, "decisions"); os.makedirs(self.flags)
        dates = month_ends("2020-10-01", "2021-03-31")
        t = pa.table({"signalname": ["X"] * len(dates), "port": ["LS"] * len(dates), "date": pa.array(dates, pa.date32()),
                      "ret": [0.01 * i for i in range(len(dates))]})
        self.pq = os.path.join(self.d, "synth.parquet"); pq.write_table(t, self.pq)

    def tearDown(self):
        shutil.rmtree(self.d)

    def kw(self):
        return dict(flag_dir=self.flags, partitions_csv=self.pcsv)

    def test_1_train_cut_2020_12(self):
        df, st = G.load_parquet(self.pq, "train", **self.kw())
        self.assertEqual(st["max_date"], "2020-12-31")
        self.assertEqual(int((pd.to_datetime(df["date"]) > "2020-12-31").sum()), 0)
        self.assertEqual(len(df), 3)
        self.assertEqual(st["cutoff"], "2020-12-31")

    def test_2_sealed_partitions(self):
        for p in ("validation", "final_confirm"):
            with self.assertRaises(G.SealedPartitionError):
                G.load_parquet(self.pq, p, **self.kw())
            with open(os.path.join(self.flags, "UNSEAL_%s.flag" % p), "w") as fh:
                fh.write("unseal_approved_by: test\n")
            with self.assertRaises(G.SealedPartitionError):      # flag alone is not enough
                G.load_parquet(self.pq, p, unseal=False, **self.kw())
            df, st = G.load_parquet(self.pq, p, unseal=True, **self.kw())
            self.assertLessEqual(st["max_date"], G.partitions(self.pcsv)[p]["outcome_end"].isoformat())
        with self.assertRaises(G.SealedPartitionError):
            G.cutoff("live_forward", **self.kw())
        with self.assertRaises(ValueError):
            G.cutoff("nope", **self.kw())

    def test_2b_bad_flag_content(self):
        with open(os.path.join(self.flags, "UNSEAL_validation.flag"), "w") as fh:
            fh.write("approved\n")
        with self.assertRaises(G.SealedPartitionError):
            G.cutoff("validation", unseal=True, **self.kw())

    def test_3_alfred_vintage_cut(self):
        df = pd.DataFrame({"date": [dt.date(2020, 11, 1)] * 2 + [dt.date(2021, 1, 1)],
                           "realtime_start": [dt.date(2020, 12, 4), dt.date(2021, 1, 8), dt.date(2021, 2, 5)],
                           "value": [6.7, 6.8, 6.3]})
        out = G.filter_alfred(df, "train", **self.kw())
        self.assertEqual(len(out), 1)
        self.assertEqual(out.iloc[0]["realtime_start"], dt.date(2020, 12, 4))

    def test_5_firm_level_yyyymm_cut(self):
        t = pa.table({"permno": [1, 1, 1, 1, 2, 2], "yyyymm": pa.array([202010, 202011, 202012, 202101, 202012, 202103], pa.int32()),
                      "BidAskSpread": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]})
        f = os.path.join(self.d, "firm.parquet"); pq.write_table(t, f)
        df, st = G.load_firm_parquet(f, "train", ["permno", "BidAskSpread"], **self.kw())
        self.assertEqual(st["max_yyyymm"], 202012)
        self.assertEqual(len(df), 4)
        with self.assertRaises(G.SealedPartitionError):
            G.load_firm_parquet(f, "validation", ["permno"], **self.kw())

    def test_sha_mismatch(self):
        with self.assertRaises(ValueError):
            G.load_parquet(self.pq, "train", expected_sha256="0" * 64, **self.kw())

    def test_4_no_direct_raw_reads(self):
        """Only partition_guard.py (and the t116u/t127u header-only pinning scripts) may open parquet files of the repo."""
        allowed = {os.path.join("m01", "partition_guard.py"), os.path.join("m01", "data_pin_t116u.py"),
                   os.path.join("m01", "data_pin_t127u.py"),
                   os.path.join("m01", "test_partition_guard.py")}
        pat = re.compile(r"read_parquet|pq\.read_table|ParquetFile\(|pd\.read_csv\([^)]*(PortsFull|LSret|Predictors|Placebos)")
        bad = []
        for f in glob.glob(os.path.join(G.BASE, "**", "*.py"), recursive=True):
            rel = os.path.relpath(f, G.BASE)
            if rel.split(os.sep)[0] in ("venv", "backups", "backup_20261130_pre_slice0", "backup_20261130_pre_v1") or rel in allowed:
                continue
            if "third_party" in rel:
                continue
            try:
                with open(f, encoding="utf-8", errors="ignore") as fh:
                    txt = fh.read()
            except OSError:
                continue
            if pat.search(txt):
                bad.append(rel)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
