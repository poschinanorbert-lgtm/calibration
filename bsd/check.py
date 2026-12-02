"""CLI: python -m bsd.check bsd/claims/<claim>.yaml  -> validates the form, the quotes, the inherited result and the
provenance hashes. Exit code 0 only if everything passes. Reads files; writes nothing; no DB; no market data."""
import os, sys
from bsd.schema import load_claim
from bsd import quotes as Q, freeze as FZ

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(path, base=BASE):
    c = load_claim(path)
    problems = []
    res = Q.verify_quotes(c, base)
    for r in res:
        print("  quote %-4s %s %s %s" % (r.quote_id, "OK  " if r.ok else "FAIL", r.pages, r.reason))
        if not r.ok:
            problems.append("quote %s: %s" % (r.quote_id, r.reason))
    msg = Q.verify_inherited(c, base)
    if c.inherited_result is None:
        print("  inherited result: none (claim is UNTESTED, nothing inherited)")
    else:
        print("  inherited result: %s" % (msg or "OK (tokens on the stated line, source hash matches)"))
    if msg:
        problems.append(msg)
    for m in Q.verify_provenance(c, base):
        print("  provenance: FAIL", m); problems.append(m)
    for m in FZ.verify_claim_freeze(c, path, base):
        print("  freeze: FAIL", m); problems.append(m)
    if c.status == "frozen" and not any(x.startswith("freeze") or "sha256 mismatch" in x or "freeze record" in x for x in problems):
        print("  freeze: OK (YAML and card sha256 match the governance record)")
    print("claim %s status=%s: %s" % (c.claim_id, c.status, "ALL CHECKS PASSED" if not problems else "%d PROBLEM(S)" % len(problems)))
    return problems


if __name__ == "__main__":
    sys.exit(1 if run(sys.argv[1]) else 0)