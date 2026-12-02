"""Claim form (pydantic v2, MIT). Thin glue: the library does the type/enum/length checks; the cross-field rules
below are the project's own governance rules (PLAN_DELTA_v2 s3-4; these rules are Claude's recommendations relayed t161u-t167u, not owner decisions).
A claim may be frozen only with a complete freeze record (owner_approved, approved_by, frozen_at, record_path). Freeze is one-way and needs the owner's explicit go (t177u: T11 threshold, then the Buffett card). File sha256s live in the governance record, not inside the YAML (so the file is not hashing itself)."""
from __future__ import annotations
import re
from bsd import tricks as TK
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "bsd-claim-0.1"
SEALED_FROM = "2021-01"          # partitions.csv: validation starts 2021-01-01. No window in a claim may reach it.

ClaimType = Literal["rule_performance", "allocation", "forecast", "track_record", "factual", "causal"]
TestabilityClass = Literal["fully_testable", "partly_testable", "untestable"]
DataFidelity = Literal["exact", "close_substitute", "substitute", "none"]
VerdictCeiling = Literal["full", "substitute_data_cap", "descriptive_only", "none"]
MatchLevel = Literal["exact", "adapted", "partial", "mapping_not_equivalent", "none"]
Status = Literal["draft", "draft_linked", "frozen"]
TrickStatus = Literal["not_assessable", "detected", "not_detected"]
# Fixed order, no ad-hoc picks (owner t174u/t175u). claimant_quote first; then buy-and-hold of the traded asset
# for single-asset timing; then T-bills for multi-asset/absolute claims; none = descriptive, no comparison.
BenchmarkSource = Literal["claimant_quote", "tester_default_asset_bh", "tester_default_rf", "none"]
BENCHMARK_SOURCE_ORDER = ("claimant_quote", "tester_default_asset_bh", "tester_default_rf", "none")
AssetRisk = Literal["risky_or_equity_heavy", "cash_or_bills", "mixed_or_other"]
ProxyStatus = Literal["unverified_in_repo", "measured", "exact", "not_applicable"]
RF_CAVEAT = "beating T-bills does not show it beats holding the asset"
# neutral wording; mapping from m01.verdict labels (verdict.py:27-66) is in LABEL_MAP
NeutralLabel = Literal["supported_candidate", "supported_underpowered", "insufficient_data_underpowered",
                       "not_supported", "explained_by_factor", "untestable", "not_tested"]
LABEL_MAP = {"pass": "supported_candidate", "pass_underpowered": "supported_underpowered",
             "underpowered": "insufficient_data_underpowered", "fail": "not_supported",
             "factor_explained": "explained_by_factor", "untestable": "untestable"}

TRICKS = {"T1": "cherry_picked_window", "T2": "survivorship", "T3": "look_ahead", "T4": "hidden_costs",
          "T5": "overfit_parameters", "T6": "vague_wording", "T7": "trivially_true", "T8": "missing_denominator",
          "T9": "wrong_benchmark", "T10": "leverage_as_skill", "T11": "small_sample", "T12": "regime_dependence",
          "T13": "unverifiable_proof"}
SHA = re.compile(r"^[0-9a-f]{64}$")
TS = re.compile(r"^(\d{1,2}:)?\d{1,2}:\d{2}$")       # m:ss or h:mm:ss (caption timestamps)
YM = re.compile(r"^\d{4}-\d{2}$")


class M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Who(M):
    name: str = Field(min_length=2)
    role: str
    affiliation: Optional[str] = None


class When(M):
    published: str                       # as printed on the source (free text, e.g. 'May 2006 working paper; ...')
    version_used: str                    # exactly which version of the source we hold


class SourceQuality(M):
    """How trustworthy the stored words are. Captions made by speech recognition are only 'asr_*'."""
    grade: Literal["asr_unchecked", "asr_audio_checked", "human_transcript", "document_verified"]
    detail: str
    check_path: Optional[str] = None            # json written by the audio check
    check_sha256: Optional[str] = None
    audio_sha256: Optional[str] = None          # the audio itself is NOT committed
    models: list[str] = Field(default_factory=list)
    remaining_differences: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _q(self):
        if self.grade == "asr_audio_checked":
            if not (self.check_path and self.check_sha256 and self.audio_sha256 and self.models):
                raise ValueError("asr_audio_checked needs check_path, check_sha256, audio_sha256 and models")
        for h in (self.check_sha256, self.audio_sha256):
            if h is not None and not SHA.match(h):
                raise ValueError("sha256 must be 64 lowercase hex chars")
        return self


