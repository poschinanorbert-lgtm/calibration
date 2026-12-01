"""v2.3 DRAFT (t136u, protocol pt132u): verifies the owner's unlock flag before ANY Ken French value is read.
The flag decisions/UNFREEZE_M1.flag is created and committed BY THE OWNER ONLY (never by the agent). It must contain
these 'key: value' lines (order free):
  unfreeze_approved_by, date, spec_file, spec_sha256, analysis_commit, scope, reason
verify() raises UnlockError unless ALL hold:
 1. flag parses; scope names the train cut ('<= 2020-12'); spec_sha256 = sha256(spec_file) = first token of <spec stem>.sha256;
 2. spine.db trial_log has a row id 'spec_v2.3' whose source starts with 'sha256:<spec_sha256>' (freeze recorded);
 3. spec_file, its .sha256 and the flag are tracked by git and identical to HEAD (no uncommitted edits);
 4. analysis_commit is an ancestor of the flag's commit, the commit that last changed spec_file is an ancestor of the
    flag's commit (spec frozen and pushed first), and the flag's commit is an ancestor of HEAD;
 5. every file in ANALYSIS_FILES is identical between analysis_commit and HEAD and has no uncommitted change;
 6. the flag's commit time is earlier than the run start (flag predates the run);
 7. one run: (flag sha256, purpose) does not yet appear in the run ledger m01/unlock_runs.jsonl; purposes are 'slice',
    'longonly', 'tier1' (a rerun needs a new flag, i.e. a new analysis commit and a new trial_log entry).
record_run() appends the ledger line (flag sha, analysis commit, HEAD, UTC time) at run start."""
import os, re, json, sqlite3, subprocess, hashlib, pathlib, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
FLAG = os.path.join(BASE, "decisions", "UNFREEZE_M1.flag")
SPINE_DB = os.path.join(BASE, "spine.db")
LEDGER = os.path.join(HERE, "unlock_runs.jsonl")
REQUIRED = ("unfreeze_approved_by", "date", "spec_file", "spec_sha256", "analysis_commit", "scope", "reason")
TRIAL_ID = "spec_v2.3"
SCOPE_TOKEN = "<= 2020-12"
ANALYSIS_FILES = ["m01/unlock_verify.py", "m01/kf_loader.py", "m01/kf_slice.py", "m01/partition_guard.py",
                  "m01/k1_cost.py", "m01/longonly_v23.py", "m01/tier1.py", "m01/ls_v23.py", "m01/step4.py",
                  "m01/placebo_v22.py", "m01/placebo_v2.py", "m01/lw_sharpe.py", "m01/sr_boot.py", "m01/config.py"]


class UnlockError(PermissionError):
    pass


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def sha_file(spec):
    """t138u repair: the hash file follows the repo convention FROZEN_SPEC_v2.2.md -> FROZEN_SPEC_v2.2.sha256,
    i.e. SPEC_v2.3.md -> SPEC_v2.3.sha256 (extension replaced, not appended)."""
    return os.path.splitext(spec)[0] + ".sha256"


def _git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise UnlockError("git %s failed: %s" % (" ".join(args), r.stderr.strip()[:200]))
    return r


def parse_flag(path):
    if not os.path.exists(path):
        raise UnlockError("no flag: %s (only the owner creates it)" % path)
    out = {}
    with open(path, encoding="utf-8-sig") as fh:   # t138u: tolerate a UTF-8 BOM (PowerShell 5)
        for line in fh:
            m = re.match(r"^\s*([a-z_0-9]+)\s*:\s*(.+?)\s*$", line)
            if m:
                out[m.group(1)] = m.group(2)
    miss = [k for k in REQUIRED if k not in out]
    if miss:
        raise UnlockError("flag misses keys: %s" % ", ".join(miss))
    return out


def _is_ancestor(repo, a, b):
    return _git(repo, "merge-base", "--is-ancestor", a, b, check=False).returncode == 0


