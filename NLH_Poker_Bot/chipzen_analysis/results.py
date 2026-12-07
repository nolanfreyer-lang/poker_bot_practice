# Per-match results for a list of ids (full replays): bot slot, table size, opponent(s), hands, chips, bb/100.
# Then totals by slot, by table size, and by opponent (heads-up). usage: results.py ids.json [min_start]
import json, sys, collections
F = '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot/chipzen_replays/full/'
ids = json.load(open(sys.argv[1])); since = sys.argv[2] if len(sys.argv) > 2 else ''
rows = []
for mid in ids:
    d = json.load(open(F + mid + '.json'))
    if d['metadata']['start_time'] < since: continue
    names = {p['seat']: p['name'] for p in d['metadata']['players']}
    me = next(s for s, n in names.items() if n.lower().startswith('deep_thought'))
    net = 0.0; n = 0
    for h in d['hands']:
        st = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
        if st.get(me, 0) <= 0: continue
        n += 1; net += (h['stacks_after'][str(me)] - st[me]) / h['blinds']['big_blind']
    res = {r['name']: r for r in d['metadata']['final_result']}
    r = res[names[me]]
    opp = ','.join(v for k, v in names.items() if k != me)
    rows.append((d['metadata']['start_time'][:16], mid[:8], names[me].replace('Deep_Thought-', ''), len(names), opp, n, r['net_chips'], r.get('placement') or r.get('rank') or r.get('finish'), net))
rows.sort()
for t, m, slot, k, opp, n, chips, place, net in rows:
    print(f"{t[5:]} {m} {slot:15s} {k}p {opp[:44]:44s} {n:4d}h {chips:+8.0f} {'' if place is None else 'place '+str(place):8s} {100*net/max(1,n):+7.1f} bb/100")
print()
agg = collections.defaultdict(lambda: [0, 0, 0, 0.0])
for t, m, slot, k, opp, n, chips, place, net in rows:
    for key in [('slot', slot, 'HU' if k == 2 else 'multi'), ('size', k)] + ([('opp', opp)] if k == 2 else []):
        a = agg[key]; a[0] += 1; a[1] += chips > 0; a[2] += n; a[3] += net
for key in sorted(agg, key=lambda k: (k[0], -agg[k][0])):
    m, w, n, net = agg[key]
    print(f"{' '.join(map(str, key)):40s} {w:3d}/{m:<3d} won  {n:5d} hands  {100*net/max(1,n):+7.1f} bb/100")
