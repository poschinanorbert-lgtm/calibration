"""Slice 0 data spine: SQLite schema (spine.db, WAL) + immutable raw snapshot helpers. calib.db is not touched."""
import os, hashlib, sqlite3, datetime as dt

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "spine.db")
RAW_SPINE = os.path.join(BASE, "raw", "spine")

TRIAL_SEED = [
    ("rule_01", "Buy_and_Hold_Benchmark", "baseline"),
    ("rule_02", "SMA_200_Trend_Filter", "chat_round_1"),
    ("rule_03", "Dual_Momentum_12m", "chat_round_1"),
    ("rule_04", "Random_Coin_Flip_Control", "baseline"),
    ("rule_05", "Buffett_Quality_ROIC15_LowDebt", "chat_round_6"),
    ("rule_06", "Greenblatt_Magic_Formula_EBIT_ROIC", "chat_round_6"),
    ("rule_07", "Druckenmiller_WALCL_BAA10Y_Regime", "chat_round_6"),
    ("rule_08", "Turtle_Donchian_20_55_Breakout", "chat_round_7"),
    ("rule_09", "Piotroski_LongShort_BM_Q5_Published", "academic_factor"),
    ("rule_10", "Piotroski_LongOnly_BM_Q5", "academic_factor"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS security(sec_id TEXT PRIMARY KEY, cik TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ticker_history(sec_id TEXT, ticker TEXT, valid_from TEXT, valid_to TEXT,
  PRIMARY KEY(sec_id, ticker, valid_from));
CREATE TABLE IF NOT EXISTS source_doc(id INTEGER PRIMARY KEY, url TEXT, fetch_date_utc TEXT, sha256 TEXT NOT NULL,
  path TEXT NOT NULL UNIQUE, kind TEXT);
CREATE TABLE IF NOT EXISTS trial_log(id TEXT PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL, created_utc TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS veto_flags(sec_id TEXT, asof TEXT, reason TEXT, source_doc_id INTEGER REFERENCES source_doc(id),
  PRIMARY KEY(sec_id, asof, reason));
CREATE TABLE IF NOT EXISTS price_daily(ticker TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, adj_close REAL,
  volume INTEGER, source_doc_id INTEGER REFERENCES source_doc(id), PRIMARY KEY(ticker, date));
CREATE TABLE IF NOT EXISTS corp_action(ticker TEXT, date TEXT, kind TEXT CHECK(kind IN('split','dividend')), value REAL,
  source_doc_id INTEGER REFERENCES source_doc(id), PRIMARY KEY(ticker, date, kind));
CREATE TABLE IF NOT EXISTS ff_factors_monthly(month TEXT PRIMARY KEY, mkt_rf REAL, smb REAL, hml REAL, rmw REAL, cma REAL,
  rf REAL, source_doc_id INTEGER REFERENCES source_doc(id));
"""


def now_utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path=DB):
    con = sqlite3.connect(path)
    mode = con.execute("PRAGMA journal_mode=WAL").fetchone()[0]
    if mode.lower() != "wal":
        raise RuntimeError("journal_mode is %r, expected 'wal'" % mode)
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    con.executemany("INSERT OR IGNORE INTO trial_log(id,name,source,created_utc) VALUES(?,?,?,?)",
                    [(i, n, s, now_utc()) for i, n, s in TRIAL_SEED])
    con.commit()
    return con


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    with open(p, "rb") as f:
        return sha256_bytes(f.read())


def snapshot_dir(fetch_date):
    d = os.path.join(RAW_SPINE, fetch_date)
    os.makedirs(d, exist_ok=True)
    return d


def store_raw(con, fetch_date, name, data, url, kind):
    """Write raw bytes once to raw\\spine\\<fetch_date>\\<name>. An existing file is NEVER overwritten:
    it is re-hashed and must match its source_doc row. Returns source_doc.id."""
    p = os.path.join(snapshot_dir(fetch_date), name)
    rel = os.path.relpath(p, BASE)
    if os.path.exists(p):
        h = sha256_file(p)
    else:
        with open(p, "xb") as f:          # 'x' = fail if the file already exists
            f.write(data)
        h = sha256_bytes(data)
    row = con.execute("SELECT id, sha256 FROM source_doc WHERE path=?", (rel,)).fetchone()
    if row:
        if row[1] != h:
            raise RuntimeError("IMMUTABILITY VIOLATION: %s hash changed (%s -> %s)" % (rel, row[1], h))
        return row[0]
    cur = con.execute("INSERT INTO source_doc(url,fetch_date_utc,sha256,path,kind) VALUES(?,?,?,?,?)",
                      (url, fetch_date, h, rel, kind))
    con.commit()
    return cur.lastrowid


def cached_raw(fetch_date, name):
    p = os.path.join(RAW_SPINE, fetch_date, name)
    return p if os.path.exists(p) else None
