"""DEEP_THOUGHT_V22: DEEP_THOUGHT_V21 with profiles refreshed through Nov 29.

    from deep_thought_v22 import DeepThoughtV22Bot
    ("DEEP22", DeepThoughtV22Bot(seed=seed))

v22 plays exactly like v21. chipzen_profiles.json is refreshed from every season through
Nov 29 (1,546 matches, 133,880 heads-up hands, 204 bots); our own 90 new matches (Nov 17-29)
come from the signed-in replays, so every hole card in them is counted. New profiles cover
bots that beat v21 with no profile: glambot, Thorp-v5, lil-b5d, lil-b5b, IRON_FANG_V26,
RangeRiderV2, lil-b4b, K3PO, Ashwing_V4.

What those matches showed (heads-up, every hole card):
  * v21: 14 of 31 won, +1.4 bb/100, +4.0 with all-in luck removed (its all-ins were good:
    +206 BB expected over 41, it ran 42 BB below that).
  * Its main leak: calling a flop bet or raise, then folding the turn. Turn folds were 5% of
    hands at 20 BB or deeper, -8.1 BB each (-542 BB); the v12 slot 3% (-240 BB). The turn
    folds themselves were right (our equity 21% against their actual hand).
  * Postflop folds were right overall (-2.3, -2.3, -7.4 BB per fold if we had called on the
    flop, turn, river), except against glambot (+154 BB over 41 folds), Player (82d20da1)
    and PoetAndCoder, which bluff more than we read.
  * Weak-hand bets of a third pot or less still get too few folds (flop 17% where 25% is
    needed, turn 19%); half-pot turn bets got 50% where 33% is needed.
"""
import config as default_config
from deep_thought_v21 import DeepThoughtV21Bot

DEEP22_CONFIG = {}


class DeepThoughtV22Bot(DeepThoughtV21Bot):
    def __init__(self, cfg=default_config, overrides=None, seed=None):
        super().__init__(cfg, {**DEEP22_CONFIG, **(overrides or {})}, seed)
