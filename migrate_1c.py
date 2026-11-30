"""One-off (Slice 1B patch 1c): recompute debt_transition.delta_lev_allowed (= with_imputed_zero arm) and add
delta_lev_allowed_without, from the stored basis_prev/basis (no re-parse needed)."""
import spine_db as S, xbrl_items as X
con = S.connect(); con.execute("PRAGMA busy_timeout=60000")
cols = [r[1] for r in con.execute("PRAGMA table_info(debt_transition)")]
if "delta_lev_allowed_without" not in cols:
    con.execute("ALTER TABLE debt_transition ADD COLUMN delta_lev_allowed_without INTEGER")
before = con.execute("SELECT SUM(delta_lev_allowed) FROM debt_transition").fetchone()[0]
rows = con.execute("SELECT cik, accn, basis_prev, basis FROM debt_transition").fetchall()
con.executemany("UPDATE debt_transition SET delta_lev_allowed=?, delta_lev_allowed_without=? WHERE cik=? AND accn=?",
                [(int(X.delta_lev_allowed(p, b, "with_imputed_zero")), int(X.delta_lev_allowed(p, b, "without_imputed_zero")), c, a) for c, a, p, b in rows])
con.commit()
print("pairs", len(rows), "allowed before (old rule)", before, "| with arm", con.execute("SELECT SUM(delta_lev_allowed) FROM debt_transition").fetchone()[0],
      "| without arm", con.execute("SELECT SUM(delta_lev_allowed_without) FROM debt_transition").fetchone()[0],
      "| imputed_zero->real pairs", con.execute("SELECT COUNT(*) FROM debt_transition WHERE basis_prev='imputed_zero' AND basis IN ('total','total_from_parts','noncurrent_only','noncurrent_incl_capital_lease')").fetchone()[0])