def verify(purpose, repo=BASE, flag=FLAG, spine_db=SPINE_DB, ledger=LEDGER, analysis_files=None, now=None):
    f = parse_flag(flag)
    rel_flag = os.path.relpath(flag, repo).replace("\\", "/")
    if SCOPE_TOKEN not in f["scope"]:
        raise UnlockError("scope must contain '%s'" % SCOPE_TOKEN)
    spec = os.path.join(repo, f["spec_file"])
    if not os.path.exists(spec) or _sha(spec) != f["spec_sha256"].lower():
        raise UnlockError("spec_sha256 does not match %s" % f["spec_file"])
    with open(sha_file(spec), encoding="utf-8") as fh:
        if fh.read().split()[0].lower() != f["spec_sha256"].lower():
            raise UnlockError("spec .sha256 file disagrees with the flag")
    con = sqlite3.connect(pathlib.Path(spine_db).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        row = con.execute("SELECT source FROM trial_log WHERE id = ?", (TRIAL_ID,)).fetchone()
    finally:
        con.close()
    if row is None or not row[0].lower().startswith("sha256:" + f["spec_sha256"].lower()):
        raise UnlockError("trial_log has no '%s' entry with this spec hash" % TRIAL_ID)
    for p in (f["spec_file"], sha_file(f["spec_file"]), rel_flag):
        if _git(repo, "ls-files", "--error-unmatch", p, check=False).returncode != 0:
            raise UnlockError("not tracked by git: %s" % p)
        if _git(repo, "diff", "--quiet", "HEAD", "--", p, check=False).returncode != 0:
            raise UnlockError("uncommitted change: %s" % p)
    fc = _git(repo, "log", "-1", "--format=%H %ct", "--", rel_flag).stdout.split()
    spc = _git(repo, "log", "-1", "--format=%H", "--", f["spec_file"]).stdout.strip()
    if not fc or not spc:
        raise UnlockError("flag or spec has no commit")
    flag_commit, flag_time = fc[0], int(fc[1])
    ac = f["analysis_commit"]
    if _git(repo, "cat-file", "-e", ac + "^{commit}", check=False).returncode != 0:
        raise UnlockError("analysis_commit not in git history")
    if not _is_ancestor(repo, ac, flag_commit):
        raise UnlockError("analysis_commit is not an ancestor of the flag commit")
    if not _is_ancestor(repo, spc, flag_commit):
        raise UnlockError("spec commit is not an ancestor of the flag commit")
    if not _is_ancestor(repo, flag_commit, "HEAD"):
        raise UnlockError("flag commit is not an ancestor of HEAD")
    for p in (analysis_files if analysis_files is not None else ANALYSIS_FILES):
        if _git(repo, "diff", "--quiet", ac, "HEAD", "--", p, check=False).returncode != 0:
            raise UnlockError("analysis file changed since analysis_commit: %s" % p)
        if _git(repo, "diff", "--quiet", "HEAD", "--", p, check=False).returncode != 0:
            raise UnlockError("uncommitted change in analysis file: %s" % p)
    now = now or dt.datetime.now(dt.timezone.utc)
    if not flag_time < now.timestamp():
        raise UnlockError("flag commit does not predate the run")
    fsha = _sha(flag)
    if os.path.exists(ledger):
        with open(ledger, encoding="utf-8") as fh:
            if any(json.loads(l).get("flag_sha256") == fsha and json.loads(l).get("purpose") == purpose for l in fh if l.strip()):
                raise UnlockError("flag already used for %r (one run per flag and purpose; rerun = new flag + trial_log entry)" % purpose)
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return dict(flag_sha256=fsha, flag_commit=flag_commit, flag_commit_utc=dt.datetime.fromtimestamp(flag_time, dt.timezone.utc).isoformat(),
                analysis_commit=ac, spec_sha256=f["spec_sha256"].lower(), head=head, scope=f["scope"],
                approved_by=f["unfreeze_approved_by"], purpose=purpose)


def record_run(info, ledger=LEDGER):
    rec = dict(info, run_start_utc=dt.datetime.now(dt.timezone.utc).isoformat())
    with open(ledger, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def require_frozen_spec(spec_file="SPEC_v2.3.md", repo=BASE, spine_db=SPINE_DB):
    """Analysis entry points refuse to run on real data until the spec is frozen: SPEC file + .sha256 exist, hashes agree,
    and trial_log carries the 'spec_v2.3' freeze row with that hash. Returns the spec sha256."""
    spec = os.path.join(repo, spec_file)
    if not (os.path.exists(spec) and os.path.exists(sha_file(spec))):
        raise UnlockError("spec not frozen: %s(.sha256) missing (the DRAFT is not runnable)" % spec_file)
    sha = _sha(spec)
    with open(sha_file(spec), encoding="utf-8") as fh:
        if fh.read().split()[0].lower() != sha:
            raise UnlockError("spec sha256 mismatch")
    con = sqlite3.connect(pathlib.Path(spine_db).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        row = con.execute("SELECT source FROM trial_log WHERE id = ?", (TRIAL_ID,)).fetchone()
    finally:
        con.close()
    if row is None or not row[0].lower().startswith("sha256:" + sha):
        raise UnlockError("trial_log has no freeze row for this spec hash")
    return sha
