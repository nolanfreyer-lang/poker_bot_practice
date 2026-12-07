# Hands where we folded on the turn/river (heads-up, eff >= 20 BB): our line, invested, hands, equity.
import json, sys, collections, itertools
sys.path.insert(0, '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot')
from poker_core import parse_cards, hand_rank, classify_hand
F = '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot/chipzen_replays/full/'
ids = json.load(open(sys.argv[1])); SLOT = sys.argv[2]; STREET = sys.argv[3]; SHOW = int(sys.argv[4])
def equity(a, b, board):
    dead = set(a + b + board); deck = [c for c in range(52) if c not in dead]; need = 5 - len(board)
    w = n = 0
    for r in ([()] if need == 0 else itertools.combinations(deck, need)):
        bd = board + list(r); x, y = hand_rank(a + bd), hand_rank(b + bd); w += 1 if x > y else .5 if x == y else 0; n += 1
    return w / n
pat = collections.defaultdict(lambda: [0, 0.0, 0.0]); rows = []
for mid in ids:
    d = json.load(open(F + mid + '.json'))
    names = {p['seat']: p['name'] for p in d['metadata']['players']}
    if len(names) != 2: continue
    me = next(s for s, n in names.items() if n.lower().startswith('deep_thought'))
    if names[me][13:] != SLOT: continue
    o = next(s for s in names if s != me)
    for h in d['hands']:
        st = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
        if st.get(me, 0) <= 0 or st.get(o, 0) <= 0: continue
        bb = h['blinds']['big_blind']
        if min(st[me], st[o]) / bb < 20: continue
        last = h['streets'][-1]
        if last['street'] != STREET or not any(a['action_type'] == 'fold' and a['seat'] == me for a in last['actions']): continue
        hc = {int(k): parse_cards(v) for k, v in h['hole_cards'].items()}
        board = parse_cards(h['community_cards'])
        lines = []
        for s in h['streets']:
            ab = ''.join(('U' if a['seat'] == me else 'o') + {'check': 'x', 'call': 'c', 'raise': 'r', 'bet': 'b', 'fold': 'f'}.get(a['action_type'], '') for a in s['actions'] if not a['action_type'].startswith('post'))
            lines.append(ab)
        net = (h['stacks_after'][str(me)] - st[me]) / bb
        eq = equity(hc[me], hc[o], board)
        # pattern: flop line / turn line
        key = ' / '.join(lines[1:])
        pat[key][0] += 1; pat[key][1] += net
        rows.append((net, eq, names[o][:14], ' '.join(h['hole_cards'][str(me)]), ' '.join(h['hole_cards'][str(o)]), ' '.join(h['community_cards']), classify_hand(hc[me], board), classify_hand(hc[o], board),
                     ' | '.join(s['street'][:1] + ':' + ' '.join(('U' if a['seat'] == me else 'o') + a['action_type'][:2] + (f"{(a.get('amount') or 0)/bb:.1f}" if a.get('amount') else '') for a in s['actions'] if not a['action_type'].startswith('post')) for s in h['streets'])))
print(f'{SLOT}: {len(rows)} {STREET} folds, {sum(r[0] for r in rows):+.0f} BB; equity vs their hand when we folded (at {STREET}): mean {sum(r[1] for r in rows)/max(1,len(rows)):.0%}')
print('by line (flop / turn [/ river]):')
for k, v in sorted(pat.items(), key=lambda x: x[1][1])[:12]: print(f'   {v[0]:3d} {v[1]:+7.1f} BB   {k}')
print('our bucket when folding:', collections.Counter(r[6] for r in rows).most_common())
print('their bucket:', collections.Counter(r[7] for r in rows).most_common())
for r in sorted(rows)[:SHOW]:
    print(f"{r[0]:+6.1f} eq {r[1]:4.0%} vs {r[2]:14s} us {r[3]} ({r[6]}) op {r[4]} ({r[7]}) [{r[5]}]\n        {r[8]}")
