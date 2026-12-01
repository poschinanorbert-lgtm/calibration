"""FRED / ALFRED loader via the official FRED API using fredapi (Apache-2.0, https://github.com/mortada/fredapi).
Thin glue only (AGENT_RULES.md FIND/PORT). The API key is read from the Windows USER environment variable FRED_API_KEY
(process environment first, then HKCU\\Environment). The key is never printed, logged or written; every exception
message is redacted before it is re-raised.
Pre-freeze rule (same as m01/kf_loader.py): metadata and date stamps are free; VALUES require the unfreeze flag
decisions/UNFREEZE_M1.flag AND unfreeze=True.
CLI check: python -m m01.fred_api check UNRATE   (prints status, series id, first/last observation dates, vintage dates)"""
import os, sys
from m01.kf_loader import PreFreezeAccessError, unfrozen, FLAG

KEY_VAR = "FRED_API_KEY"


def _key():
    k = os.environ.get(KEY_VAR)
    if not k and sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k = winreg.QueryValueEx(h, KEY_VAR)[0]
        except OSError:
            k = None
    if not k:
        raise RuntimeError("%s not found in process or user environment" % KEY_VAR)
    return k


class _Redacted(RuntimeError):
    pass


def _call(fn, *a, **kw):
    k = _key()
    try:
        return fn(*a, **kw)
    except Exception as e:                       # never leak the key through an error message
        raise _Redacted(type(e).__name__ + ": " + str(e).replace(k, "***REDACTED***")) from None


def client():
    from fredapi import Fred
    return Fred(api_key=_key())


def info(series_id):
    """FRED series metadata (no values): observation_start/end, frequency, units, last_updated."""
    s = _call(client().get_series_info, series_id)
    return {k: str(s.get(k)) for k in ("id", "title", "observation_start", "observation_end", "frequency", "units",
                                         "last_updated", "realtime_start", "realtime_end")}


def vintage_dates(series_id):
    """ALFRED vintage (real-time) dates - dates only."""
    return [str(d.date()) for d in _call(client().get_series_vintage_dates, series_id)]


def series(series_id, unfreeze=False, flag=FLAG, **kw):
    """Latest-vintage values. Refuses before the explicit unfreeze."""
    if not (unfreeze and unfrozen(flag)):
        raise PreFreezeAccessError("FRED values locked before unfreeze (flag %s + unfreeze=True required)" % flag)
    return _call(client().get_series, series_id, **kw)


def series_as_of(series_id, as_of_date, unfreeze=False, flag=FLAG):
    """ALFRED point-in-time values as known on as_of_date (look-ahead safe). Refuses before the explicit unfreeze."""
    if not (unfreeze and unfrozen(flag)):
        raise PreFreezeAccessError("ALFRED values locked before unfreeze")
    return _call(client().get_series_as_of_date, series_id, as_of_date)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "check":
        sid = sys.argv[2]
        try:
            i = info(sid); v = vintage_dates(sid)
            print("status OK | key var %s present | series %s | observation_start %s | observation_end %s | "
                  "ALFRED vintages %d (%s .. %s)" % (KEY_VAR, i["id"], i["observation_start"], i["observation_end"],
                                                     len(v), v[0], v[-1]))
        except Exception as e:
            print("status FAIL |", str(e)[:300]); sys.exit(1)
