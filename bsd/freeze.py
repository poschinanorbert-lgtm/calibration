"""Verify a frozen claim's file hashes against its governance record. Stdlib only. Reads files; writes nothing."""
import hashlib, json, os


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify_claim_freeze(claim, yaml_path: str, base: str) -> list:
    """Return problem strings if a frozen claim's YAML or card does not match the governance record. Empty if ok or not frozen."""
    if claim.status != "frozen":
        return []
    fr = claim.freeze
    if fr is None:
        return ["status frozen but no freeze record"]
    problems = []
    rec_path = os.path.join(base, fr.record_path)
    if not os.path.isfile(rec_path):
        return ["freeze record file missing: %s" % fr.record_path]
    with open(rec_path, encoding="utf-8") as f:
        rec = json.load(f)
    if not rec.get("owner_approved") or rec.get("approved_by") != fr.approved_by:
        problems.append("governance record approved_by/owner_approved does not match the claim")
    yp = os.path.join(base, fr.yaml_path)
    cp = os.path.join(base, fr.card_path)
    if os.path.normpath(os.path.abspath(yaml_path)) != os.path.normpath(os.path.abspath(yp)):
        problems.append("freeze yaml_path %s does not match the file being checked" % fr.yaml_path)
    for label, path, key in (("YAML", yp, "yaml_sha256"), ("card", cp, "card_sha256")):
        if not os.path.isfile(path):
            problems.append("%s missing: %s" % (label, path)); continue
        got = sha256_file(path)
        want = rec.get(key)
        if got != want:
            problems.append("%s sha256 mismatch for %s: got %s, recorded %s" % (label, os.path.basename(path), got, want))
    return problems
