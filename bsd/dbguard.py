"""Test-isolation guard (owner-side recommendation by Claude, relayed t167u; not a one-way step).
install() replaces sqlite3.connect so that opening spine.db, calib.db or predictions.db FAILS LOUDLY unless the open is
explicitly read-only (URI with mode=ro or immutable=1). A plain sqlite3.connect('spine.db') may write, so it is refused.
Only the repo's real DB files (by absolute path) are protected: a temp copy named spine.db elsewhere is not. Other files and ':memory:' are untouched. Limit: a module that did `from sqlite3 import connect` BEFORE install() keeps the unguarded function. Used by bsd/test_bsd.py (setUpModule) and bsd/guarded_run.py."""
import os, re, sqlite3, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTECTED = {"spine.db", "calib.db", "predictions.db"}      # the repo's real databases, at the repo root
_extra = set()                                              # extra protected paths (used by the guard's own tests)


def _key(path):
    return os.path.normcase(os.path.abspath(path))


def protected_paths():
    return {_key(os.path.join(ROOT, n)) for n in PROTECTED} | _extra


def protect(path):
    _extra.add(_key(path))


def unprotect(path):
    _extra.discard(_key(path))


class DBWriteAttempt(AssertionError):
    """Raised when code tries to open a protected database for (possible) writing."""


_orig = sqlite3.connect
_installed = False


def _check(database, uri):
    try:
        target = os.fspath(database)
    except TypeError:
        return
    if isinstance(target, bytes):
        target = target.decode("utf-8", "replace")
    query = ""
    if uri or target.startswith("file:"):
        u = urllib.parse.urlparse(target)
        path, query = urllib.parse.unquote(u.path), u.query
    else:
        path = target
    if re.match(r"^/[A-Za-z]:", path):                  # file:///D:/x/spine.db -> D:/x/spine.db
        path = path[1:]
    if _key(path) in protected_paths():
        q = urllib.parse.parse_qs(query)
        if "ro" not in q.get("mode", []) and "1" not in q.get("immutable", []):
            raise DBWriteAttempt("refused: %r opened without mode=ro (protected database; tests must not write it)" % target)


def _guarded(database, *args, **kwargs):
    uri = kwargs.get("uri", args[6] if len(args) > 6 else False)
    _check(database, uri)
    return _orig(database, *args, **kwargs)


def install():
    global _installed
    if not _installed:
        sqlite3.connect = _guarded
        sqlite3.dbapi2.connect = _guarded
        _installed = True


def uninstall():
    global _installed
    sqlite3.connect = _orig
    sqlite3.dbapi2.connect = _orig
    _installed = False