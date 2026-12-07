# Luck-adjusted results: in heads-up hands that went all-in before the river, replace the actual
# result with our equity share of the pot at the moment the money went in.
# Also: how each match ended (the busting hand), and our biggest losing hands.
# usage: allin.py ids.json slot [show]
import json, sys, itertools, random, collections
sys.path.insert(0, '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot')
from poker_core import parse_cards, hand_rank, hand_class, classify_hand
F = '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot/chipzen_replays/full/'
ids = json.load(open(sys.argv[1])); SLOT = sys.argv[2]; SHOW = int(sys.argv[3]) if len(sys.argv) > 3 else 0
random.seed(2)
def equity(a, b, board):
    dead = set(a + b + board); deck = [c for c in range(52) if c not in dead]; need = 5 - len(board)
    runs = [()] if need == 0 else itertools.combinations(deck, need) if need <= 2 else (random.sample(deck, need) for _ in range(1500))
    w = n = 0
    for r in runs:
        bd = board + list(r); x, y = hand_rank(a + bd), hand_rank(b + bd)
        w += 1 if x > y else 0.5 if x == y else 0; n += 1
    return w / n
tot = collections.Counter(); bust = []; big = []
for mid in ids:
    d = json.load(open(F + mid + '.json'))
    names = {p['seat']: p['name'] for p in d['metadata']['players']}
    if len(names) != 2: continue
    me = next(s for s, n in names.items() if n.lower().startswith('deep_thought'))
    if names[me].replace('Deep_Thought-', '') != SLOT: continue
    o = next(s for s in names if s != me)
    tot['matches'] += 1
    for h in d['hands']:
        st = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
        if st.get(me, 0) <= 0 or st.get(o, 0) <= 0: continue
        bb = h['blinds']['big_blind']; act = (h['stacks_after'][str(me)] - st[me]) / bb
        hc = {int(k): parse_cards(v) for k, v in h['hole_cards'].items() if v}
        tot['hands'] += 1; tot['net'] += act; adj = act
        # find when both are all-in / no more decisions: last street with an action, board then
        put = collections.Counter(); allin_street = None
        for s in h['streets']:
            for a in s['actions']:
                put[a['seat']] += a.get('amount') or 0
            if allin_street is None and min(put[me], put[o]) >= min(st[me], st[o]) - 1 and not any(a['action_type'] == 'fold' for a in s['actions']):
                allin_street = s['street']   # all the money is in
        board_all = parse_cards(h['community_cards'])
        if allin_street and allin_street != 'river' and me in hc and o in hc and len(board_all) == 5:
            nb = {'preflop': 0, 'flop': 3, 'turn': 4}[allin_street]
            eq = equity(hc[me], hc[o], board_all[:nb])
            cap = min(st[me], st[o]); pm, po = min(put[me], cap), min(put[o], cap); pot = pm + po
            adj = (eq * pot - pm) / bb
            tot['allins'] += 1; tot['ai_act'] += act; tot['ai_adj'] += adj
        tot['adj'] += adj
        big.append((act, adj, mid[:8], names[o], h, hc, st, bb))
    last = d['hands'][-1]
lo = sorted(big, key=lambda x: x[0])
print(f"{SLOT} heads-up: {tot['matches']} matches, {tot['hands']} hands, actual {100*tot['net']/tot['hands']:+.1f} bb/100, all-in adjusted {100*tot['adj']/tot['hands']:+.1f} bb/100")
print(f"  {tot['allins']} all-ins before the river: actual {tot['ai_act']:+.0f} BB, expected {tot['ai_adj']:+.0f} BB (luck {tot['ai_act']-tot['ai_adj']:+.0f} BB)")
for act, adj, m, on, h, hc, st, bb in lo[:SHOW]:
    print(f"\n  {m} vs {on[:16]:16s} hand {h['hand_number']:3d} {act:+6.1f} BB (EV {adj:+6.1f})  eff {min(st.values())/bb:.0f} BB  cards {h['hole_cards']}  board {' '.join(h['community_cards'])}")
    for s in h['streets']:
        print('     ', s['street'][:4], ' '.join(f"{'us' if not a['player'].startswith(on) else 'op'}:{a['action_type'].replace('post_','')[:6]}{round((a.get('amount') or 0)/bb,1) or ''}" for a in s['actions']))
