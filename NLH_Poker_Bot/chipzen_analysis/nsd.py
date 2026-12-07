# Non-showdown analysis from the signed-in replays (every hole card known).
#   A. Our folds facing a bet: equity against the opponent's ACTUAL hand vs the price.
#   B. Opponent responses to our bets, by their actual bucket x size.
#   C. Preflop folds facing a raise.  D. By opponent.
#   E. Our bets with weak hands (WEAK/DRAW), by street x size: fold rate and net vs check (hindsight).
# usage: nsd.py ids.json|all [hu|multi|all]
import json, sys, os, random, collections, itertools
sys.path.insert(0, '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot')
from poker_core import parse_cards, hand_rank, classify_hand, hand_class
F = '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot/chipzen_replays/full/'
IDS = None if sys.argv[1] == 'all' else set(json.load(open(sys.argv[1])))
MODE = sys.argv[2] if len(sys.argv) > 2 else 'hu'
random.seed(1)

def equity(mine, theirs, board):
    dead = set(mine + theirs + board)
    deck = [c for c in range(52) if c not in dead]
    need = 5 - len(board)
    runs = [()] if need == 0 else itertools.combinations(deck, need) if need <= 2 else (random.sample(deck, need) for _ in range(300))
    w = n = 0
    for r in runs:
        b = board + list(r)
        a, o = hand_rank(mine + b), hand_rank(theirs + b)
        w += 1 if a > o else 0.5 if a == o else 0; n += 1
    return w / n

def sbin(x):
    return '<=40%' if x <= 0.4 else '<=60%' if x <= 0.6 else '<=85%' if x <= 0.85 else '<=120%' if x <= 1.2 else '>120%'

A = collections.defaultdict(list); B = collections.defaultdict(collections.Counter); C = collections.defaultdict(list)
OPP = collections.defaultdict(lambda: collections.defaultdict(list))
E = collections.defaultdict(list)   # (street, size) -> [(folded, eq vs actual, bet BB, pot BB, opp)]
nm = nh = 0
for fn in os.listdir(F):
    if not fn.endswith('.json') or (IDS is not None and fn[:-5] not in IDS): continue
    d = json.load(open(F + fn))
    names = {p['seat']: p['name'] for p in d['metadata']['players']}
    mine = [s for s, n in names.items() if n.lower().startswith('deep_thought')]
    if len(mine) != 1: continue
    me = mine[0]
    if MODE == 'hu' and len(names) != 2: continue
    if MODE == 'multi' and len(names) == 2: continue
    nm += 1
    for h in d['hands']:
        st = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
        if st.get(me, 0) <= 0: continue
        bb = h['blinds']['big_blind']
        live = [s for s in st if st[s] > 0]
        if min(st[s] for s in live) / bb < 20: continue
        hc = {int(k): parse_cards(v) for k, v in (h.get('hole_cards') or {}).items() if v}
        if me not in hc: continue
        nh += 1
        board_all = parse_cards(h['community_cards'])
        pot = 0; folded = set()
        for s in h['streets']:
            street = s['street']
            board = board_all[:{'preflop': 0, 'flop': 3, 'turn': 4, 'river': 5}[street]]
            bets = collections.Counter(); high = 0; nraises = 0; last_bettor = None; my_bet = None
            for a in s['actions']:
                amt = a.get('amount') or 0; seat = a['seat']; kind = a['action_type']
                facing = high - bets[seat]
                if kind.startswith('post'):
                    bets[seat] += amt; pot += amt; high = max(high, bets[seat]); continue
                opps = [x for x in live if x != me and x not in folded]
                if seat == me and facing > 0 and len(opps) == 1 and opps[0] in hc:
                    o = opps[0]; to_call = min(facing, st[me]); price = to_call / (pot + to_call)
                    if street == 'preflop':
                        if kind == 'fold' and nraises >= 1:
                            C['open' if nraises == 1 else '3bet+'].append((equity(hc[me], hc[o], []), price, names[o]))
                    elif kind == 'fold':
                        rec = (equity(hc[me], hc[o], board), price, to_call / bb, classify_hand(hc[o], board), names[o])
                        A[(street, classify_hand(hc[me], board), sbin(facing / max(1, pot - facing)))].append(rec)
                        OPP[names[o]][street].append(rec)
                # our first bet on a street (no bet before) heads-up, weak hand
                if seat == me and street != 'preflop' and high == 0 and kind in ('bet', 'raise') and amt > 0 and len(opps) == 1 and opps[0] in hc:
                    b = classify_hand(hc[me], board)
                    if b in ('WEAK', 'DRAW'):
                        my_bet = dict(k=(street, sbin(amt / max(1, pot))), eq=equity(hc[me], hc[opps[0]], board), bet=amt / bb, pot=pot / bb, opp=names[opps[0]])
                if seat != me and last_bettor == me and facing > 0 and street != 'preflop' and seat in hc:
                    key = (street, classify_hand(hc[seat], board), sbin(facing / max(1, pot - facing)))
                    B[key][kind if kind in ('fold', 'call') else 'raise'] += 1
                    if my_bet is not None:
                        E[my_bet['k']].append((kind == 'fold', kind not in ('fold', 'call'), my_bet['eq'], my_bet['bet'], my_bet['pot'], my_bet['opp']))
                        my_bet = None
                if kind in ('bet', 'raise') or (kind == 'call' and False):
                    last_bettor = seat; nraises += 1 if street == 'preflop' else 0
                if kind == 'fold': folded.add(seat)
                bets[seat] += amt; pot += amt; high = max(high, bets[seat])