class Source(M):
    id: str = Field(min_length=1)
    title: str
    url: str
    pdf_path: Optional[str] = None
    pdf_sha256: Optional[str] = None
    text_path: str
    text_sha256: str
    extractor: str                       # how text_path was made from the pdf (tool + version)
    retrieved_utc: str
    note: Optional[str] = None
    kind: Literal["document", "asr_captions", "manual_captions"] = "document"
    timing_path: Optional[str] = None    # captions: json with [start_s, duration_s, text] per caption line
    timing_sha256: Optional[str] = None
    quality: Optional[SourceQuality] = None

    @model_validator(mode="after")
    def _hashes(self):
        if self.kind != "document" and not (self.timing_path and self.timing_sha256):
            raise ValueError("caption sources need timing_path and timing_sha256")
        if self.kind == "asr_captions" and (self.quality is None or self.quality.grade in ("human_transcript", "document_verified")):
            raise ValueError("auto-generated captions need a source quality of asr_unchecked or asr_audio_checked")
        for h in (self.pdf_sha256, self.text_sha256, self.timing_sha256):
            if h is not None and not SHA.match(h):
                raise ValueError("sha256 must be 64 lowercase hex chars")
        if self.pdf_path and not self.pdf_sha256:
            raise ValueError("pdf_path needs pdf_sha256")
        return self


class Quote(M):
    id: str
    source_id: str
    text: str = Field(min_length=12)
    pdf_page: Optional[int] = Field(default=None, ge=1)     # 1-based page of the stored text (pages split by form feed)
    timestamp: Optional[str] = None      # captions: start of the caption line where the quote begins (m:ss), checked
    timestamp_end: Optional[str] = None  # captions: end of the last caption line of the quote (m:ss), checked
    role: Literal["rule", "universe", "execution", "data", "cost", "claimed_result", "context"]

    @model_validator(mode="after")
    def _no_splice(self):
        if "..." in self.text or "\u2026" in self.text:
            raise ValueError("quote %s contains an ellipsis: a quote must be one contiguous span" % self.id)
        for label, val in (("timestamp", self.timestamp), ("timestamp_end", self.timestamp_end)):
            if val is not None and not TS.match(val):
                raise ValueError("quote %s: %s must be m:ss or h:mm:ss" % (self.id, label))
        if self.timestamp_end is not None and self.timestamp is None:
            raise ValueError("quote %s: timestamp_end needs timestamp" % self.id)
        return self


class Reading(M):
    id: str
    text: str


class Ambiguity(M):
    id: str
    question: str
    readings: list[Reading] = Field(min_length=2, max_length=3)
    chosen: str
    rationale: str
    stated_in_source: Literal["yes", "no", "unknown"]       # does the source itself settle it?

    @model_validator(mode="after")
    def _chosen(self):
        if self.chosen not in {r.id for r in self.readings}:
            raise ValueError("ambiguity %s: chosen reading is not one of its readings" % self.id)
        return self


class PrimaryReading(M):
    plain: str
    asset: str
    frequency: str
    signal: str
    position_rule: str
    cash_rule: str
    execution: str
    claimant_metric: str                 # what the claimant says the rule achieves (their own yardstick)
    window: str


class Benchmark(M):
    name: str
    description: str
    source: BenchmarkSource              # how this benchmark was chosen; testers may not pick ad hoc
    source_quote_ids: list[str] = Field(default_factory=list)   # required when source is claimant_quote
    asset_risk: Optional[AssetRisk] = None                      # required when source is tester_default_rf

    @model_validator(mode="after")
    def _src(self):
        if self.source == "claimant_quote" and not self.source_quote_ids:
            raise ValueError("benchmark_source claimant_quote needs source_quote_ids naming the quote that states the benchmark")
        if self.source == "none" and self.source_quote_ids:
            raise ValueError("benchmark_source none cannot cite a benchmark quote")
        if self.source == "tester_default_rf" and self.asset_risk is None:
            raise ValueError("benchmark_source tester_default_rf needs asset_risk so the T-bill caveat can be applied")
        return self


class CostModel(M):
    claimant: str                        # what the claimant says about costs
    ours: str
    one_way_bps: Optional[float] = None
    multiples: list[float] = Field(default_factory=list)


