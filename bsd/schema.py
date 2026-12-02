"""Claim form (pydantic v2, MIT). Thin glue: the library does the type/enum/length checks; the cross-field rules
below are the project's own governance rules (PLAN_DELTA_v2 s3-4, owner t161u/t165u).
This version can NOT express a frozen claim: status 'frozen' is rejected (freeze is one-way and needs the owner's go)."""
from __future__ import annotations
import re
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = "bsd-claim-0.1"
SEALED_FROM = "2021-01"          # partitions.csv: validation starts 2021-01-01. No window in a claim may reach it.

ClaimType = Literal["rule_performance", "allocation", "forecast", "track_record", "factual", "causal"]
TestabilityClass = Literal["fully_testable", "partly_testable", "untestable"]
DataFidelity = Literal["exact", "close_substitute", "substitute", "none"]
VerdictCeiling = Literal["full", "substitute_data_cap", "descriptive_only", "none"]
MatchLevel = Literal["exact", "adapted", "partial", "none"]
Status = Literal["draft", "draft_linked"]       # 'frozen' deliberately absent
TrickStatus = Literal["not_assessable", "detected", "not_detected"]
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

    @model_validator(mode="after")
    def _hashes(self):
        for h in (self.pdf_sha256, self.text_sha256):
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
    role: Literal["rule", "universe", "execution", "data", "cost", "claimed_result", "context"]

    @model_validator(mode="after")
    def _no_splice(self):
        if "..." in self.text or "\u2026" in self.text:
            raise ValueError("quote %s contains an ellipsis: a quote must be one contiguous span" % self.id)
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


class CostModel(M):
    claimant: str                        # what the claimant says about costs
    ours: str
    one_way_bps: Optional[float] = None
    multiples: list[float] = Field(default_factory=list)


class Trick(M):
    id: str
    name: str
    status: TrickStatus = "not_assessable"
    test_ref: Optional[str] = None       # a pre-registered test is required before 'detected' / 'not_detected'
    note: Optional[str] = None

    @model_validator(mode="after")
    def _ref(self):
        if self.status != "not_assessable" and not self.test_ref:
            raise ValueError("trick %s: status %s needs test_ref (a pre-registered test)" % (self.id, self.status))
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


class RuleLink(M):
    """Decision record: may this claim reuse the result of an existing frozen rule? (owner t165u)"""
    linked_rule_id: Optional[str] = None
    match_level: MatchLevel
    differences: list[str] = Field(default_factory=list)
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
        if self.match_level in ("partial", "none") and self.reuse_verdict_allowed:
            raise ValueError("a %s match may NOT inherit a verdict" % self.match_level)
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


class DataMap(M):
    claimant_universe: str
    our_data: str
    fit: Literal["exact", "close_substitute", "substitute", "none"]
    fit_note: str
    data_end: str
    not_covered: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _end(self):
        if not YM.match(self.data_end) or self.data_end >= SEALED_FROM:
            raise ValueError("data_end must be YYYY-MM and before %s" % SEALED_FROM)
        return self


class Claim(M):
    schema_version: Literal["bsd-claim-0.1"] = SCHEMA_VERSION
    claim_id: str
    status: Status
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
        if not any(q.role == "rule" for q in self.quotes):
            raise ValueError("at least one quote with role 'rule' is required")
        if [t.id for t in self.tricks] != list(TRICKS):
            raise ValueError("tricks must be exactly T1..T13 in order")
        for t in self.tricks:
            if t.name != TRICKS[t.id]:
                raise ValueError("trick %s must be named %s" % (t.id, TRICKS[t.id]))
        if self.status == "draft_linked" and self.rule_link is None:
            raise ValueError("status draft_linked needs a rule_link decision record")
        if self.rule_link is not None:
            has = self.inherited_result is not None
            if self.rule_link.reuse_verdict_allowed != has:
                raise ValueError("inherited_result must be present iff rule_link.reuse_verdict_allowed")
            if has and self.inherited_result.rule_id != self.rule_link.linked_rule_id:
                raise ValueError("inherited_result.rule_id must equal rule_link.linked_rule_id")
        elif self.inherited_result is not None:
            raise ValueError("inherited_result without a rule_link decision")
        if self.verdict_ceiling == "full" and self.data_fidelity in ("substitute", "none"):
            raise ValueError("verdict_ceiling 'full' is not allowed with %s data" % self.data_fidelity)
        return self


def load_claim(path: str) -> Claim:
    import yaml
    with open(path, encoding="utf-8") as f:
        return Claim.model_validate(yaml.safe_load(f))