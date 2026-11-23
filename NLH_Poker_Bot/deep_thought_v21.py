"""DEEP_THOUGHT_V21: DEEP_THOUGHT_V20 with profiles refreshed through Nov 22 (per-street fold reads, off).

    from deep_thought_v21 import DeepThoughtV21Bot
    ("DEEP21", DeepThoughtV21Bot(seed=seed))

Signed in, Chipzen's replays of our own matches show every hole card, including hands
that never reached showdown. Over 326 of our matches (5,349 heads-up hands since v7,
effective stack 20 BB or more), with the opponent's actual cards:

  * Our postflop folds were right: calling would have lost 2.4 BB a fold on the flop,
    4.9 on the turn and 13.5 on the river against what they held.
  * Our preflop folds were about break even (-0.04 BB a fold against 2-2.5x opens, once
    equity is discounted for playing out of position); folds to 3-bets saved 1.4 to 19 BB.
  * The leak: weak-hand turn bets of up to 85% pot. Since v17 they got 8-23% folds where
    they needed 25-43%, and did 0.8-2.7 BB worse than checking. 65 of those 103 bets, and
    -142 of the -173 BB, were against InfernalMonarch, which folds 41% to our flop bets but
    28% to our turn bets. The bot read one fold rate for every street (about 39% for
    InfernalMonarch, near the 40% prior), so it expected turn folds that never came.

v21 can read fold rates per street (STREET_FOLD_READ): each street's rate starts from the
all-street read scaled to that street's field average (STREET_FOLD_FIELD, from the profiles:
flop 0.965, turn 0.96, river 1.17) and moves to the opponent's own counts on that street.
Replayed through the real weak-hand turn bets since v17 (116 spots), the bets it still makes
come to -39 BB against checking (v20: -56). Against v20 (paired, bb/100) it was neutral
except the Chaos mimic (-8.6 +- 6.3).

It can also scale down the folds the EV engine expects when our own hand is weak
(BLUFF_FOLD_SCALE, turn only), which leaves value-bet sizing alone. The field's weak hands
fold 25% to a third-pot turn bet and 41% to half pot; Slumbot's table says 55% and 65-75%.
At 0.65 the real spots' kept bets come to -10 BB against checking (InfernalMonarch -44 -> -6),
and it won against the heads-up field (+0.9 +- 1.4 at 100 BB, +3.6 +- 2.6 at 250 BB), but it
lost to a calling station (-3.0 +- 1.4) and leaned negative against the Chaos mimics (-2.9,
-3.1) and 6-max strong (-1.6). Only with no pair (BLUFF_AIR_ONLY): station -2.3 +- 1.1,
Choas -6.4 +- 7.4, heads-up field +1.2 / +3.1. 0.5 was worse. Both are OFF.

So v21 plays exactly like v20, with chipzen_profiles.json refreshed through Nov 22 (1,283
matches, 109,792 heads-up hands, 169 bots). Our own 326 matches now come from the signed-in
replays, so the profiles count every shown hand in them, and they carry the per-street fold
counts for later use.
"""
import config as default_config
from poker_core import classify_hand, hand_rank
from deep_thought_v20 import DeepThoughtV20Bot

DEEP21_CONFIG = {
    "STREET_FOLD_READ": False,     # tested on: Chaos mimic -12 bb/100
    "STREET_FOLD_WEIGHT": 15,
    # the field's fold rate to a bet on each street, relative to the all-street rate
    "STREET_FOLD_FIELD": {"flop": 0.965, "turn": 0.96, "river": 1.17},
    # scale the fold chances the EV engine expects on these streets when our own hand is weak
    # (a bluff), leaving value-bet sizing alone. None = off
    "BLUFF_FOLD_SCALE": None,          # e.g. {"turn": 0.65}; tested, lost to the Chaos mimic
    "BLUFF_FOLD_BUCKETS": ("WEAK", "DRAW"),
    "BLUFF_AIR_ONLY": False,           # only when no hole card pairs the board (not weak pairs)
}


class StreetFoldMixin:
    """Mixed into the bot's own ShowdownStats class (v14's adds sized and line bluff reads):
    also counts folds to a bet on each street."""

    def start_street_counts(self):
        self.street_fold_chances = {}   # (seat, street) -> times facing a bet on that street
        self.street_folds = {}
        self.street = None              # set by the bot before each decision

    def observe(self, history, showdown, board, good_kicker, me, semi_bluff_weight):
        super().observe(history, showdown, board, good_kicker, me, semi_bluff_weight)
        for street in ("flop", "turn", "river"):
            bet_seen, responded = False, set()
            for st, seat, kind, _ in history:
                if st != street:
                    continue
                if bet_seen and seat != me and seat not in responded and kind != "check":
                    key = (seat, street)
                    self.street_fold_chances[key] = self.street_fold_chances.get(key, 0) + 1
                    if kind == "fold":
                        self.street_folds[key] = self.street_folds.get(key, 0) + 1
                    responded.add(seat)
                if kind in ("bet", "raise") or (kind == "allin" and not bet_seen):
                    bet_seen = True
                    responded.add(seat)

    def fold_rate(self, seat, cfg):
        overall = super().fold_rate(seat, cfg)
        street = self.street
        if not getattr(cfg, "STREET_FOLD_READ", False) or street not in ("flop", "turn", "river"):
            return overall
        w = cfg.STREET_FOLD_WEIGHT
        prior = min(0.95, overall * cfg.STREET_FOLD_FIELD[street])
        key = (seat, street)
        rate = (self.street_folds.get(key, 0) + prior * w) / (self.street_fold_chances.get(key, 0) + w)
        # back on the all-street scale, so reads divided by FOLD_PRIOR mean what they did
        return rate / cfg.STREET_FOLD_FIELD[street]


class DeepThoughtV21Bot(DeepThoughtV20Bot):
    def __init__(self, cfg=default_config, overrides=None, seed=None):
        super().__init__(cfg, {**DEEP21_CONFIG, **(overrides or {})}, seed)
        old = self.sd
        cls = type("Street" + type(old).__name__, (StreetFoldMixin, type(old)), {})
        new = object.__new__(cls)
        new.__dict__.update(vars(old))
        new.start_street_counts()
        self.sd = new

    def act(self, s):
        self.sd.street = s.street
        self._my_bucket = classify_hand(s.hole_cards, s.board, self.good_kicker) if s.board else None
        if self._my_bucket and self.cfg.BLUFF_AIR_ONLY and \
                hand_rank(list(s.hole_cards) + list(s.board))[0] > hand_rank(list(s.board))[0]:
            self._my_bucket = "PAIRED"      # a made pair: not a bluff
        return super().act(s)

    def _response(self, seat, bucket, frac):
        fold, call, rais = super()._response(seat, bucket, frac)
        scale = (self.cfg.BLUFF_FOLD_SCALE or {}).get(self.sd.street)
        if scale is None or getattr(self, "_my_bucket", None) not in self.cfg.BLUFF_FOLD_BUCKETS:
            return fold, call, rais
        new = fold * scale
        rest = (1 - new) / max(1e-9, call + rais)
        return new, call * rest, rais * rest
