"""DRAFT spec v1.5 features (items 1 and 6). Inactive unless env CALIB_DRAFT_SPEC points to a DRAFT spec whose
base_spec_sha256 equals the current frozen FROZEN_SPEC.yaml hash. Production (run_slice0.bat) never sets it."""
import os, glob, json
import pandas as pd
import spine_db as S

REL_TOL = 1e-4


def draft_spec():
    p = os.environ.get("CALIB_DRAFT_SPEC")
    if not p:
        return None
    import yaml
    frozen = S.require_frozen_spec()
    with open(p, encoding="utf-8") as f:
        d = yaml.safe_load(f)
    meta = d.get("spec_meta", {})
    if meta.get("status") != "DRAFT":
        raise RuntimeError("CALIB_DRAFT_SPEC must point to a DRAFT spec")
    if meta.get("base_spec_sha256") != frozen:
        raise RuntimeError("draft base_spec_sha256 %s != frozen %s" % (meta.get("base_spec_sha256"), frozen))
    d["_sha256"] = S.sha256_file(p)
    return d


# ---------------- item 6: exclusion_applied audit ----------------
def log_exclusions_applied(con, excluded, spec_hash=None):
    """Writes one row per applied exclusion. Only when the draft is active; returns rows written."""
    if draft_spec() is None:
        return 0
    con.execute("CREATE TABLE IF NOT EXISTS exclusion_applied(run_utc TEXT, ticker TEXT, raw_date TEXT, amount REAL, spec_hash TEXT)")
    spec_hash = spec_hash or S.sha256_file(S.SPEC)       # the frozen spec that defines known_feed_exclusions
    now = S.now_utc()
    con.executemany("INSERT INTO exclusion_applied VALUES(?,?,?,?,?)", [(now, t, d, a, spec_hash) for t, d, a, *_ in excluded])
    con.commit()
    return len(excluded)


# ---------------- item 1: re-fetch revision rule ----------------
def unsplit(series_by_date, splits):
    """value_t * product(split ratios dated after t), using the snapshot's own split list."""
    s = series_by_date.copy()
    for d, r in splits:
        s[s.index < d] *= float(r)
    return s


def revision_compare(old_px, new_px, old_splits, new_splits, old_divs, new_divs, frozen_max_date):
    """old/new_px: DataFrame with Date, Close (AdjClose ignored). splits/divs: list of (date, value).
    Returns dict(status, events). status 'revised' only for real revisions (see draft spec item 1)."""
    events = []
    fz = str(frozen_max_date)
    o = old_px[old_px["Date"] <= fz].set_index("Date")["Close"].astype(float)
    n = new_px[new_px["Date"] <= fz].set_index("Date")["Close"].astype(float)   # current/incomplete day excluded
    os_, ns_ = {d: float(v) for d, v in old_splits}, {d: float(v) for d, v in new_splits}
    for d in sorted(set(os_) | set(ns_)):
        if d in os_ and d in ns_ and abs(os_[d] - ns_[d]) <= 1e-12:
            continue
        if d > fz and d in ns_ and d not in os_:
            events.append(dict(kind="new_split_expected", date=d, ratio=ns_[d]))
        else:
            events.append(dict(kind="split_changed_on_frozen_date", date=d, old=os_.get(d), new=ns_.get(d)))
    uo, un = unsplit(o, sorted(os_.items())), unsplit(n, sorted(ns_.items()))
    common = uo.index.intersection(un.index)
    rel = ((uo[common] - un[common]).abs() / uo[common].abs())
    bad = rel[rel > REL_TOL]
    for d, r in bad.items():
        events.append(dict(kind="close_revised", date=d, rel=float(r)))
    for d in sorted(set(uo.index) ^ set(un.index)):
        events.append(dict(kind="row_added_or_removed", date=d))
    ser = lambda pairs: pd.Series([float(v) for _, v in pairs], index=pd.Index([str(d) for d, _ in pairs], dtype=object), dtype=float)
    od, nd = ser(old_divs), ser(new_divs)
    od, nd = od[od.index <= fz], nd[nd.index <= fz]
    uod, und = unsplit(od, sorted(os_.items())), unsplit(nd, sorted(ns_.items()))
    for d in sorted(set(uod.index) | set(und.index)):
        if d not in uod.index or d not in und.index:
            events.append(dict(kind="dividend_added_or_removed_on_frozen_date", date=d, old=uod.get(d), new=und.get(d)))
        elif abs(uod[d] - und[d]) > REL_TOL * abs(uod[d]):
            events.append(dict(kind="dividend_revised", date=d, old=float(uod[d]), new=float(und[d])))
    real = [e for e in events if e["kind"] != "new_split_expected"]
    return dict(status="revised" if real else "match", events=events,
                max_close_rel=float(rel.max()) if len(rel) else 0.0, n_compared=int(len(common)))


def refetch_check_v15(con, ticker, fetch_date):
    """Compare the frozen snapshot with the newest refetch_* snapshot of the same day under the draft rule."""
    if draft_spec() is None:
        raise RuntimeError("draft spec not active")
    base = os.path.join(S.RAW_SPINE, fetch_date)
    ref = sorted(d for d in glob.glob(os.path.join(base, "refetch_*")) if os.path.exists(os.path.join(d, "%s_prices.csv" % ticker)))
    if not ref:
        raise RuntimeError("no refetch snapshot for %s" % ticker)
    new = ref[-1]
    def rd(d, k):
        # refetch_check (v1.4) stores only files whose hash differs; a missing file means byte-identical to the frozen one
        p = os.path.join(d, "%s_%s.csv" % (ticker, k))
        return pd.read_csv(p if os.path.exists(p) else os.path.join(base, "%s_%s.csv" % (ticker, k)))
    pairs = lambda df: list(zip(df.iloc[:, 0].astype(str), df.iloc[:, 1]))
    fz = con.execute("SELECT MAX(date) FROM price_daily WHERE ticker=?", (ticker,)).fetchone()[0]
    res = revision_compare(rd(base, "prices"), rd(new, "prices"), pairs(rd(base, "splits")), pairs(rd(new, "splits")),
                           pairs(rd(base, "dividends")), pairs(rd(new, "dividends")), fz)
    # draft results go to their own table so the frozen v1.4 revision_log (and its tests) never see draft rows
    con.execute("CREATE TABLE IF NOT EXISTS revision_log_draft15 AS SELECT * FROM revision_log WHERE 0")
    con.execute("INSERT INTO revision_log_draft15(ticker,file,checked_utc,status,rows_changed,max_abs_diff,changed_dates,new_path) "
                "VALUES(?,?,?,?,?,?,?,?)", (ticker, "draft15:all", S.now_utc(), "draft15_" + res["status"],
                                             len([e for e in res["events"] if e["kind"] != "new_split_expected"]),
                                             res["max_close_rel"], json.dumps(res["events"])[:2000], os.path.relpath(new, S.BASE)))
    con.commit()
    res["frozen_max_date"], res["new_snapshot"] = fz, os.path.relpath(new, S.BASE)
    return res
