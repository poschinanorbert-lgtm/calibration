"""Quote checker + provenance checks. Standard library only.

NORMALIZATION (applied to BOTH the stored source text and the quote; nothing else is forgiven):
  1. Unicode NFKC (folds ligatures such as 'fi' and full-width forms).
  2. Soft hyphens and zero-width spaces removed.
  3. Curly single quotes -> ', curly double quotes -> ", all dash/minus variants (U+2010-2015, U+2212) -> '-'.
  4. Every run of whitespace (spaces, tabs, line breaks, page breaks) -> one space; ends trimmed.
NOT forgiven: letter case (matching is case-SENSITIVE), words, numbers, punctuation, a hyphen split across a line end,
and ellipses (the schema rejects '...' inside a quote: a quote is one contiguous span).
A quote may carry pdf_page (1-based, pages of the stored text split on form feed). If given, the quote must be found ON
that page; a quote that spans two pages is found on neither and must be given without pdf_page."""
import hashlib, json, os, re, unicodedata
from dataclasses import dataclass, field

_DASH = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("\u00ad", "").replace("\u200b", "")
    for a in "\u2018\u2019\u201a\u201b":
        s = s.replace(a, "'")
    for a in "\u201c\u201d\u201e\u201f":
        s = s.replace(a, '"')
    for a in _DASH:
        s = s.replace(a, "-")
    return re.sub(r"\s+", " ", s).strip()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


@dataclass
class QuoteResult:
    quote_id: str
    ok: bool
    pages: list = field(default_factory=list)
    reason: str = ""


def find_pages(text: str, quote: str) -> list:
    """1-based page numbers (form-feed separated) on which the normalized quote occurs. Page-spanning hits are found via
    the whole-text search and reported as page 0."""
    nq = normalize(quote)
    pages = [i for i, p in enumerate(text.split("\f"), 1) if nq in normalize(p)]
    if not pages and nq in normalize(text):
        return [0]
    return pages


def check_source(src, base: str) -> str:
    """'' if the stored text (and pdf, if listed) match their recorded sha256, else a reason."""
    tp = os.path.join(base, src.text_path)
    if not os.path.isfile(tp):
        return "text file missing: %s" % src.text_path
    if sha256_file(tp) != src.text_sha256:
        return "text sha256 mismatch for %s" % src.text_path
    if getattr(src, "timing_path", None):
        jp = os.path.join(base, src.timing_path)
        if not os.path.isfile(jp):
            return "timing file missing: %s" % src.timing_path
        if sha256_file(jp) != src.timing_sha256:
            return "timing sha256 mismatch for %s" % src.timing_path
    q = getattr(src, "quality", None)
    if q is not None and q.check_path:
        cp = os.path.join(base, q.check_path)
        if not os.path.isfile(cp):
            return "audio-check file missing: %s" % q.check_path
        if sha256_file(cp) != q.check_sha256:
            return "audio-check sha256 mismatch for %s" % q.check_path
    if src.pdf_path:
        pp = os.path.join(base, src.pdf_path)
        if not os.path.isfile(pp):
            return "pdf missing: %s" % src.pdf_path
        if sha256_file(pp) != src.pdf_sha256:
            return "pdf sha256 mismatch for %s" % src.pdf_path
    return ""


def fmt_ts(sec: float) -> str:
    s = int(sec)
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)


def caption_timestamp(lines: list, starts: list, quote: str):
    """Timestamp (m:ss) of the caption line in which the normalized quote begins, or None if not found.
    Caption lines are joined with one space (the same as normalize() does to line breaks)."""
    span = caption_span(lines, starts, [0] * len(starts), quote)
    return None if span is None else span[0]


def caption_span(lines: list, starts: list, durs: list, quote: str):
    """(start_ts, end_ts) of the quote in the captions: start of the first line that holds it, end of the last line
    (start + duration, formatted with fmt_ts). None if the quote is not found."""
    offs, parts, pos = [], [], 0
    for ln in lines:
        n = normalize(ln)
        if not n:
            offs.append(None); continue
        offs.append(pos); parts.append(n); pos += len(n) + 1
    full = " ".join(parts)
    nq = normalize(quote)
    k = full.find(nq)
    if k < 0:
        return None
    end_char = k + len(nq) - 1
    j0 = max(i for i, o in enumerate(offs) if o is not None and o <= k)
    j1 = max(i for i, o in enumerate(offs) if o is not None and o <= end_char)
    return fmt_ts(starts[j0]), fmt_ts(starts[j1] + durs[j1])