class Trick(M):
    """Every trick on the applicability list (T1..T13) must have a status. The card prints each one as DETECTED (with
    numbers), NOT DETECTED (tested, threshold not crossed), or NOT CHECKED: <reason>. Silence is not allowed."""
    id: str
    name: str
    status: TrickStatus                  # required: no default, so a missing status fails the schema
    test_ref: Optional[str] = None       # a pre-registered test is required before 'detected' / 'not_detected'
    note: Optional[str] = None
    not_checked_reason: Optional[str] = None   # required when status is not_assessable; printed after NOT CHECKED:
    numbers: Optional[str] = None              # required when status is detected; printed after DETECTED

    @model_validator(mode="after")
    def _ref(self):
        if self.status != "not_assessable" and not self.test_ref:
            raise ValueError("trick %s: status %s needs test_ref (a pre-registered test)" % (self.id, self.status))
        if self.status == "not_assessable":
            if not (self.not_checked_reason and self.not_checked_reason.strip()):
                raise ValueError("trick %s: not_assessable needs not_checked_reason (the card must print NOT CHECKED: <reason>)" % self.id)
        if self.status == "detected" and not (self.numbers and self.numbers.strip()):
            raise ValueError("trick %s: detected needs numbers" % self.id)
        return self


class Artifact(M):
    name: str
    path: str
    sha256: str
    role: str

    @model_validator(mode="after")
    def _h(self):
        if not SHA.match(self.sha256):
            raise ValueError("artifact %s: bad sha256" % self.name)
        return self


class Provenance(M):
    artifacts: list[Artifact] = Field(min_length=1)
    drafted_by: str
    drafted_utc: str
    repo_head: str
    note: Optional[str] = None


class Convention(M):
    """One convention of the claim compared with the same convention in the linked rule (checked against code, ideally by a test)."""
    id: str                              # id of an ambiguity of this claim, e.g. A2
    claim_reading: str
    rule_reading: str
    evidence: str                        # file:line of the rule's code or spec
    equivalent: bool
    basis: Literal["source_states", "source_silent_reading_chosen", "source_conflicts"] = "source_states"
    executable_test: Optional[str] = None

    @model_validator(mode="after")
    def _basis(self):
        if self.basis == "source_conflicts" and self.equivalent:
            raise ValueError("convention %s: the source conflicts with the rule, so it cannot be equivalent" % self.id)
        return self


class RuleLink(M):
    """Decision record: may this claim reuse the result of an existing frozen rule?
    Origin: Claude's recommendation, relayed by the parent agent (t165u/t167u). It is NOT an owner decision and NOT one-way."""
    origin: Literal["claude_recommendation", "gemini_recommendation", "owner_decision"] = "claude_recommendation"
    one_way: bool = False
    linked_rule_id: Optional[str] = None
    match_level: MatchLevel
    differences: list[str] = Field(default_factory=list)
    conventions_checked: list[Convention] = Field(default_factory=list)
    reuse_verdict_allowed: bool
    reason: str = Field(min_length=10)
    decided_by: str
    date: str
    owner_approved: bool = False

    @model_validator(mode="after")
    def _rules(self):
        if self.match_level == "none" and self.linked_rule_id:
            raise ValueError("match_level none cannot have a linked_rule_id")
        if self.match_level != "none" and not self.linked_rule_id:
            raise ValueError("a link needs linked_rule_id")
        if self.match_level != "exact" and not self.differences:
            raise ValueError("match_level %s must list its differences" % self.match_level)
        if self.match_level in ("partial", "none", "mapping_not_equivalent") and self.reuse_verdict_allowed:
            raise ValueError("a %s match may NOT inherit a verdict" % self.match_level)
        if self.reuse_verdict_allowed and not self.conventions_checked:
            raise ValueError("reusing a verdict needs conventions_checked (each convention compared with the rule)")
        if any(not c.equivalent for c in self.conventions_checked) and self.match_level != "mapping_not_equivalent":
            raise ValueError("a convention is not equivalent: match_level must be mapping_not_equivalent (no re-run, no verdict)")
        if self.match_level == "mapping_not_equivalent" and all(c.equivalent for c in self.conventions_checked):
            raise ValueError("mapping_not_equivalent needs at least one non-equivalent convention")
        return self


