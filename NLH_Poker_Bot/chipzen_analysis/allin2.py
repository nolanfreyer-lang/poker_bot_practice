# Each heads-up all-in before the river: who put the last raise in, our hand vs theirs, equity, EV.
import json, sys, itertools, random, collections
sys.path.insert(0, '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot')
from poker_core import parse_cards, hand_rank, hand_class
F = '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot/chipzen_replays/full/'
ids = json.load(open(sys.argv[1])); SLOTS = sys.argv[2].split(',')
random.seed(2)
def equity(a, b, board):
    dead = set(a + b + board); deck = [c for c in range(52) if c not in dead]; need = 5 - len(board)
    runs = [()] if need == 0 else itertools.combinations(deck, need) if need <= 2 else (random.sample(deck, need) for _ in range(2000))
    w = n = 0
    for r in runs:
        bd = board + list(r); x, y = hand_rank(a + bd), hand_rank(b + bd)
        w += 1 if x > y else 0.5 if x == y else 0; n += 1
    return w / n
rows = []
for mid in ids:
    d = json.load(open(F + mid + '.json'))
    names = {p['seat']: p['name'] for p in d['metadata']['players']}
    if len(names) != 2: continue
    me = next(s for s, n in names.items() if n.lower().startswith('deep_thought'))
    if names[me].replace('Deep_Thought-', '') not in SLOTS: continue
    o = next(s for s in names if s != me)
    for h in d['hands']:
        st = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
        if st.get(me, 0) <= 0 or st.get(o, 0) <= 0: continue
        bb = h['blinds']['big_blind']
        hc = {int(k): parse_cards(v) for k, v in h['hole_cards'].items() if v}
        put = collections.Counter(); ai = None; aggr = None; line = []
        for s in h['streets']:
            for a in s['actions']:
                put[a['seat']] += a.get('amount') or 0
                if a['action_type'] in ('raise', 'bet'): aggr = a['seat']
                if not a['action_type'].startswith('post'): line.append(('us' if a['seat'] == me else 'op') + ':' + a['action_type'][:5] + (f"{(a.get('amount') or 0)/bb:.0f}" if a.get('amount') else ''))
            if ai is None and min(put[me], put[o]) >= min(st[me], st[o]) - 1 and not any(a['action_type'] == 'fold' for a in s['actions']):
                ai = s['street']; break
        board = parse_cards(h['community_cards'])
        if not ai or ai == 'river' or len(board) < 5 or me not in hc or o not in hc: continue
        nb = {'preflop': 0, 'flop': 3, 'turn': 4}[ai]
        eq = equity(hc[me], hc[o], board[:nb]); cap = min(st[me], st[o]); pm, po = min(put[me], cap), min(put[o], cap); pot = pm + po
        ev = (eq * pot - pm) / bb; act = (h['stacks_after'][str(me)] - st[me]) / bb
        eff = min(st[me], st[o]) / bb
        rows.append((ev, act, eq, ai, 'us' if aggr == me else 'op', eff, names[me][13:], names[o][:16], ' '.join(h['hole_cards'][str(me)]), ' '.join(h['hole_cards'][str(o)]), ' '.join(h['community_cards'][:nb]), ' '.join(line)[:90]))
rows.sort()
agg = collections.defaultdict(lambda: [0, 0.0, 0.0])
for r in rows:
    k = (r[3], r[4], 'eff<15' if r[5] < 15 else 'eff15-40' if r[5] < 40 else 'eff40+')
    agg[k][0] += 1; agg[k][1] += r[0]; agg[k][2] += r[1]
print('street  last-raise  depth      n   EV BB  actual BB')
for k in sorted(agg): print(f'{k[0]:8s} {k[1]:3s} {k[2]:9s} {agg[k][0]:4d} {agg[k][1]:+7.1f} {agg[k][2]:+7.1f}')
print()
for r in rows[:int(sys.argv[3]) if len(sys.argv) > 3 else 25]:
    print(f"EV {r[0]:+6.1f} act {r[1]:+6.1f} eq {r[2]:4.0%} {r[3]:7s} {r[4]} eff {r[5]:5.1f} {r[6]:14s} vs {r[7]:16s} us {r[8]:6s} op {r[9]:6s} [{r[10]}] {r[11]}")