def verify_quotes(claim, base: str) -> list:
    out, texts, bad = [], {}, {}
    for s in claim.sources:
        bad[s.id] = check_source(s, base)
        if not bad[s.id]:
            with open(os.path.join(base, s.text_path), encoding="utf-8", newline="") as f:
                texts[s.id] = f.read()
    for q in claim.quotes:
        if bad[q.source_id]:
            out.append(QuoteResult(q.id, False, [], bad[q.source_id])); continue
        pages = find_pages(texts[q.source_id], q.text)
        if not pages:
            near = normalize(q.text).lower() in normalize(texts[q.source_id]).lower()
            out.append(QuoteResult(q.id, False, [], "differs only in letter case" if near else "not found verbatim"))
        elif q.pdf_page is not None and q.pdf_page not in pages:
            out.append(QuoteResult(q.id, False, pages, "found on page(s) %s, not on the stated page %s" % (pages, q.pdf_page)))
        elif q.timestamp is not None:
            src = next(s for s in claim.sources if s.id == q.source_id)
            if not getattr(src, "timing_path", None):
                out.append(QuoteResult(q.id, False, pages, "timestamp given but the source has no timing file")); continue
            with open(os.path.join(base, src.timing_path), encoding="utf-8") as f:
                snips = json.load(f)["snippets"]
            starts = [s[0] for s in snips]; durs = [s[1] for s in snips]
            lines = texts[q.source_id].split("\n")
            lines = lines[:-1] if lines and lines[-1] == "" else lines
            if len(lines) != len(starts):
                out.append(QuoteResult(q.id, False, pages, "caption text and timing file do not line up")); continue
            span = caption_span(lines, starts, durs, q.text)
            if span is None:
                out.append(QuoteResult(q.id, False, pages, "not found in captions")); continue
            ts, te = span
            if ts != q.timestamp:
                out.append(QuoteResult(q.id, False, pages, "starts at %s, not at the stated %s" % (ts, q.timestamp))); continue
            if q.timestamp_end is not None and te != q.timestamp_end:
                out.append(QuoteResult(q.id, False, pages, "ends at %s, not at the stated %s" % (te, q.timestamp_end))); continue
            shown = "%s-%s" % (ts, te) if q.timestamp_end is not None else ts
            out.append(QuoteResult(q.id, True, pages, "verbatim at %s" % shown))
        else:
            out.append(QuoteResult(q.id, True, pages, "verbatim"))
    return out


def verify_inherited(claim, base: str) -> str:
    """'' if the inherited result still matches its source file: sha256 equal, and every required token appears on the
    stated line (minus signs normalized). Reads one existing report; recomputes nothing."""
    ir = claim.inherited_result
    if ir is None:
        return ""
    p = os.path.join(base, ir.source_file)
    if not os.path.isfile(p):
        return "inherited source missing: %s" % ir.source_file
    if sha256_file(p) != ir.source_sha256:
        return "inherited source sha256 mismatch: %s" % ir.source_file
    with open(p, encoding="utf-8", newline="") as f:
        lines = f.read().splitlines()
    if ir.source_line > len(lines):
        return "line %d beyond end of file" % ir.source_line
    line = normalize(lines[ir.source_line - 1])
    miss = [t for t in ir.required_tokens if normalize(t) not in line]
    return "tokens not on line %d: %s" % (ir.source_line, miss) if miss else ""


def verify_provenance(claim, base: str) -> list:
    out = []
    for a in claim.provenance.artifacts:
        p = os.path.join(base, a.path)
        if not os.path.isfile(p):
            out.append("artifact missing: %s" % a.path)
        elif sha256_file(p) != a.sha256:
            out.append("artifact sha256 mismatch: %s" % a.path)
    return out