class InheritedResult(M):
    """An existing frozen result quoted, never recomputed here. new_trials must be 0."""
    rule_id: str
    source_file: str
    source_line: int = Field(ge=1)
    source_sha256: str
    required_tokens: list[str] = Field(min_length=1)    # strings that must appear on that line (numbers copied from it)
    spec_sha256: str
    label_in_source: str
    neutral_label: NeutralLabel
    sample_label: str                                   # e.g. exploratory_posthoc
    window_start: str
    window_end: str
    months: int
    caveats: list[str] = Field(min_length=1)
    new_trials: int = 0

    @model_validator(mode="after")
    def _chk(self):
        if self.new_trials != 0:
            raise ValueError("inherited result must add 0 trials")
        if not (YM.match(self.window_start) and YM.match(self.window_end)):
            raise ValueError("window must be YYYY-MM")
        if self.window_end >= SEALED_FROM:
            raise ValueError("window reaches the sealed years (>= %s)" % SEALED_FROM)
        if not SHA.match(self.source_sha256) or not SHA.match(self.spec_sha256):
            raise ValueError("bad sha256")
        return self


class ClaimPart(M):
    """The claim split into parts, each marked testable or untestable BEFORE any data is looked at."""
    id: str
    text: str
    quote_ids: list[str] = Field(min_length=1)
    testability: Literal["testable", "untestable"]
    why: str
    needs: Optional[str] = None          # for an untestable part: what would have to exist for it to become testable

    @model_validator(mode="after")
    def _needs(self):
        if self.testability == "untestable" and not self.needs:
            raise ValueError("part %s is untestable: say what would make it testable (needs)" % self.id)
        return self


class TrialDef(M):
    """One counted trial: a run that produces its OWN headline result. Sensitivity rows are not trials."""
    id: str
    kind: Literal["descriptive", "hypothesis_test"]
    metric: str
    benchmark: str
    cost_tier: str
    window: str
    headline_verdict: bool
    holm_family: str                     # 'descriptive_only' or the id of a hypothesis Holm family
    exclude_from_holm: bool

    @model_validator(mode="after")
    def _holm(self):
        if self.kind == "descriptive" and not (self.holm_family == "descriptive_only" and self.exclude_from_holm):
            raise ValueError("a descriptive trial must be holm_family 'descriptive_only' with exclude_from_holm true (never in a Holm/DSR denominator)")
        if self.kind == "hypothesis_test" and (self.holm_family == "descriptive_only" or self.exclude_from_holm):
            raise ValueError("a hypothesis test needs a real Holm family and cannot be excluded from it")
        return self


class FixedDesign(M):
    """Everything a later data run would use, written down before any data run. The drafter looked at no returns."""
    fixed_before_any_data_run: bool
    returns_viewed_by_drafter: bool
    purpose_note: str
    equity_proxy: str
    bill_proxy: str
    weights: str
    dividend_treatment: str
    rebalance_rule: str
    rebalance_execution: str
    cost_rule: str
    fee_source: str
    window_start: str
    window_end: str
    window_rule: str                     # how the window was chosen, without data
    months: int = Field(ge=1)
    descriptive_only_window: Optional[str] = None
    trials: list[TrialDef] = Field(min_length=1)
    n_trials: int = Field(ge=1)
    sensitivity_rows: list[str] = Field(default_factory=list)
    trial_count_rule: str
    trial_log_write: Literal["only_when_run"]            # nothing is written to trial_log by a draft
    trial_log_note: str
    rebalance_events_calendar: int = Field(ge=0)         # December month-ends inside the window, from the calendar
    rebalance_events_executed: int = Field(ge=0)         # those that are traded (the last close of the window is not)
    holm_family_id: Optional[str] = None
    holm_family_size: Optional[int] = None
    holm_note: str
    data_run_gate: str

    @model_validator(mode="after")
    def _chk(self):
        if not self.fixed_before_any_data_run or self.returns_viewed_by_drafter:
            raise ValueError("design must be fixed before any data run, with no returns viewed")
        if not (YM.match(self.window_start) and YM.match(self.window_end)):
            raise ValueError("window must be YYYY-MM")
        if self.window_end >= SEALED_FROM:
            raise ValueError("window reaches the sealed years (>= %s)" % SEALED_FROM)
        if self.window_start > self.window_end:
            raise ValueError("window start after end")
        y0, m0 = map(int, self.window_start.split("-")); y1, m1 = map(int, self.window_end.split("-"))
        if (y1 - y0) * 12 + (m1 - m0) + 1 != self.months:
            raise ValueError("months does not match the window")
        if self.rebalance_events_calendar != TK.december_closes(self.window_start, self.window_end):
            raise ValueError("rebalance_events_calendar does not match the December month-ends of the window")
        if self.rebalance_events_executed != TK.december_rebalances_executed(self.window_start, self.window_end):
            raise ValueError("rebalance_events_executed does not match the calendar rule (the window's last close is not traded)")
        if self.n_trials != len(self.trials):
            raise ValueError("n_trials must equal the number of trials listed")
        if not all(tr.headline_verdict for tr in self.trials):
            raise ValueError("a run without its own headline verdict is a sensitivity row, not a trial")
        tests = [tr for tr in self.trials if tr.kind == "hypothesis_test"]
        if self.holm_family_id is None:
            if self.holm_family_size is not None or tests:
                raise ValueError("hypothesis-test trials need a holm_family_id; no family means no family size")
        elif self.holm_family_size is None or self.holm_family_size < len(tests):
            raise ValueError("holm_family_size must be given and cover the family's tests")
        return self


