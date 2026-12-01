"""v2.3 DRAFT (t136u): PREPARES the trial_log rows for v2.3 (spine.db table trial_log(id, name, source, created_utc)).
prepare() writes m01/trial_log_v23_pending.json and inserts NOTHING. apply() inserts the rows; it is run only after the
owner's sign-off #2 and the external timestamp, with the frozen spec hash and commit filled in (python -m
m01.trial_log_v23 apply <spec_sha256> <commit>). Rows: one governance row 'spec_v2.3' (source 'sha256:<hash> commit <c>')
that m01/unlock_verify.py checks; 215 rows for the step-4 (v2.2) long-short run already done (never logged before);
215 v2.3 long-short re-run rows; 215 long-only rows; Tier 1 rule_11 (new) plus status notes for rule_02/03/07/08."""
import os, sys, json, sqlite3, datetime as dt
from m01 import ls_v23 as L, unlock_verify as U

PENDING = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trial_log_v23_pending.json")
COMBOS = ("C1", "C2", "C3")


def rows(spec_sha="<SPEC_v2.3 sha256 at freeze>", commit="<freeze commit>"):
    names = sorted(L.doc23()) + list(COMBOS)
    out = [dict(id=U.TRIAL_ID, name="SPEC_v2.3 FROZEN (owner sign-off #2)", source="sha256:%s commit %s" % (spec_sha, commit))]
    out += [dict(id="ls22_" + n, name="LS_%s_v2.2_step4" % n, source="t129u commit f984414 (FROZEN_SPEC_v2.2)") for n in names]
    out += [dict(id="ls23_" + n, name="LS_%s_v2.3_costfix" % n, source="SPEC_v2.3 sha256:%s" % spec_sha) for n in names]
    out += [dict(id="lo23_" + n, name="LongOnly_CAPMalpha_%s_v2.3" % n, source="SPEC_v2.3 sha256:%s" % spec_sha) for n in names]
    out += [dict(id="rule_11", name="Faber_SMA10m_Timing", source="Faber 2007 JWM 9(4) 69-79; SPEC_v2.3 sha256:%s" % spec_sha)]
    return out


def prepare(path=PENDING):
    r = rows()
    notes = dict(existing_rows_used={"rule_01": "benchmark (buy-and-hold)", "rule_02": "= T2 BLL 1-200 day SMA",
                                     "rule_03": "tested as T3 long/flat 12-month TSMOM (dual/relative part not implementable)",
                                     "rule_04": "control (coin flip), reported", "rule_07": "NOT tested in v2.3 (no published source)",
                                     "rule_08": "NOT tested in v2.3 (no verified published source)"},
                 n_new_rows=len(r), n_new_trials=len(r) - 1, status="PENDING: not inserted; insert only after sign-off #2")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dict(notes=notes, rows=r), fh, indent=1)
    return notes


def apply(spec_sha, commit, spine_db=U.SPINE_DB):
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    con = sqlite3.connect(spine_db)
    with con:
        con.executemany("INSERT INTO trial_log(id,name,source,created_utc) VALUES(?,?,?,?)",
                        [(x["id"], x["name"], x["source"], now) for x in rows(spec_sha, commit)])
    con.close()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "apply":
        apply(sys.argv[2], sys.argv[3])
    else:
        print(json.dumps(prepare()))
