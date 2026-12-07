# Real turn spots: our bot led the turn (first bet on the street) heads-up, eff >= 20 BB.
# Each spot is replayed into fresh bots (profiles loaded, the match's earlier hands fed in,
# our earlier actions in the hand replayed) and the decision rerun for each bot named.
# Hindsight value of a bet vs checking, from the opponent's actual cards: fold -> +pot,
# call -> eq*(pot+2*bet)-bet, raise -> -bet; checking -> eq*pot.
# usage: spots.py IDS.json BOT [BOT...]     (BOT = v22, v23, ...; OV_<bot>='{json}' adds overrides)
import json, sys, os, importlib, collections
sys.path.insert(0, "/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot")
os.chdir("/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot")
from bot import GameState, PlayerInfo
from poker_core import parse_cards, classify_hand, hand_rank
from chipzen_profiles import hand_history
F = "chipzen_replays/full/"
P = json.load(open("chipzen_profiles.json")); P = P.get("profiles", P)
NB = {'preflop': 0, 'flop': 3, 'turn': 4, 'river': 5}
ids = json.load(open(sys.argv[1])); BOTS = sys.argv[2:]
CLS = {b: getattr(importlib.import_module(f"deep_thought_{b}"), f"DeepThought{b.upper()}Bot") for b in BOTS}
SEEDS = int(os.environ.get("SEEDS", "2"))

def fresh(Bot, ov, d, names, me, target, seed):
    b = Bot(seed=seed, overrides={"USE_ICM": False, **ov})
    for o in names:
        if o != me: b.load_named_profile(o, names[o], P)
    b._my_seat = me
    for h in d['hands']:
        if h['hand_number'] >= target: return b, h
        hist, dealt = hand_history(h)
        folded = any(e[2] == 'fold' for e in hist)
        shown = {} if folded else {int(x['seat']): parse_cards(x['hole_cards']) for x in h.get('showdown') or []}
        b.on_hand_end(hist, dealt, showdown=shown, board=parse_cards(h['community_cards']), my_seat=me)

def state_at(h, upto, me):
    hist, dealt = hand_history(h)
    start = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
    pre = hist[:upto]; street = hist[upto][0]; paid = {}
    for st, seat, kind, amt in pre: paid.setdefault(st, {})[seat] = max(paid.get(st, {}).get(seat, 0), amt)
    spent = {s: sum(v.get(s, 0) for v in paid.values()) for s in start}
    bets = paid.get(street, {}); pot = sum(spent.values()); high = max(bets.values()) if bets else 0
    players = [PlayerInfo(seat=s, stack=start[s] - spent[s], bet=bets.get(s, 0)) for s in sorted(start)]
    m = next(p for p in players if p.seat == me)
    btn = next(seat for st, seat, kind, amt in hist if kind == 'blind')
    return GameState(my_seat=me, hole_cards=parse_cards(h['hole_cards'][str(me)]), board=parse_cards(h['community_cards'][:NB[street]]),
                     street=street, pot=pot, players=players, button_seat=btn, small_blind=h['blinds']['small_blind'],
                     big_blind=h['blinds']['big_blind'], to_call=min(high - m.bet, m.stack), min_raise_to=min(max(2 * high, high + h['blinds']['big_blind']), m.stack + m.bet),
                     max_raise_to=m.stack + m.bet, history=pre, hand_number=h['hand_number'])

def eq_river(a, b, board):
    deck = [c for c in range(52) if c not in a + b + board]; w = 0
    for r in deck:
        x, y = hand_rank(a + board + [r]), hand_rank(b + board + [r]); w += 1 if x > y else .5 if x == y else 0
    return w / len(deck)

R = collections.defaultdict(lambda: collections.defaultdict(float)); nspots = collections.Counter()
for mid in ids:
    d = json.load(open(F + mid + '.json'))
    names = {p['seat']: p['name'] for p in d['metadata']['players']}
    if len(names) != 2: continue
    me = next((s for s, n in names.items() if n.startswith('Deep_Thought')), None)
    if me is None: continue
    o = next(s for s in names if s != me)
    for h in d['hands']:
        st = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
        if st.get(me, 0) <= 0 or st.get(o, 0) <= 0 or min(st.values()) / h['blinds']['big_blind'] < 20: continue
        hist, dealt = hand_history(h)
        idx = next((i for i, e in enumerate(hist) if e[0] == 'turn' and e[2] in ('bet', 'raise', 'allin')), None)
        if idx is None or hist[idx][1] != me or hist[idx][2] != 'bet': continue
        hc = parse_cards(h['hole_cards'][str(me)]); oc = parse_cards(h['hole_cards'][str(o)]); board = parse_cards(h['community_cards'][:4])
        bucket = classify_hand(hc, board)
        if bucket not in ('WEAK', 'DRAW'): continue
        s0 = state_at(h, idx, me); bet = hist[idx][3]; pot = s0.pot; bb = h['blinds']['big_blind']
        resp = next((e[2] for e in hist[idx + 1:] if e[1] == o), None)
        e = eq_river(hc, oc, board)
        val = pot if resp == 'fold' else (e * (pot + 2 * bet) - bet) if resp == 'call' else -bet
        diff = (val - e * pot) / bb                      # the real bet's value vs checking, in BB
        size = 'small' if bet < 0.45 * pot else 'big'
        key = (bucket, size); nspots[key] += 1
        R[key]['actual'] += diff
        mine = [i for i, x in enumerate(hist) if x[1] == me and x[2] != 'blind']
        K = mine.index(idx)
        for b in BOTS:
            ov = json.loads(os.environ.get('OV_' + b, '{}'))
            for seed in range(SEEDS):
                bot, hh = fresh(CLS[b], ov, d, names, me, h['hand_number'], seed)
                for k in range(K): bot.act(state_at(hh, mine[k], me))
                a = bot.act(state_at(hh, mine[K], me))
                bets = a.kind in ('bet', 'raise', 'allin')
                R[key][b + ' bets'] += bets / SEEDS
                R[key][b + ' kept'] += diff * bets / SEEDS        # value of the real bet, where this bot still bets
print('turn leads with WEAK/DRAW hands, heads-up; small = under 45% pot')
print('kept = hindsight BB vs checking of the real bets that this bot still makes (higher is better)')
for key in sorted(nspots):
    r = R[key]
    print(f"{key[0]:5s} {key[1]:5s} {nspots[key]:4d} spots  real bets {r['actual']:+7.1f} BB  " +
          '  '.join(f"{b}: bets {r[b + ' bets']:5.1f}, kept {r[b + ' kept']:+7.1f}" for b in BOTS))
