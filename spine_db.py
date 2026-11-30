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
CREATE TABLE IF NOT EXISTS dividend_date_shift(ticker TEXT, orig_date TEXT, shifted_to TEXT, value REAL, logged_utc TEXT,
  PRIMARY KEY(ticker, orig_date));
CREATE TABLE IF NOT EXISTS special_dividend_review(ticker TEXT, date TEXT, div REAL, prev_close REAL, ratio REAL, logged_utc TEXT,
  PRIMARY KEY(ticker, date));
CREATE TABLE IF NOT EXISTS revision_log(id INTEGER PRIMARY KEY, ticker TEXT, file TEXT, checked_utc TEXT, status TEXT,
  old_sha256 TEXT, new_sha256 TEXT, rows_old INTEGER, rows_new INTEGER, rows_changed INTEGER, max_abs_diff REAL,
  changed_dates TEXT, new_path TEXT);
CREATE TABLE IF NOT EXISTS ff_factors_monthly(month TEXT PRIMARY KEY, mkt_rf REAL, smb REAL, hml REAL, rmw REAL, cma REAL,
  rf REAL, source_doc_id INTEGER REFERENCES source_doc(id));
"""


SPEC = os.path.join(BASE, "FROZEN_SPEC.yaml")
SPEC_SHA = os.path.join(BASE, "FROZEN_SPEC.sha256")


class SpecTampered(RuntimeError):
    pass


def require_frozen_spec(spec=SPEC, sha_file=SPEC_SHA):
    """Startup tamper guard: refuse to run unless sha256(FROZEN_SPEC.yaml) equals the value in FROZEN_SPEC.sha256.
    Changing the spec requires an explicit re-freeze (regenerating the .sha256 file)."""
    if not os.path.exists(spec) or not os.path.exists(sha_file):
        raise SpecTampered("frozen spec or its .sha256 sidecar is missing")
    with open(sha_file, encoding="ascii") as f:
        expected = f.read().split()[0].strip().lower()
    actual = sha256_file(spec)
    if actual != expected:
        raise SpecTampered("FROZEN_SPEC.yaml was modified without re-freeze (sha256 %s, frozen %s). Refusing to run."
                           % (actual, expected))
    return actual


def now_utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path=DB, check_spec=True):
    if check_spec:
        require_frozen_spec()                 # every engine entry point goes through connect()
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


# ---------------- dividend / total-return inputs (CRSP convention) ----------------
def nyse_sessions(start, end):
    import pandas_market_calendars as mcal
    import pandas as pd
    return mcal.get_calendar("NYSE").schedule(start, end).index.strftime("%Y-%m-%d").tolist()


class DividendDataError(RuntimeError):
    pass


def crsp_ratio(close_prev, close_t, div_t):
    """CRSP total-return ratio TR_t/TR_{t-1} = (Close_t + Div_t) / Close_{t-1} (dividend reinvested at ex-date close)."""
    return (close_t + div_t) / close_prev


def yahoo_ratio(close_prev, close_t, div_t):
    """Ratio implied by Yahoo AdjClose: Close_t / (Close_{t-1} - Div_t)."""
    return close_t / (close_prev - div_t)


def load_exclusions(spec=None):
    """known_feed_exclusions from the frozen spec (the spec hash is verified first)."""
    import yaml
    spec = spec or SPEC
    if spec == SPEC:
        require_frozen_spec()
    with open(spec, encoding="utf-8") as f:
        d = yaml.safe_load(f)
    return list(d.get("2_price_and_known_answer_tests", {}).get("known_feed_exclusions") or [])


def apply_exclusions(ticker, raw_divs, exclusions, tol=1e-9):
    """raw_divs: list of (date, amount). Exact match on ticker + raw ex-date + |amount - raw_amount| <= tol.
    Every exclusion for this ticker must match exactly one raw record, else hard-fail (stale exclusion)."""
    keep, excluded = list(raw_divs), []
    for ex in exclusions:
        if ex["ticker"] != ticker:
            continue
        hits = [r for r in keep if r[0] == str(ex["raw_ex_date"]) and abs(r[1] - float(ex["raw_amount"])) <= tol]
        if len(hits) != 1:
            raise DividendDataError("stale exclusion, remove it: %s %s %s matched %d raw records"
                                    % (ticker, ex["raw_ex_date"], ex["raw_amount"], len(hits)))
        keep.remove(hits[0])
        excluded.append((ticker, hits[0][0], hits[0][1], ex.get("reason", "")))
    return keep, excluded


def dividend_inputs(con, ticker, special_threshold=0.25, exclusions=None, strict=True):
    """Returns (events, shifts, specials, excluded). Order: (1) known_feed_exclusions removed (exact match, stale
    exclusions hard-fail); (2) non-trading dividend dates mapped to the next NYSE session and recorded as shifts;
    (3) strict mode: any shift or any two dividends on one trading day HARD-FAIL (no silent dedup / summing);
    (4) t-1 must be the prior NYSE session and both t-1 and t present in the price data; (5) Close_{t-1} <= Div_t
    hard-fails; Div_t > threshold*Close_{t-1} is flagged as special. Close and Div are Yahoo split-adjusted
    (verified by the split tests) before any return formula is applied."""
    import pandas as pd, bisect
    if exclusions is None:
        exclusions = load_exclusions()
    px = pd.read_sql_query("SELECT date, close, adj_close FROM price_daily WHERE ticker=? ORDER BY date", con, params=(ticker,))
    dv = pd.read_sql_query("SELECT date, value FROM corp_action WHERE ticker=? AND kind='dividend' ORDER BY date", con, params=(ticker,))
    if px.empty:
        raise DividendDataError("no prices for %s" % ticker)
    raw = [(d, float(v)) for d, v in zip(dv.date, dv.value)]
    raw, excluded = apply_exclusions(ticker, raw, exclusions)
    sessions = nyse_sessions(min(px.date.iloc[0], raw[0][0] if raw else px.date.iloc[0]),
                             (pd.Timestamp(max(px.date.iloc[-1], raw[-1][0] if raw else "")) + pd.Timedelta(days=10)).strftime("%Y-%m-%d"))
    sess_set = set(sessions)
    pos = {d: i for i, d in enumerate(sessions)}
    pxi = px.set_index("date")
    shifts, rows, collisions = [], {}, []
    for d, v in raw:
        t = d
        if d not in sess_set:
            t = sessions[bisect.bisect_right(sessions, d)]
            shifts.append((ticker, d, t, v))
        if t in rows:
            collisions.append((ticker, t, rows[t], v))
            rows[t] += v
        else:
            rows[t] = v
    if strict and (shifts or collisions):
        raise DividendDataError("%s: dividend on non-trading day %s / same-day collision %s - add a reviewed "
                                "known_feed_exclusion or fix the feed; no silent dedup" % (ticker, shifts, collisions))
    events, specials = [], []
    for t, div in sorted(rows.items()):
        if t > px.date.iloc[-1]:
            continue                                     # announced, not yet traded
        prev = sessions[pos[t] - 1]
        missing = [x for x in (prev, t) if x not in pxi.index]
        if missing:
            raise DividendDataError("%s ex-date %s: NYSE session(s) %s missing from price data" % (ticker, t, missing))
        i_t = pxi.index.get_loc(t)
        if pxi.index[i_t - 1] != prev:
            raise DividendDataError("%s ex-date %s: price row before t is %s, prior NYSE session is %s"
                                    % (ticker, t, pxi.index[i_t - 1], prev))
        c0, c1 = float(pxi.at[prev, "close"]), float(pxi.at[t, "close"])
        a0, a1 = float(pxi.at[prev, "adj_close"]), float(pxi.at[t, "adj_close"])
        if c0 <= div:
            raise DividendDataError("%s ex-date %s: Close_{t-1}=%.6f <= Div_t=%.6f" % (ticker, t, c0, div))
        if div > special_threshold * c0:
            specials.append((ticker, t, div, c0, div / c0))
        events.append(dict(date=t, prev_date=prev, prev_close=c0, close=c1, div=div, adj_ratio=a1 / a0,
                           crsp=crsp_ratio(c0, c1, div), yahoo=yahoo_ratio(c0, c1, div)))
    return events, shifts, specials, excluded


def log_dividend_checks(con, ticker):
    """Runs the checks and rewrites this ticker's rows in the review logs (so they reflect the current run).
    A hard failure is still logged to dividend_date_shift before it is re-raised."""
    now = now_utc()
    con.execute("DELETE FROM dividend_date_shift WHERE ticker=?", (ticker,))
    con.execute("DELETE FROM special_dividend_review WHERE ticker=?", (ticker,))
    try:
        events, shifts, specials, excluded = dividend_inputs(con, ticker)
    except DividendDataError:
        _, shifts, _, _ = dividend_inputs(con, ticker, strict=False)
        con.executemany("INSERT OR IGNORE INTO dividend_date_shift VALUES(?,?,?,?,?)", [s + (now,) for s in shifts])
        con.commit()
        raise
    con.executemany("INSERT OR IGNORE INTO special_dividend_review VALUES(?,?,?,?,?,?)", [s + (now,) for s in specials])
    con.commit()
    if excluded and os.environ.get("CALIB_DRAFT_SPEC"):        # DRAFT v1.5 item 6 (inactive in production runs)
        import draft_v15
        draft_v15.log_exclusions_applied(con, excluded)
    return events, shifts, specials, excluded


def crsp_tr_series(con, ticker, start, end):
    """Daily CRSP TR index over [start, end] using split-adjusted Close and (shift-mapped, summed) dividends."""
    import pandas as pd
    px = pd.read_sql_query("SELECT date, close, adj_close FROM price_daily WHERE ticker=? AND date BETWEEN ? AND ? ORDER BY date",
                           con, params=(ticker, start, end)).set_index("date")
    events, _, _, _ = dividend_inputs(con, ticker)
    div = pd.Series({e["date"]: e["div"] for e in events}).reindex(px.index).fillna(0.0)
    ratio = (px["close"] + div) / px["close"].shift(1)
    return ratio.fillna(1.0).cumprod(), px
