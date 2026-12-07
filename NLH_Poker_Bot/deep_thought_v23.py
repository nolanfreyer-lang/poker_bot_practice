"""DEEP_THOUGHT_V23: DEEP_THOUGHT_V22 that bets half pot, not small, on the turn with weak hands
against opponents who fold to turn bets; profiles refreshed through Dec 6.

    from deep_thought_v23 import DeepThoughtV23Bot
    ("DEEP23", DeepThoughtV23Bot(seed=seed))

Three weeks of signed-in replays (every hole card) showed the same leak: when we lead the
turn for a third of the pot or less with a weak hand, Chipzen bots almost never fold.
Nov 29 - Dec 6, heads-up: 178 such bets got 10% folds where 25% was needed and did 192 BB
worse than checking down (v22 alone: 46 bets, 17% folds, -60 BB; NashForge folded to 3%).
Half-pot turn bets with weak hands worked (v22: 56% folds where 33% was needed).

What was tried against v22 (paired sims, bb/100):
  * Check instead (SMALL_TURN_RESIZE None): strong2 -8.6 +- 3.3, Chaos mimic -11 +- 6,
    station -1.5 +- 0.8. Pure air only: strong2 -4.8, Chaos -7.8, station -1.4. Checking gives
    up thin value with weak pairs and the initiative, though the sim bots fold only 12-17% to
    these bets (Chipzen 10%), so the sims test this spot fairly.
  * Bet more instead: 2/3 pot strong2 +3.4 +- 2.6, heads-up field +0.6, station +0.3, but
    Chaos mimic -4.2 +- 1.1; full pot Chaos -8.9. Half pot: strong2 +3.5 +- 2.1, station
    +0.8, Choas +0.4, 6-max +0.1, heads-up field -0.4, Chaos mimic -1.9 +- 0.5.
  * The Chaos mimic folds to turn bets 41% (Deep_Thought-style bots 61-77%), and neither its
    overall fold read nor its raise rate sets it apart. So v23 resizes only when the opponent's
    turn fold read (v21's per-street counts, which the profiles carry) is at least
    SMALL_TURN_MIN_TURN_FOLD. With that gate every sim lineup was neutral (all within +-0.25)
    because sims start without profiles. On Chipzen the read (profile counts blended with the
    0.35 prior) opens it for only 11 of 241 profiled bots (mellyy, wsp, lil-b2c, melly, v3_sam,
    ...); Chaos_Incarnate (0.40), NashForge (0.36), AutodidactInnovations (0.44) and glambot
    keep v22's small bet. The gate is conservative on purpose: untested below 0.50.

v23 ships with the half-pot resize gated at 0.50. Everything else plays like v22.
"""
import config as default_config
from bot import Action
from poker_core import classify_hand, hand_rank
from deep_thought_v22 import DeepThoughtV22Bot

DEEP23_CONFIG = {
    "SMALL_TURN_CHECK_FRAC": 0.45,              # bets under this share of the pot become checks; 0 = off
    "SMALL_TURN_CHECK_BUCKETS": ("WEAK",),      # our hand on the turn board
    "SMALL_TURN_CHECK_AIR_ONLY": False,         # only when no hole card pairs the board (not weak pairs)
    "SMALL_TURN_RESIZE": 0.5,                   # bet this share of the pot instead; None = check
    # keep the small bet against opponents who raise our postflop bets this often (by our read)
    "SMALL_TURN_MAX_RAISE": None,               # e.g. 0.12; None = no gate
    "RAISE_READ_PRIOR": 0.08, "RAISE_READ_WEIGHT": 20,
    # resize only against opponents who fold to turn bets at least this often (v21's per-street
    # counts, which profiles carry); others keep v22's small bet. None = no gate
    "SMALL_TURN_MIN_TURN_FOLD": 0.5,
    "TURN_FOLD_PRIOR": 0.35, "TURN_FOLD_WEIGHT": 15,
}


class DeepThoughtV23Bot(DeepThoughtV22Bot):
    def __init__(self, cfg=default_config, overrides=None, seed=None):
        super().__init__(cfg, {**DEEP23_CONFIG, **(overrides or {})}, seed)
        self.small_turn_checks = 0
        self.bet_faced = {}        # seat -> times facing our postflop bet
        self.bet_raised = {}       # seat -> times they raised it

    def turn_fold_rate(self, seat):
        c, sd = self.cfg, self.sd
        folds = getattr(sd, "street_folds", {}).get((seat, "turn"), 0)
        chances = getattr(sd, "street_fold_chances", {}).get((seat, "turn"), 0)
        return (folds + c.TURN_FOLD_PRIOR * c.TURN_FOLD_WEIGHT) / (chances + c.TURN_FOLD_WEIGHT)

    def raise_rate(self, seat):
        c = self.cfg
        return (self.bet_raised.get(seat, 0) + c.RAISE_READ_PRIOR * c.RAISE_READ_WEIGHT) / \
               (self.bet_faced.get(seat, 0) + c.RAISE_READ_WEIGHT)

    def on_hand_end(self, history, seats_dealt, showdown=None, board=None, my_seat=None):
        me = getattr(self, "_my_seat", None) if my_seat is None else my_seat
        for street in ("flop", "turn", "river"):
            ours, answered = False, set()
            for st, seat, kind, _ in history:
                if st != street:
                    continue
                if seat == me:
                    ours = kind in ("bet", "raise", "allin")
                    answered = set()
                elif ours and seat not in answered and kind != "check":
                    answered.add(seat)
                    self.bet_faced[seat] = self.bet_faced.get(seat, 0) + 1
                    if kind in ("raise", "allin", "bet"):
                        self.bet_raised[seat] = self.bet_raised.get(seat, 0) + 1
        return super().on_hand_end(history, seats_dealt, showdown=showdown, board=board, my_seat=my_seat)

    def act(self, s):
        a = super().act(s)
        c = self.cfg
        if (c.SMALL_TURN_CHECK_FRAC and s.street == "turn" and s.to_call == 0 and a.kind == "bet"
                and a.amount - s.me.bet < c.SMALL_TURN_CHECK_FRAC * s.pot
                and a.amount - s.me.bet < s.me.stack
                and classify_hand(s.hole_cards, s.board, self.good_kicker) in c.SMALL_TURN_CHECK_BUCKETS
                and not (c.SMALL_TURN_CHECK_AIR_ONLY and
                         hand_rank(list(s.hole_cards) + list(s.board))[0] > hand_rank(list(s.board))[0])):
            self.small_turn_checks += 1
            opp = [p.seat for p in s.players if p.seat != s.my_seat and p.active]
            if c.SMALL_TURN_MAX_RAISE is not None and opp and max(self.raise_rate(o) for o in opp) > c.SMALL_TURN_MAX_RAISE:
                self.small_turn_checks -= 1
                return a                                      # keep the small bet against raisers
            if c.SMALL_TURN_MIN_TURN_FOLD is not None and opp and min(self.turn_fold_rate(o) for o in opp) < c.SMALL_TURN_MIN_TURN_FOLD:
                self.small_turn_checks -= 1
                return a                                      # keep the small bet against callers
            if c.SMALL_TURN_RESIZE:
                size = min(s.me.stack, max(int(c.SMALL_TURN_RESIZE * s.pot), s.min_raise_to - s.me.bet))
                return Action("allin" if size >= s.me.stack else "bet", s.me.bet + size)
            return Action("check")
        return a
