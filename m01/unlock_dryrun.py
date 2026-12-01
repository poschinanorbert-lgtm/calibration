"""t138u: DRY RUN of m01/unlock_verify.verify() for a proposed flag text, WITHOUT touching decisions/.
Clones the committed repo (git clone of HEAD) into a temp dir, writes the flag text to <clone>/dryrun/UNFREEZE_M1.flag,
commits it in the clone only (never pushed), and runs verify() there with the real spine.db opened read-only and a temp
run ledger. Also runs two negative checks (wrong spec sha, uncommitted flag) that must FAIL. Reads no market data.
Usage: python -m m01.unlock_dryrun FLAG_TEXT_FILE [PURPOSE]"""
import os, sys, json, shutil, tempfile, subprocess
from m01 import unlock_verify as U


def _rm(path):
    def h(f, p, _):                                              # git pack files are read-only on Windows
        os.chmod(p, 0o700); f(p)
    shutil.rmtree(path, onerror=h)


def _g(repo, *a):
    r = subprocess.run(["git", "-C", repo] + list(a), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()[:300]))
    return r.stdout.strip()


def dry_run(flag_text, purpose="slice", repo=U.BASE, spine_db=U.SPINE_DB):
    tmp = tempfile.mkdtemp(prefix="unlock_dryrun_")
    out = {}
    try:
        clone = os.path.join(tmp, "repo")
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", repo, clone], check=True, capture_output=True)
        for k, v in (("user.email", "norbert@loop.local"), ("user.name", "Norbert Stahl (dry run)")):
            _g(clone, "config", k, v)
        flag = os.path.join(clone, "dryrun", "UNFREEZE_M1.flag")
        os.makedirs(os.path.dirname(flag))
        with open(flag, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(flag_text)
        ledger = os.path.join(tmp, "ledger.jsonl")
        try:                                                     # negative 1: flag not committed yet
            U.verify(purpose, repo=clone, flag=flag, spine_db=spine_db, ledger=ledger)
            out["neg_uncommitted"] = "UNEXPECTED PASS"
        except U.UnlockError as e:
            out["neg_uncommitted"] = "fails as expected: %s" % e
        _g(clone, "add", "dryrun/UNFREEZE_M1.flag")
        _g(clone, "commit", "-q", "-m", "dry-run flag (temp clone, never pushed)")
        info = U.verify(purpose, repo=clone, flag=flag, spine_db=spine_db, ledger=ledger)
        out["verify"] = "PASS"
        out["info"] = info
        U.record_run(info, ledger)                               # one-run rule in the temp ledger
        try:
            U.verify(purpose, repo=clone, flag=flag, spine_db=spine_db, ledger=ledger)
            out["neg_second_run"] = "UNEXPECTED PASS"
        except U.UnlockError as e:
            out["neg_second_run"] = "fails as expected: %s" % e
        bad = flag_text.replace(info["spec_sha256"], "0" * 64)    # negative 3: wrong spec sha
        with open(flag, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(bad)
        _g(clone, "commit", "-q", "-am", "dry-run bad flag")
        try:
            U.verify(purpose, repo=clone, flag=flag, spine_db=spine_db, ledger=os.path.join(tmp, "l2.jsonl"))
            out["neg_wrong_sha"] = "UNEXPECTED PASS"
        except U.UnlockError as e:
            out["neg_wrong_sha"] = "fails as expected: %s" % e
    except U.UnlockError as e:
        out["verify"] = "FAIL: %s" % e
    finally:
        _rm(tmp)
    out["temp_removed"] = not os.path.exists(tmp)
    out["decisions_flag_exists"] = os.path.exists(U.FLAG)
    return out


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig") as fh:
        txt = fh.read()
    r = dry_run(txt, sys.argv[2] if len(sys.argv) > 2 else "slice")
    print(json.dumps(r, indent=1, default=str))
    sys.exit(0 if r.get("verify") == "PASS" and all(str(r.get(k, "")).startswith("fails") for k in ("neg_uncommitted", "neg_second_run", "neg_wrong_sha")) else 1)
