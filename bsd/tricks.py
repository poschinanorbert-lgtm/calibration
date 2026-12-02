"""Trick-tag helpers T9 / T11 / T12. T11 threshold is FROZEN (owner t177u, one-way). T9 and T12 stay draft.
Pure functions on counts, calendar dates and mismatch kind; they read no data and open no database. A tag may only become
'detected' / 'not_detected' after the numbers are frozen by the owner and a test_ref names the pre-registered test.

T9 (owner t174u/t175u): reserved for STRUCTURAL mismatches only (leveraged vs unleveraged, total-return vs price-only,
risky asset vs cash/T-bills, wrong asset class). A Ken French (or other same-class) proxy is NOT a T9 trigger; it is
recorded on the card as data_notes with proxy_status: unverified_in_repo. The 0.98 / 0.05 overlap numbers from t172u
are withdrawn from T9; measuring tracking error is a backlog item once S&P 500 total-return data is ingested.

T11 (FROZEN t177u): trigger if fewer than 30 independent trade/rebalance events; for active (signal-driven) strategies
also if fewer than 120 months. For periodic strategies the 120-month floor adds nothing beyond the event floor.

T12: 50/50 chronological split, skipped if the window is under 60 months. With a benchmark: trigger if dSR > 0 in one
half and < 0 in the other. There is NO descriptive (no-benchmark) T12 rule: a card with no benchmark leaves T12
not_assessable (owner t174u/t175u). The earlier descriptive proposal was dropped in full.

FROZEN stays False as a blanket flag: it means "not every trick in this module is frozen"."""
FROZEN = False
T9_FROZEN = False
T11_FROZEN = True
T12_FROZEN = False
T11 = {"min_events": 30, "min_months": 120}
T12 = {"min_months": 60}
T11_APPROVED_BY = "t177u"
T11_FROZEN_AT = "2026-12-02 16:35 Europe/Bucharest"
T11_RECORD = "bsd/frozen/T11_t177u.json"
T11_SHA256 = "9005fb1daedd7fba91912fa849425ddb28d1f71bd8ecbec006d6e7017c0ef016"


def t11_frozen_definition() -> bytes:
    """Canonical UTF-8 LF bytes of the frozen T11 threshold. The recorded sha256 is of exactly this payload.
    Built from the live T11 numbers, so changing min_events or min_months changes the hash."""
    return (
        "T11 small_sample\n"
        "fires if independent trade/rebalance events < %d, or months < %d for active strategies\n"
        "min_events=%d\n"
        "min_months=%d\n"
        "kinds=periodic,active\n"
        "periodic: event floor only; the month floor applies only to active\n"
        % (T11["min_events"], T11["min_months"], T11["min_events"], T11["min_months"])
    ).encode("utf-8")


# Structural mismatches only. A same-class proxy is listed so callers can be explicit; it does not trigger.
T9_STRUCTURAL = frozenset({
    "leveraged_vs_unleveraged",
    "total_return_vs_price_only",
    "risky_vs_cash_or_tbills",
    "wrong_asset_class",
})
T9_NOT_A_TRIGGER = frozenset({None, "same_class_proxy"})

# Exact wording required on Buffett's card (owner t174u/t175u).
PROXY_NOTE_KF_VS_SP500_FUND = (
    "Ken French all-US-stock market series used instead of the S&P 500 fund named in the quote; "
    "tracking difference not measured in this repo."
)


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


def t9_triggers(mismatch_kind=None) -> bool:
    """True only for a structural mismatch. same_class_proxy (e.g. Ken French all-US stocks vs an S&P 500 fund) is False."""
    if mismatch_kind in T9_NOT_A_TRIGGER:
        return False
    if mismatch_kind not in T9_STRUCTURAL:
        raise ValueError("unknown T9 mismatch_kind %r; expected one of %s or same_class_proxy" % (
            mismatch_kind, ", ".join(sorted(T9_STRUCTURAL))))
    return True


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
    """Strategies with a benchmark: dSR > 0 in one half and < 0 in the other. Not used when the card has no benchmark."""
    return (dsr_first > 0 and dsr_second < 0) or (dsr_first < 0 and dsr_second > 0)
