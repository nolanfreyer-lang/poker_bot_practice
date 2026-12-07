# Where the chips come from, heads-up: net BB by how the hand ended, per bot slot, plus position,
# preflop stats (VPIP/PFR/3-bet, fold to 3-bet) and postflop aggression, us vs our opponents.
import json, sys, collections
F = '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot/chipzen_replays/full/'
ids = json.load(open(sys.argv[1]))
T = collections.defaultdict(lambda: collections.Counter())
for mid in ids:
    d = json.load(open(F + mid + '.json'))
    names = {p['seat']: p['name'] for p in d['metadata']['players']}
    if len(names) != 2: continue
    me = next(s for s, n in names.items() if n.lower().startswith('deep_thought'))
    o = next(s for s in names if s != me); slot = names[me][13:]
    for h in d['hands']:
        st = {s['seat']: s['starting_stack'] for s in h['starting_stacks']}
        if st.get(me, 0) <= 0 or st.get(o, 0) <= 0: continue
        bb = h['blinds']['big_blind']; eff = min(st[me], st[o]) / bb
        net = (h['stacks_after'][str(me)] - st[me]) / bb
        t = T[(slot, 'eff<20' if eff < 20 else 'eff20+')]
        t['hands'] += 1; t['net'] += net
        sb = next(a['seat'] for a in h['streets'][0]['actions'] if a['action_type'] == 'post_small_blind')
        t['net_' + ('btn' if sb == me else 'bb')] += net
        end = None; who = None; pf = h['streets'][0]['actions']
        raises = [a['seat'] for a in pf if a['action_type'] == 'raise']
        vol = [a for a in pf if a['seat'] == me and a['action_type'] in ('call', 'raise')]
        if any(a['action_type'] in ('call', 'raise') for a in pf if a['seat'] == me and not (a['action_type'] == 'call' and sb != me and len(raises) == 0)): t['vpip'] += 1
        if me in raises: t['pfr'] += 1
        if len(raises) >= 2 and raises[0] == o and raises[1] == me: t['3bet'] += 1
        if raises and raises[0] == o: t['faced_open'] += 1
        if len(raises) >= 2 and raises[0] == me and raises[1] == o:
            t['faced_3bet'] += 1
            nxt = [a for a in pf if a['seat'] == me][-1]
            if nxt['action_type'] == 'fold': t['fold_3bet'] += 1
        for s in h['streets']:
            for a in s['actions']:
                if a['action_type'] == 'fold': end = s['street']; who = 'us' if a['seat'] == me else 'op'
        key = f"{who} fold {end}" if end else ('showdown' if h['streets'][-1]['street'] == 'river' or len(h['community_cards']) == 5 else 'other')
        t['n:' + key] += 1; t['b:' + key] += net
        if not end and h.get('showdown') is not None: pass
for k in sorted(T):
    t = T[k]; n = t['hands']
    print(f"\n{k[0]} {k[1]}: {n} hands, {100*t['net']/n:+.1f} bb/100 (button {100*t['net_btn']/n*2:+.0f}, big blind {100*t['net_bb']/n*2:+.0f})")
    print(f"   VPIP {t['vpip']/n:.0%}  PFR {t['pfr']/n:.0%}  3-bet {t['3bet']/max(1,t['faced_open']):.0%} of opens faced  fold to 3-bet {t['fold_3bet']/max(1,t['faced_3bet']):.0%} ({t['faced_3bet']})")
    for kk in sorted([x[2:] for x in t if x.startswith('n:')]):
        print(f"   {kk:18s} {t['n:'+kk]:5d} hands ({t['n:'+kk]/n:4.0%})  {t['b:'+kk]:+8.1f} BB  {t['b:'+kk]/t['n:'+kk]:+6.2f}/hand")