print(f'{nm} matches, {nh} hands ({MODE}, eff >= 20 BB)\n')
print('A. OUR POSTFLOP FOLDS: hindsight EV of calling against the actual hand')
tot = collections.Counter()
for k in sorted(A, key=lambda k: (['flop', 'turn', 'river'].index(k[0]), k[1], k[2])):
    xs = A[k]; n = len(xs)
    ev = sum(x[0] * (x[2] / x[1]) - x[2] for x in xs) / n
    tot[k[0]] += ev * n; tot[k[0] + 'n'] += n
    if n >= 8: print(f'  {k[0]:6s} {k[1]:12s} {k[2]:7s} {n:4d} eq {sum(x[0] for x in xs)/n:4.0%} price {sum(x[1] for x in xs)/n:4.0%} {ev:+6.2f}/fold')
for s in ('flop', 'turn', 'river'):
    if tot[s + 'n']: print(f'  {s}: {tot[s+"n"]} folds, {tot[s]:+.0f} BB total ({tot[s]/tot[s+"n"]:+.2f}/fold)')
print('\nB. OPPONENT RESPONSES TO OUR BETS, by their actual bucket (n>=10)')
for k in sorted(B, key=lambda k: (['flop', 'turn', 'river'].index(k[0]), k[1], k[2])):
    c = B[k]; n = sum(c.values())
    if n >= 10: print(f'  {k[0]:6s} {k[1]:12s} {k[2]:7s} {n:4d} fold {c["fold"]/n:4.0%} call {c["call"]/n:4.0%} raise {c["raise"]/n:4.0%}')
print('\nC. OUR PREFLOP FOLDS facing a raise')
for k, xs in C.items():
    n = len(xs); eq = sum(x[0] for x in xs) / n; pr = sum(x[1] for x in xs) / n
    print(f'  {k}: {n} folds, equity vs actual {eq:.0%}, price {pr:.0%}, eq>price {sum(x[0]>x[1] for x in xs)/n:.0%}')
print('\nD. BY OPPONENT (postflop folds, n>=8): hindsight EV of calling')
rows = []
for o, dd in OPP.items():
    xs = [x for v in dd.values() for x in v]
    if len(xs) >= 8:
        ev = sum(x[0] * (x[2] / x[1]) - x[2] for x in xs); rows.append((ev, o, len(xs)))
for ev, o, n in sorted(rows)[::-1]: print(f'  {o[:28]:28s} {n:4d} folds  {ev:+7.1f} BB ({ev/n:+.2f}/fold)')
print('\nE. OUR WEAK-HAND (WEAK/DRAW) BETS, first bet on the street, heads-up')
print('   net vs check (rough): fold -> +pot; else -> eq*(pot+2bet)-bet vs eq*pot if checked')
for k in sorted(E, key=lambda k: (['flop', 'turn', 'river'].index(k[0]), k[1])):
    xs = E[k]; n = len(xs)
    if n < 5: continue
    gain = 0
    for f, r, eq, bet, pot, o in xs:
        bet_ev = pot if f else (eq * (pot + 2 * bet) - bet if not r else -bet * 0.0 + 0)   # raised: we usually fold, lose nothing more than the bet... approximated below
        if r: bet_ev = -bet
        gain += bet_ev - eq * pot
    need = sum(x[3] / (x[3] + x[4]) for x in xs) / n
    print(f'  {k[0]:6s} {k[1]:7s} {n:4d} bets  folds {sum(x[0] for x in xs)/n:4.0%} (need {need:4.0%})  vs check {gain:+7.1f} BB ({gain/n:+.2f}/bet)')
