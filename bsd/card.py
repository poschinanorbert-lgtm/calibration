"""Claim card (markdown) generated from the claim YAML, so the card can never drift from the checked form.
Usage: python -m bsd.card bsd/claims/<claim>.yaml > bsd/CLAIM_CARD_<name>.md   (reads files; writes only to stdout)."""
import os, sys
from bsd.schema import load_claim, TRICKS
from bsd import quotes as Q

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LABEL_TEXT = {"insufficient_data_underpowered": "insufficient data (underpowered)",
              "supported_candidate": "supported (candidate)", "supported_underpowered": "supported, but underpowered",
              "not_supported": "not supported", "explained_by_factor": "explained by a known factor",
              "untestable": "untestable", "not_tested": "not tested"}


def render(claim, base=BASE) -> str:
    c, L = claim, []
    res = {r.quote_id: r for r in Q.verify_quotes(c, base)}
    ir, rl = c.inherited_result, c.rule_link
    L += ["# Claim card: %s" % c.claim_id,
          "**DRAFT. NOT FROZEN. Status: %s.** Nothing on this card was tested now: 0 new trials, no backtest, no database write." % c.status, "",
          "## Who said it, and when",
          "%s (%s). %s. Version we hold: %s." % (c.who.name, c.who.role, c.when.published, c.when.version_used), ""]
    L += ["## What was said (exact words, checked against the stored text)"]
    for q in c.quotes:
        r = res[q.id]
        L.append('- [%s] "%s" (%s, page %s) - %s' % (q.id, q.text, q.role, q.pdf_page, "verified verbatim" if r.ok else "NOT VERIFIED: " + r.reason))
    s = c.sources[0]
    L += ["", "Source: %s. Stored copy sha256 %s (text %s)." % (s.url, s.pdf_sha256, s.text_sha256), ""]
    L += ["## Our reading, in plain words", c.primary_reading.plain, "",
          "Asset: %s. Costs: %s" % (c.primary_reading.asset, c.cost_model.ours), "",
          "Unclear points where we had to choose (most readings the source allows are listed in the YAML):"]
    for a in c.ambiguities:
        ch = next(r.text for r in a.readings if r.id == a.chosen)
        L.append("- %s %s We chose: %s. Does the source settle it? %s." % (a.id, a.question, ch, a.stated_in_source))
    L += ["", "## Link to an existing frozen result",
          "Linked rule: %s. Match level: **%s**. Reuse of its result allowed: **%s**. Approved by the owner: %s." % (rl.linked_rule_id, rl.match_level, "yes" if rl.reuse_verdict_allowed else "no", "yes" if rl.owner_approved else "NOT YET"),
          "Why: %s" % rl.reason, "Differences from Faber's claim:"]
    L += ["- " + d for d in rl.differences]
    L += ["", "Decision record: %s, %s." % (rl.decided_by, rl.date)]
    if ir:
        L += ["", "## Inherited result (read from %s line %d, not recomputed)" % (ir.source_file, ir.source_line),
              "Window %s..%s (%d months). Label in our report: %s. Sample label: %s." % (ir.window_start, ir.window_end, ir.months, ir.label_in_source, ir.sample_label),
              "**Neutral label: %s.**" % LABEL_TEXT[ir.neutral_label], "Caveats:"]
        L += ["- " + x for x in ir.caveats]
    L += ["", "## Data fit", "Claimant data: %s" % c.data_map.claimant_universe, "Our data: %s" % c.data_map.our_data,
          "Fit: **%s**. %s" % (c.data_map.fit, c.data_map.fit_note), "Highest verdict this data can support: %s (%s)" % (c.verdict_ceiling, c.ceiling_note),
          "", "## Not tested"]
    L += ["- " + x for x in c.not_tested]
    L += ["", "## Tricks checklist (T1-T13)",
          "All %d are `not_assessable`: a tag only changes when a pre-registered test crosses its threshold. Nothing has been run for any tag." % sum(1 for t in c.tricks if t.status == "not_assessable"),
          ", ".join("%s %s" % (t.id, t.name) for t in c.tricks), "",
          "## If the owner freezes this claim",
          "Locked (one-way): the exact quotes above, the reading chosen for each unclear point (A1-A7), the benchmark, the cost model, the data scope (through %s), the link decision and the list of caveats. Any later change counts as a change to a frozen rule and needs the owner's go." % c.data_map.data_end, ""]
    return "\n".join(L)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(render(load_claim(sys.argv[1])))