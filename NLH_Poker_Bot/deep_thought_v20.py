"""DEEP_THOUGHT_V20: DEEP_THOUGHT_V19 with profiles refreshed through Nov 21 (and a Chipzen fold table, off).

    from deep_thought_v20 import DeepThoughtV20Bot
    ("DEEP20", DeepThoughtV20Bot(seed=seed))

v2's bet sizing picks the size with the best EV from a table of how often each kind of hand
folds, calls or raises to each bet size, by street. That table was measured on Slumbot,
which folds far more than Chipzen bots: on the turn at 2/3 pot Slumbot folds medium hands
32% and air 75%, the Chipzen field 17% and 60%. So v17 made half-pot turn bets with weak
hands that the table said would take the pot and the field called: after a called flop
bet, 428 small turn bets since v7 got 25% folds and lost 1.4 BB each (big ones: 59%,
+5.9 BB).

v20 can read the same table measured on the Chipzen field (fit_chipzen.py: 37,171 heads-up
hands with both hands shown, opponents' responses only); RESPONSE_BLEND mixes the two
(1 = Chipzen only). It is OFF: against v19 (paired, bb/100) the Chipzen table won against the
heads-up field at 100 BB (+2.5 +- 2.2) but lost to a calling station (-41 +- 4), the Choas
mimic (-25 +- 10), the Chaos mimic (-15 +- 7), at 40 BB (-2.7 +- 1.6) and 6-max (-3.4 +- 1.5).
Half and half: station -21, 6-max strong -4.6. The table also moves value-bet sizing,
which v1's EV engine was tuned around, so the gain on bluffs is lost on value bets.

Also tried on v19, no change kept: barrels judged against a 25% field fold rate (+0.4 to
+0.9 heads-up, -4 against both Chaos mimics), barrel size 1.0 or 1.5 pot (within +-0.3),
no barrel reads (+8.8 against a station, -2.5 against the Chaos mimic).

So v20 plays exactly like v19, with chipzen_profiles.json refreshed from every season
through Nov 21 (1,269 matches, 108,790 heads-up hands, 166 bots).
"""
from bisect import bisect_right

import config as default_config
from deep_thought_v19 import DeepThoughtV19Bot
from fitted_tables_chipzen import FIT_RESPONSE_CZ, CZ_SIZE_POINTS
from fitted_tables_v2 import FIT_RESPONSE_V2, SIZE_POINTS

DEEP20_CONFIG = {
    "RESPONSE_BLEND": 0.0,      # share of the Chipzen-fitted responses; the rest is Slumbot's (tested 1, 0.5)
}


def _mix(row, points, frac):
    i = bisect_right(points, frac)
    if i == 0:
        return row[0]
    if i == len(points):
        return row[-1]
    t = (frac - points[i - 1]) / (points[i] - points[i - 1])
    return [a + t * (b - a) for a, b in zip(row[i - 1], row[i])]


class DeepThoughtV20Bot(DeepThoughtV19Bot):
    def __init__(self, cfg=default_config, overrides=None, seed=None):
        super().__init__(cfg, {**DEEP20_CONFIG, **(overrides or {})}, seed)

    def _response(self, seat, bucket, frac):
        """(fold, call, raise) for this street: Chipzen's field, read between the fitted sizes."""
        c = self.cfg
        w = c.RESPONSE_BLEND
        if not w:
            return super()._response(seat, bucket, frac)
        cz = _mix(FIT_RESPONSE_CZ[self.street][bucket], CZ_SIZE_POINTS, frac)
        sl = _mix(FIT_RESPONSE_V2[self.street][bucket], SIZE_POINTS, frac)
        mix = [w * a + (1 - w) * b for a, b in zip(cz, sl)]
        read = self.sd.fold_rate(seat, c) / c.FOLD_PRIOR
        fold = min(0.95, mix[0] * min(1.5, max(0.5, read)))
        rest = (1 - fold) / max(1e-9, mix[1] + mix[2])
        return fold, mix[1] * rest, mix[2] * rest
