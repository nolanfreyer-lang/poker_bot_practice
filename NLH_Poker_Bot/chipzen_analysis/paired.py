# Paired test: the same tables, cards and opponents for each variant of the candidate bot.
# usage: paired.py FIELD TABLES HANDS DEPTH_BB VARIANT...     FIELD: hu_chaos | hu_field | usual6 | chaos6 | strongN | usualN
# A variant written name='{json}' is BASE (env BASE, default DeepThoughtV19Bot) with those overrides.
import random, statistics as st, sys, json, os
sys.path.insert(0, '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot')
from multiprocessing import Pool
from local_sim import Table
from local_sim_robust import REGISTRY
from deep_thought_v4 import DeepThoughtV4Bot
from deep_thought_v12 import DeepThoughtV12Bot
from chaos_mimic import ChaosMimic
from deep_thought_v14 import DeepThoughtV14Bot
from deep_thought_v15 import DeepThoughtV15Bot
from deep_thought_v17 import DeepThoughtV17Bot
from deep_thought_v18 import DeepThoughtV18Bot
from deep_thought_v19 import DeepThoughtV19Bot
from choas_mimic import ChoasMimic
from deep_thought_v20 import DeepThoughtV20Bot
from deep_thought_v21 import DeepThoughtV21Bot
from deep_thought_v22 import DeepThoughtV22Bot
from deep_thought_v23 import DeepThoughtV23Bot
EXTRA = {'v20': (DeepThoughtV20Bot, {}), 'v21': (DeepThoughtV21Bot, {}), 'v22': (DeepThoughtV22Bot, {}), 'v23': (DeepThoughtV23Bot, {})}
REG = {**REGISTRY, 'V12': lambda s: DeepThoughtV12Bot(seed=s, overrides={'USE_ICM': False}), 'V17': lambda s: DeepThoughtV17Bot(seed=s, overrides={'USE_ICM': False}), 'V19': lambda s: DeepThoughtV19Bot(seed=s, overrides={'USE_ICM': False}), 'CHAOS': lambda s: ChaosMimic(s), 'CHOAS': lambda s: ChoasMimic(s), 'V4': lambda s: DeepThoughtV4Bot(seed=s, overrides={'USE_ICM': False})}
POOL = ['TEMPLATE', 'EXPLOIT', 'OPTIMAL', 'UPDATED_OPTIMAL', 'GTO', 'LAG', 'TRAPPER', 'STATION', 'MANIAC', 'NIT', 'PUSHFOLD', 'V4']
VAR = {'v12': (DeepThoughtV12Bot, {}), 'v14': (DeepThoughtV14Bot, {}), 'v15': (DeepThoughtV15Bot, {}), 'v17': (DeepThoughtV17Bot, {}), 'v18': (DeepThoughtV18Bot, {}), 'v19': (DeepThoughtV19Bot, {}), **EXTRA}
BASE = {'v19': DeepThoughtV19Bot, 'v20': DeepThoughtV20Bot, 'v21': DeepThoughtV21Bot, 'v22': DeepThoughtV22Bot, 'v23': DeepThoughtV23Bot}[os.environ.get('BASE', 'v23')]
for a in sys.argv[5:]:
    if '=' in a:
        name, js = a.split('=', 1); VAR[name] = (BASE, json.loads(js))
BB = 20
WARM = int(os.environ.get('WARM', '0'))
def lineup(field, seed):
    rng = random.Random(seed)
    if field == 'hu_chaos': return ['CHAOS']
    if field == 'hu_choas': return ['CHOAS']
    if field == 'hu_maniac': return ['MANIAC']
    if field.startswith('hu_') and field[3:].upper() in REG: return [field[3:].upper()]
    if field == 'chaos6': return ['CHAOS'] + rng.sample(POOL, 4)
    if field == 'usual6': return rng.sample(POOL, 5)
    if field.startswith('usual') and field[5:].isdigit(): return rng.sample(POOL, int(field[5:]) - 1)
    if field.startswith('strong') and field[6:].isdigit():      # bots that think: other Deep_Thoughts, GTO, v4
        return rng.sample(['V12', 'V17', 'V4', 'GTO', 'UPDATED_OPTIMAL', 'CHAOS'], int(field[6:]) - 1)
    return [POOL[seed % len(POOL)]]
def match(t):
    v, field, seed, hands, depth = t
    cls, ov = VAR[v]
    me = cls(seed=seed, overrides={'USE_ICM': False, **ov})
    seats = [('C', me)] + [(f'{o}#{i}', REG[o](seed * 10 + i)) for i, o in enumerate(lineup(field, seed))]
    tab = Table(seats, random.Random(seed)); n = len(seats); total = 0
    for h in range(1, WARM + 1):           # unscored warm-up: reads build up, as profiles give on Chipzen
        tab.stacks = [depth * BB] * n; tab.finish_order = []
        tab.rng = random.Random(seed * 7919 + 10**7 + h); tab.button = h % n; tab.hand_no = -h
        tab.play_hand(-h, BB // 2, BB)
    for h in range(1, hands + 1):
        tab.stacks = [depth * BB] * n; tab.finish_order = []
        tab.rng = random.Random(seed * 100003 + h); tab.button = h % n; tab.hand_no = h
        tab.play_hand(h, BB // 2, BB)
        total += tab.stacks[0] - depth * BB
    return v, seed, total / BB
if __name__ == '__main__':
    field, N, H, D = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    names = [a.split('=')[0] for a in sys.argv[5:]] or ['v12', 'v14']
    seeds = range(8200001, 8200001 + N)
    r = {}
    with Pool(int(os.environ.get("PROCS", "13"))) as p:
        for v, s, x in p.imap_unordered(match, [(v, field, s, H, D) for s in seeds for v in names], chunksize=1): r[(v, s)] = x
    per = 100 / H; base = names[0]
    out = f'{field:9s} {D:3d} BB  {N} x {H}   {base} {st.mean(r[(base, s)] for s in seeds) * per:+7.1f} bb/100'
    for v in names[1:]:
        diff = [(r[(v, s)] - r[(base, s)]) * per for s in seeds]
        out += f'   {v} {st.mean(diff):+6.2f} ± {st.stdev(diff)/len(diff)**.5:.2f}'
    if field == 'hu_field':
        for v in names[1:]:
            by = {}
            for s in seeds: by.setdefault(POOL[s % len(POOL)], []).append((r[(v, s)] - r[(base, s)]) * per)
            out += f'\n   {v:8s} ' + '  '.join(f'{k} {st.mean(x):+.1f}' for k, x in by.items())
    print(out, flush=True)