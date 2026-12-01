"""Pre-freeze data access guard (MANDATORY item). Before an explicit unfreeze, loaders may return ONLY header text and
date stamps; any request for return values raises PreFreezeAccessError.
Unfreeze requires BOTH: (1) the file decisions/UNFREEZE_M1.flag exists and contains the line 'unfreeze_approved_by: <id>'
and (2) the caller passes unfreeze=True. Neither exists / is done in M0.1."""
import os, io, re, zipfile
from m01.kf_pin import header_scan, DATE_RE

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
FLAG = os.path.join(BASE, "decisions", "UNFREEZE_M1.flag")


class PreFreezeAccessError(PermissionError):
    pass


def unfrozen(flag=FLAG):
    if not os.path.exists(flag):
        return False
    with open(flag, encoding="utf-8-sig") as fh:   # t138u: tolerate a UTF-8 BOM (PowerShell 5)
        return any(re.match(r"^unfreeze_approved_by:\s*\S+", l) for l in fh)


def _text(zip_path):
    with zipfile.ZipFile(zip_path) as z:
        n = z.namelist()
        if len(n) != 1:
            raise ValueError("expected one CSV in %s" % zip_path)
        return z.read(n[0]).decode("latin-1")


def header(zip_path):
    """Allowed pre-freeze: header lines + per-section first/last date stamps (no values)."""
    hl, secs = header_scan(_text(zip_path))
    return dict(header_lines=hl, sections=secs)


def load_values(zip_path, section_index, unfreeze=False, flag=FLAG):
    """Returns the data rows of one section. Refuses before unfreeze."""
    if not (unfreeze and unfrozen(flag)):
        raise PreFreezeAccessError("pre-freeze data access rule: return values are locked until decisions/UNFREEZE_M1.flag "
                                   "is approved AND unfreeze=True is passed")
    text = _text(zip_path).splitlines()
    s = header_scan("\n".join(text))[1][section_index]
    return [l for l in text[s["first_line"] - 1:s["last_line"]]]


def stream_first_section(zip_path, max_date, unfreeze=False, flag=FLAG):
    """v2.3 DRAFT (t136u): yields the data rows (list of str fields) of the FIRST section of a Ken French CSV, in file
    order, and STOPS at the first data row whose date token is > max_date (int, YYYYMM or YYYYMMDD) or at the end of the
    section. Lines after that row are never read, so no later row is held in memory. Same two-key refusal as load_values."""
    if not (unfreeze and unfrozen(flag)):
        raise PreFreezeAccessError("pre-freeze data access rule: return values are locked until decisions/UNFREEZE_M1.flag "
                                   "is approved AND unfreeze=True is passed")
    with zipfile.ZipFile(zip_path) as z:
        n = z.namelist()
        if len(n) != 1:
            raise ValueError("expected one CSV in %s" % zip_path)
        with z.open(n[0]) as raw:
            started = False
            for line in io.TextIOWrapper(raw, encoding="latin-1"):
                m = DATE_RE.match(line)
                if not m:
                    if started:
                        return
                    continue
                started = True
                if int(m.group(1)) > int(max_date):
                    return
                yield [x.strip() for x in line.strip().split(",")]
