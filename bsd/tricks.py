"""Trick-tag thresholds T9 / T11 / T12: DRAFT, NOT FROZEN (owner t172u asked for them in the Buffett draft; freezing them is one-way).
Pure functions on counts and calendar dates; they read no data and open no database. A tag may only become 'detected' / 'not_detected'
after these numbers are frozen by the owner and a test_ref names the pre-registered test (schema rule).
Origin of the numbers: Claude/Gemini recommendations relayed t172u (pt172u); not owner-frozen. FROZEN = False on purpose.
NOTE T9: with these rules EVERY Ken French substitution triggers T9 today, because we hold no verified overlap series
(correlation, |dSR|) between a Ken French series and the claimed benchmark; so T9 fires for the Faber, Buffett and FW cards alike
until such an overlap check exists.
NOTE T11: the second clause as worded ('< 120 months for buy-and-hold/periodic strategies with < 30 rebalances') is already covered by
'< 30 events', so for periodic strategies the 120-month floor never adds a trigger. [PROPOSAL] kept literally; for ACTIVE strategies
(signal-driven trading) both floors apply (Gemini's wording: >= 30 transitions AND >= 120 months)."""
FROZEN = False
T9 = {"corr_min": 0.98, "abs_dsr_max": 0.05}
T11 = {"min_events": 30, "min_months": 120}
T12 = {"min_months": 60}


def months_between(start: str, end: str) -> int:
    (y0, m0), (y1, m1) = [tuple(map(int, x.split("-"))) for x in (start, end)]
    return (y1 - y0) * 12 + (m1 - m0) + 1


def december_closes(start: str, end: str) -> int:
    """Calendar count of December month-ends inside the monthly window start..end (inclusive). No data needed."""
    y0, m0 = map(int, start.split("-")); y1, m1 = map(int, end.split("-"))
    return sum(1 for y in range(y0, y1 + 1) if (y, 12) >= (y0, m0) and (y, 12) <= (y1, m1))


def december_rebalances_executed(start: str, end: str) -> int:
    """December closes whose trade is followed by at least one month inside the window. A December close that is the window's LAST
    month-end is not traded: its new weights would first earn January 2021 (sealed years must not be touched)."""
    n = december_closes(start, end)
    return n - 1 if end.endswith("-12") else n


def t9_triggers(proxy_substituted: bool, overlap_corr=None, overlap_abs_dsr=None) -> bool:
    if not proxy_substituted:
        return False
    if overlap_corr is None or overlap_abs_dsr is None:        # no verified overlap data -> triggers
        return True
    return not (overlap_corr >= T9["corr_min"] and overlap_abs_dsr <= T9["abs_dsr_max"])


def t11_triggers(events: int, months: int, kind: str) -> bool:
    """kind: 'periodic' (buy-and-hold / calendar rebalancing) or 'active' (signal-driven)."""
    if kind not in ("periodic", "active"):
        raise ValueError("kind must be 'periodic' or 'active'")
    if events < T11["min_events"]:
        return True
    return kind == "active" and months < T11["min_months"]


def t12_halves(start: str, end: str):
    """50/50 chronological split of a monthly window, or None if the window is shorter than 60 months (T12 skipped).
    Odd length: the second half gets the extra month."""
    n = months_between(start, end)
    if n < T12["min_months"]:
        return None
    k = n // 2
    y, m = map(int, start.split("-"))
    def add(y, m, i):
        t = y * 12 + (m - 1) + i
        return "%04d-%02d" % (t // 12, t % 12 + 1)
    first_end = add(y, m, k - 1); second_start = add(y, m, k)
    return (start, first_end), (second_start, end)


def t12_triggers_with_benchmark(dsr_first: float, dsr_second: float) -> bool:
    """Strategies with a benchmark: dSR > 0 in one half and < 0 in the other."""
    return (dsr_first > 0 and dsr_second < 0) or (dsr_first < 0 and dsr_second > 0)


def t12_descriptive_proposal(excess_first: float, excess_second: float, mdd_first: float, mdd_second: float) -> bool:
    """[PROPOSAL, NOT APPROVED] for descriptive cards with no benchmark: trigger if the sign of the excess return over T-bills flips
    between the halves, or the larger max drawdown (as a positive number) is more than 2x the smaller one."""
    flip = (excess_first > 0 and excess_second < 0) or (excess_first < 0 and excess_second > 0)
    a, b = abs(mdd_first), abs(mdd_second)
    ratio = (max(a, b) / min(a, b)) if min(a, b) > 0 else (float("inf") if max(a, b) > 0 else 1.0)
    return flip or ratio > 2.0