class CandidateTag(M):
    """A trick tag we EXPECT might apply. It may only become detected/not_detected after the threshold is FROZEN by the owner
    (before any data) and a pre-registered test exists. Until then it is a candidate: draft threshold, what is missing, and
    whether the draft rule would fire (decided from the form and the calendar only, never from returns)."""
    trick_id: str
    trigger_quote_ids: list[str] = Field(min_length=1)
    threshold_frozen: bool = False
    threshold: Optional[str] = None
    draft_threshold: Optional[str] = None                 # [PROPOSAL] text, NOT frozen
    draft_origin: Optional[str] = None
    evaluable_from_form: bool = False                     # can the draft rule be decided without any returns?
    would_trigger_now: Optional[bool] = None
    evidence: Optional[str] = None
    missing: list[str] = Field(default_factory=list)
    proposal: str                                         # free text, [PROPOSAL] only

    @model_validator(mode="after")
    def _c(self):
        if self.trick_id not in TRICKS:
            raise ValueError("candidate tag: unknown trick %s" % self.trick_id)
        if self.threshold_frozen and not self.threshold:
            raise ValueError("candidate tag %s: a frozen threshold must be written" % self.trick_id)
        if not self.threshold_frozen and not self.missing:
            raise ValueError("candidate tag %s: list the missing thresholds" % self.trick_id)
        if self.would_trigger_now is not None and not (self.evaluable_from_form and self.evidence):
            raise ValueError("candidate tag %s: would_trigger_now needs evaluable_from_form and evidence" % self.trick_id)
        return self


class DataMap(M):
    claimant_universe: str
    our_data: str
    fit: Literal["exact", "close_substitute", "substitute", "none"]
    fit_note: str
    data_end: str
    not_covered: list[str] = Field(default_factory=list)
    proxy_status: Optional[ProxyStatus] = None
    data_notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _end(self):
        if not YM.match(self.data_end) or self.data_end >= SEALED_FROM:
            raise ValueError("data_end must be YYYY-MM and before %s" % SEALED_FROM)
        if self.proxy_status == "unverified_in_repo" and not self.data_notes:
            raise ValueError("proxy_status unverified_in_repo needs data_notes stating what is unmeasured")
        return self


class FreezeRecord(M):
    """Owner's one-way freeze of this claim form. File hashes are in record_path, checked by bsd.freeze / bsd.check."""
    owner_approved: Literal[True]
    approved_by: str
    frozen_at: str                       # e.g. 2026-12-02 17:06 Europe/Bucharest
    record_path: str                     # governance record with yaml_sha256 and card_sha256
    yaml_path: str
    card_path: str

    @model_validator(mode="after")
    def _r(self):
        if not self.approved_by.strip():
            raise ValueError("freeze record needs approved_by")
        if "Europe/Bucharest" not in self.frozen_at:
            raise ValueError("frozen_at must be a clock time in Europe/Bucharest")
        if not self.record_path or not self.yaml_path or not self.card_path:
            raise ValueError("freeze record needs record_path, yaml_path and card_path")
        return self


