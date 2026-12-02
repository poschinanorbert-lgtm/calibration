"""Claim card (markdown) generated from the claim YAML, so the card can never drift from the checked form.
Usage: python -m bsd.card bsd/claims/<claim>.yaml > bsd/CLAIM_CARD_<name>.md   (reads files; writes only to stdout)."""
import os, sys
from bsd.schema import load_claim, TRICKS, RF_CAVEAT, BENCHMARK_SOURCE_ORDER
from bsd import quotes as Q

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def trick_line(t) -> str:
    """One visible checklist line. Raises if the trick has no printable status (schema should already have caught this)."""
    if t.status == "detected":
        if not t.numbers:
            raise ValueError("trick %s: DETECTED needs numbers" % t.id)
        badge = "DETECTED (%s)" % t.numbers
    elif t.status == "not_detected":
        badge = "NOT DETECTED (tested, threshold not crossed)"
    elif t.status == "not_assessable":
        if not (t.not_checked_reason and t.not_checked_reason.strip()):
            raise ValueError("trick %s: NOT CHECKED needs a reason" % t.id)
        badge = "NOT CHECKED: %s" % t.not_checked_reason
    else:
        raise ValueError("trick %s: no printable status" % t.id)
    return "- %s %s: %s" % (t.id, t.name, badge)


def render_tricks(claim) -> list:
    if [t.id for t in claim.tricks] != list(TRICKS):
        raise ValueError("renderer: applicability list must be exactly T1..T13 in order; a missing trick cannot be omitted")
    lines = [trick_line(t) for t in claim.tricks]
    if len(lines) != len(TRICKS):
        raise ValueError("renderer omitted a trick")
    return lines


LABEL_TEXT = {"insufficient_data_underpowered": "insufficient data (underpowered)",
              "supported_candidate": "supported (candidate)", "supported_underpowered": "supported, but underpowered",
              "not_supported": "not supported", "explained_by_factor": "explained by a known factor",
              "untestable": "untestable", "not_tested": "not tested"}


