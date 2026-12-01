"""asof(t) data layer (t113u). Rule code receives ONLY an AsOfView; a view built at t exposes records with known_ts <= t
and nothing else (records with known_ts > t are excluded). Timestamps are ISO strings or comparable values."""
from collections import namedtuple

Record = namedtuple("Record", "key known_ts value")


class LookaheadError(RuntimeError):
    pass


class AsOfStore:
    def __init__(self, records=()):
        self._r = []
        for r in records:
            self.add(*r)

    def add(self, key, known_ts, value):
        self._r.append(Record(key, known_ts, value))

    def asof(self, t):
        return AsOfView(tuple(r for r in self._r if r.known_ts <= t), t)


class AsOfView:
    """Immutable snapshot. history(key) -> [(known_ts, value)] sorted by known_ts (stable), latest(key) -> value or None."""
    __slots__ = ("_recs", "t")

    def __init__(self, recs, t):
        object.__setattr__(self, "_recs", recs)
        object.__setattr__(self, "t", t)

    def __setattr__(self, *a):
        raise AttributeError("AsOfView is read-only")

    def history(self, key):
        return [(r.known_ts, r.value) for r in sorted((r for r in self._recs if r.key == key), key=lambda r: r.known_ts)]

    def latest(self, key):
        h = self.history(key)
        return h[-1][1] if h else None

    def max_known_ts(self):
        return max((r.known_ts for r in self._recs), default=None)


def signals_asof(rule, store, decision_times):
    """signal[i] = rule(view at decision_times[i]). Guard: the view never contains known_ts > t."""
    out = []
    for t in decision_times:
        v = store.asof(t)
        mk = v.max_known_ts()
        if mk is not None and mk > t:
            raise LookaheadError("view at %s contains known_ts %s" % (t, mk))
        out.append(rule(v))
    return out