class Claim(M):
    schema_version: Literal["bsd-claim-0.1"] = SCHEMA_VERSION
    claim_id: str
    status: Status
    freeze: Optional[FreezeRecord] = None
    who: Who
    when: When
    sources: list[Source] = Field(min_length=1)
    quotes: list[Quote] = Field(min_length=1)
    claim_type: ClaimType
    testability_class: TestabilityClass
    data_fidelity: DataFidelity
    verdict_ceiling: VerdictCeiling
    ceiling_note: str
    primary_reading: PrimaryReading
    ambiguities: list[Ambiguity]
    benchmark: Benchmark
    cost_model: CostModel
    data_map: DataMap
    tricks: list[Trick]
    provenance: Provenance
    rule_link: Optional[RuleLink] = None
    inherited_result: Optional[InheritedResult] = None
    not_tested: list[str] = Field(default_factory=list)
    parts: list[ClaimPart] = Field(default_factory=list)
    design: Optional[FixedDesign] = None
    candidate_tags: list[CandidateTag] = Field(default_factory=list)

    @model_validator(mode="after")
    def _cross(self):
        sids = [s.id for s in self.sources]
        if len(set(sids)) != len(sids):
            raise ValueError("duplicate source ids")
        qids = [q.id for q in self.quotes]
        if len(set(qids)) != len(qids):
            raise ValueError("duplicate quote ids")
        for q in self.quotes:
            if q.source_id not in sids:
                raise ValueError("quote %s: unknown source %s" % (q.id, q.source_id))
        for pt in self.parts:
            for qid in pt.quote_ids:
                if qid not in qids:
                    raise ValueError("part %s: unknown quote %s" % (pt.id, qid))
        if self.parts and self.testability_class == "partly_testable":
            kinds = {pt.testability for pt in self.parts}
            if kinds != {"testable", "untestable"}:
                raise ValueError("partly_testable needs at least one testable and one untestable part")
        frozen_tags = {ct.trick_id for ct in self.candidate_tags if ct.threshold_frozen}
        for ct in self.candidate_tags:
            for qid in ct.trigger_quote_ids:
                if qid not in qids:
                    raise ValueError("candidate tag %s: unknown trigger quote %s" % (ct.trick_id, qid))
            if ct.threshold_frozen and not getattr(TK, ct.trick_id + "_FROZEN", False):
                raise ValueError("candidate tag %s: the threshold is not frozen in bsd/tricks.py (owner approved T11 only, t177u)" % ct.trick_id)
        for tr in self.tricks:
            if tr.status != "not_assessable" and tr.id not in frozen_tags:
                raise ValueError("trick %s: a tag needs a trigger quote and a threshold frozen before data" % tr.id)
        if self.status == "frozen":
            if self.freeze is None:
                raise ValueError("status frozen needs a freeze record (owner_approved, approved_by, frozen_at, record_path)")
        elif self.freeze is not None:
            raise ValueError("a freeze record is only allowed when status is frozen")
        if not any(q.role == "rule" for q in self.quotes):
            raise ValueError("at least one quote with role 'rule' is required")
        if [t.id for t in self.tricks] != list(TRICKS):
            raise ValueError("tricks must be exactly T1..T13 in order")
        for t in self.tricks:
            if t.name != TRICKS[t.id]:
                raise ValueError("trick %s must be named %s" % (t.id, TRICKS[t.id]))
            if t.status is None:
                raise ValueError("trick %s: every applicable trick needs a status" % t.id)
        for qid in self.benchmark.source_quote_ids:
            if qid not in qids:
                raise ValueError("benchmark source_quote_ids: unknown quote %s" % qid)
        if self.status == "draft_linked" and self.rule_link is None:
            raise ValueError("status draft_linked needs a rule_link decision record")
        if self.rule_link is not None:
            has = self.inherited_result is not None
            if self.rule_link.reuse_verdict_allowed != has:
                raise ValueError("inherited_result must be present iff rule_link.reuse_verdict_allowed")
            if has and self.inherited_result.rule_id != self.rule_link.linked_rule_id:
                raise ValueError("inherited_result.rule_id must equal rule_link.linked_rule_id")
            aids = {a.id for a in self.ambiguities}
            for cv in self.rule_link.conventions_checked:
                if cv.id not in aids:
                    raise ValueError("convention %s is not an ambiguity id of this claim" % cv.id)
        elif self.inherited_result is not None:
            raise ValueError("inherited_result without a rule_link decision")
        if self.verdict_ceiling == "full" and self.data_fidelity in ("substitute", "none"):
            raise ValueError("verdict_ceiling 'full' is not allowed with %s data" % self.data_fidelity)
        return self


def load_claim(path: str) -> Claim:
    import yaml
    with open(path, encoding="utf-8") as f:
        return Claim.model_validate(yaml.safe_load(f))