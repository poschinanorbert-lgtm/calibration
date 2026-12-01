"""PROPOSAL (t113u): strict verdict precedence as a pure function. Not applied to any real rule in M0.1.
Units: every effect quantity (point_estimate, ci_low, ci_high, mde, sesoi, factor_check estimates) is in the same unit
(Tier 1: annualised Sharpe-ratio difference dSR, post-1x costs, versus buy-and-hold)."""
import math
from m01 import config as K

RULE_TYPES = ("timing", "single_stock", "industry")
FACTOR_KINDS = {"timing": ("treynor_mazuy", "henriksson_merton"),          # UNVERIFIED - from memory (t113u)
                "industry": ("factor_umd_alpha",),
                "single_stock": ("factor_umd_alpha",)}                    # single_stock kind: PROPOSAL default, not in t113u text


def _finite(*xs):
    return all(x is not None and isinstance(x, (int, float)) and math.isfinite(x) for x in xs)


def breadth_ok(rule_type, leg_breadth_median=None, leg_breadth_p10=None, cfg=K.LEG_BREADTH):
    """True / False; None when the rule type has no breadth requirement (timing)."""
    c = cfg[rule_type]
    if c is None:
        return None
    if rule_type == "single_stock":
        return _finite(leg_breadth_median, leg_breadth_p10) and leg_breadth_median >= c["median_min"] and leg_breadth_p10 >= c["p10_min"]
    return _finite(leg_breadth_median) and leg_breadth_median >= c["median_min"]


def verdict(rule_type, usable_months, point_estimate, ci_low, ci_high, fdr_q, mde, factor_check=None,
            leg_breadth_median=None, leg_breadth_p10=None, sesoi=K.SESOI_DSR_ANNUAL, min_months=K.MIN_USABLE_MONTHS,
            q_max=K.FDR_Q_MAX):
    """Strict precedence (first matching step wins):
    1 untestable: usable_months < 24 OR (where applicable) leg breadth below the minimum
    2 fail: ci_high < SESOI
    3/4 raw pass = ci_low > 0 AND fdr_q < 0.10 AND point_estimate >= SESOI;
        a raw pass whose factor/timing-adjusted check has estimate <= 0 OR ci_low <= 0 -> factor_explained (step 4);
        otherwise pass, or pass_underpowered when MDE > SESOI (step 3)
    5 underpowered: everything else.
    factor_check: dict(kind=..., estimate=..., ci_low=...); REQUIRED when a raw pass is reached (a raw pass with no
    factor check raises ValueError - never a silent pass). Returns dict(verdict, step, reason)."""
    if rule_type not in RULE_TYPES:
        raise ValueError("unknown rule_type %r" % rule_type)
    if not _finite(usable_months) or usable_months < min_months:
        return dict(verdict="untestable", step=1, reason="usable_months %s < %d" % (usable_months, min_months))
    b = breadth_ok(rule_type, leg_breadth_median, leg_breadth_p10)
    if b is False:
        return dict(verdict="untestable", step=1, reason="leg breadth below minimum (%s)" % rule_type)
    if not _finite(point_estimate, ci_low, ci_high, fdr_q, mde):
        raise ValueError("non-finite statistic passed to verdict()")
    if ci_low > ci_high:
        raise ValueError("ci_low > ci_high")
    if ci_high < sesoi:
        return dict(verdict="fail", step=2, reason="ci_high %.6g < SESOI %.6g" % (ci_high, sesoi))
    raw_pass = ci_low > 0 and fdr_q < q_max and point_estimate >= sesoi
    if raw_pass:
        if factor_check is None:
            raise ValueError("raw pass reached without factor_check (required; no silent pass)")
        if factor_check.get("kind") not in FACTOR_KINDS[rule_type]:
            raise ValueError("factor_check kind %r not allowed for %s" % (factor_check.get("kind"), rule_type))
        fe, fl = factor_check.get("estimate"), factor_check.get("ci_low")
        if not _finite(fe, fl):
            raise ValueError("non-finite factor_check")
        if fe <= 0 or fl <= 0:
            return dict(verdict="factor_explained", step=4, reason="%s estimate %.6g / ci_low %.6g <= 0" % (factor_check["kind"], fe, fl))
        if mde > sesoi:
            return dict(verdict="pass_underpowered", step=3, reason="raw pass, factor check > 0, MDE %.6g > SESOI" % mde)
        return dict(verdict="pass", step=3, reason="raw pass, factor check > 0, MDE <= SESOI")
    return dict(verdict="underpowered", step=5, reason="no earlier step matched")


def action(verdict_label):
    """PROPOSAL verdict -> action mapping (t113u)."""
    return K.VERDICT_ACTION[verdict_label]