def render(claim, base=BASE) -> str:
    c, L = claim, []
    res = {r.quote_id: r for r in Q.verify_quotes(c, base)}
    ir, rl = c.inherited_result, c.rule_link
    if c.status == "frozen":
        fr = c.freeze
        L += ["# Claim card: %s" % c.claim_id,
              "**FROZEN.** Status: frozen. Owner-approved one-way freeze: %s at %s. Record: %s." % (fr.approved_by, fr.frozen_at, fr.record_path),
              "Nothing on this card was tested as a data run: 0 new trials, no backtest, no database write. A data run still needs a separate owner flag (not created by this freeze).", ""]
    else:
        L += ["# Claim card: %s" % c.claim_id,
              "**DRAFT. NOT FROZEN. Status: %s.** Nothing on this card was tested now: 0 new trials, no backtest, no database write." % c.status, ""]
    L += ["## Who said it, and when",
          "%s (%s). %s. Version we hold: %s." % (c.who.name, c.who.role, c.when.published, c.when.version_used), ""]
    L += ["## What was said (exact words, checked against the stored text)"]
    for q in c.quotes:
        r = res[q.id]
        if q.timestamp and q.timestamp_end:
            where = "at %s-%s" % (q.timestamp, q.timestamp_end)
        elif q.timestamp:
            where = "at %s" % q.timestamp
        else:
            where = "page %s" % q.pdf_page
        L.append('- [%s] "%s" (%s, %s) - %s' % (q.id, q.text, q.role, where, "verified verbatim" if r.ok else "NOT VERIFIED: " + r.reason))
    s = c.sources[0]
    if s.pdf_sha256:
        L += ["", "Source: %s. Stored copy sha256 %s (text %s)." % (s.url, s.pdf_sha256, s.text_sha256), ""]
    else:
        L += ["", "Source: %s. Stored text sha256 %s; timing file sha256 %s." % (s.url, s.text_sha256, s.timing_sha256), ""]
    if s.quality is not None:
        q = s.quality
        L += ["**Source quality: %s.** %s" % (q.grade.replace("_", " ").upper(), q.detail)]
        if q.models:
            L.append("Audio check models: %s. Audio sha256 %s (the audio is not committed). Check file: %s (sha256 %s)." % (", ".join(q.models), q.audio_sha256, q.check_path, q.check_sha256))
        L += ["- Difference vs the captions: " + x for x in q.remaining_differences]
        L.append("")
    L += ["## Our reading, in plain words", c.primary_reading.plain, "",
          "Asset: %s. Costs: %s" % (c.primary_reading.asset, c.cost_model.ours),
          "Benchmark: %s. Source: %s (fixed order: %s; no ad-hoc picks). %s" % (
              c.benchmark.name, c.benchmark.source, ", ".join(BENCHMARK_SOURCE_ORDER), c.benchmark.description),
          ]
    if c.benchmark.source == "tester_default_rf" and c.benchmark.asset_risk == "risky_or_equity_heavy":
        L.append("Caveat: %s." % RF_CAVEAT)
    L += ["",
          "Unclear points where we had to choose (most readings the source allows are listed in the YAML):"]
    for a in c.ambiguities:
        ch = next(r.text for r in a.readings if r.id == a.chosen)
        L.append("- %s %s We chose: %s. Does the source settle it? %s." % (a.id, a.question, ch, a.stated_in_source))
    L += ["", "## Link to an existing frozen result",
          "Linked rule: %s. Match level: **%s**. Reuse of its result allowed: **%s**. Approved by the owner: %s." % (rl.linked_rule_id, rl.match_level, "yes" if rl.reuse_verdict_allowed else "no", "yes" if rl.owner_approved else "NOT YET"),
          "Why: %s" % rl.reason, "Differences from the claim as made:"]
    L += ["- " + d for d in rl.differences]
    if rl.conventions_checked:
        L += ["", "Convention check against the linked rule (each one is backed by a test that runs the rule's own code on made-up numbers):"]
        L += ["- %s: %s (%s) | claim: %s | rule: %s | %s" % (cv.id, "SAME" if cv.equivalent else "DIFFERENT", cv.basis.replace("_", " "),
                                                            cv.claim_reading, cv.rule_reading, cv.evidence) for cv in rl.conventions_checked]
    L += ["", "Decision record: %s, %s. Origin: %s. One-way step: %s." % (rl.decided_by, rl.date, rl.origin, "yes" if rl.one_way else "no")]
    if not ir:
        L += ["", "## Verdict status", "**UNTESTED.** No result is inherited: the link is '%s'." % rl.match_level]
    if ir:
        L += ["", "## Inherited result (read from %s line %d, not recomputed)" % (ir.source_file, ir.source_line),
              "Window %s..%s (%d months). Label in our report: %s. Sample label: %s." % (ir.window_start, ir.window_end, ir.months, ir.label_in_source, ir.sample_label),
              "**Neutral label: %s.**" % LABEL_TEXT[ir.neutral_label], "Caveats:"]
        L += ["- " + x for x in ir.caveats]
    if c.parts:
        L += ["", "## Testable and untestable parts (decided before any data was looked at)"]
        for pt in c.parts:
            L.append("- [%s] **%s**: %s (quotes %s). Why: %s%s" % (pt.id, pt.testability.upper(), pt.text, ", ".join(pt.quote_ids), pt.why,
                                                                 (" Needs: " + pt.needs) if pt.needs else ""))
    if c.design:
        d = c.design
        L += ["", "## Test design, fixed before any data run (the drafter looked at NO returns)",
              "**Purpose: %s**" % d.purpose_note,
              "- Equity sleeve: %s" % d.equity_proxy, "- Bond sleeve: %s" % d.bill_proxy, "- Weights: %s" % d.weights,
              "- Dividends: %s" % d.dividend_treatment,
              "- Rebalancing: %s" % d.rebalance_rule, "- Rebalance execution: %s" % d.rebalance_execution,
              "- Costs: %s" % d.cost_rule, "- Fee source: %s" % d.fee_source,
              "- Primary window: %s..%s (%d months). How chosen, without data: %s" % (d.window_start, d.window_end, d.months, d.window_rule)]
        if d.descriptive_only_window:
            L.append("- Descriptive-only window: %s" % d.descriptive_only_window)
        L += ["", "Trials (n_trials = %d). Rule: %s" % (d.n_trials, d.trial_count_rule)]
        L += ["- %s (%s): metric %s; benchmark %s; cost tier %s; window %s; Holm family %s, excluded from Holm/DSR: %s" % (
            tr.id, tr.kind, tr.metric, tr.benchmark, tr.cost_tier, tr.window, tr.holm_family, "yes" if tr.exclude_from_holm else "no") for tr in d.trials]
        L += ["trial_log: %s. %s" % (d.trial_log_write.replace("_", " "), d.trial_log_note),
              "December rebalances in the window (calendar count): %d; traded: %d." % (d.rebalance_events_calendar, d.rebalance_events_executed)]
        L += ["", "Sensitivity rows under the primary run (not trials, no headline verdicts):"]
        L += ["- " + x for x in d.sensitivity_rows]
        L += ["", "Holm family: %s (size M = %s). %s" % (d.holm_family_id or "none", d.holm_family_size if d.holm_family_size is not None else "n/a", d.holm_note),
              "Gate before any data run: %s" % d.data_run_gate]
    if c.candidate_tags:
        L += ["", "## Candidate trick tags (NOT tags: thresholds are not frozen, nothing is assessed)"]
        for ct in c.candidate_tags:
            fire = {True: "YES", False: "no", None: "cannot be decided without returns"}[ct.would_trigger_now]
            ev = (" (" + ct.evidence + ")") if ct.evidence else ""
            if ct.threshold_frozen:
                L.append("- %s %s: trigger quote(s) %s. Threshold frozen: yes. Frozen rule: %s Would it fire now? %s%s Note: %s" % (
                    ct.trick_id, TRICKS[ct.trick_id], ", ".join(ct.trigger_quote_ids),
                    ct.threshold or "missing.", fire, ev, ct.proposal))
            else:
                L.append("- %s %s: trigger quote(s) %s. Threshold frozen: NO. Draft rule [PROPOSAL, not frozen]: %s Would the draft fire now? %s%s Missing before a freeze: %s. Note: %s" % (
                    ct.trick_id, TRICKS[ct.trick_id], ", ".join(ct.trigger_quote_ids),
                    ct.draft_threshold or "none yet.", fire, ev,
                    "; ".join(ct.missing) if ct.missing else "nothing", ct.proposal))
    L += ["", "## Data fit", "Claimant data: %s" % c.data_map.claimant_universe, "Our data: %s" % c.data_map.our_data,
          "Fit: **%s**. %s" % (c.data_map.fit, c.data_map.fit_note)]
    if c.data_map.proxy_status:
        L.append("Proxy status: **%s**." % c.data_map.proxy_status)
    L += ["- %s" % n for n in c.data_map.data_notes]
    L += ["Highest verdict this data can support: %s (%s)" % (c.verdict_ceiling, c.ceiling_note),
          "", "## Not tested"]
    L += ["- " + x for x in c.not_tested]
    L += ["", "## Tricks checklist (T1-T13)",
          "Every applicable trick is listed. Silence never reads as clearance. A tag only becomes DETECTED or NOT DETECTED after a frozen threshold and a pre-registered test."]
    L += render_tricks(c)
    if c.status == "frozen":
        L += ["",
              "## This claim is frozen",
              "Locked (one-way, %s at %s): the exact quotes above, the reading chosen for each unclear point (%s), the benchmark, the cost model, the data scope (through %s), the link decision, the list of caveats, the test design, and the trick statuses as printed. A later edit of the YAML or the card fails the hash check. A data run is a separate step and was not approved." % (
                  c.freeze.approved_by, c.freeze.frozen_at, "%s-%s" % (c.ambiguities[0].id, c.ambiguities[-1].id), c.data_map.data_end), ""]
    else:
        L += ["",
              "## If the owner freezes this claim",
              "Locked (one-way): the exact quotes above, the reading chosen for each unclear point (%s), the benchmark, the cost model, the data scope (through %s), the link decision and the list of caveats. Any later change counts as a change to a frozen rule and needs the owner's go." % ("%s-%s" % (c.ambiguities[0].id, c.ambiguities[-1].id), c.data_map.data_end), ""]
    return "\n".join(L)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout.write(render(load_claim(sys.argv[1])))