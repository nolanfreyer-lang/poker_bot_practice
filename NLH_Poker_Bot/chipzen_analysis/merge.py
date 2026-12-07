# Build full replays from the public replays plus the hole cards read from the signed-in page.
# usage: merge.py cards_chunk*.json
import json, sys, re
R = '/Users/nolanfreyer/Poker_Bot/NLH_Poker_Bot/chipzen_replays/'
cards = {}
for f in sys.argv[1:]:
    cards.update(json.load(open(f)))
n = 0
for mid, hands in cards.items():
    d = json.load(open(R + mid + '.json'))
    for h in d['hands']:
        s = hands.get(str(h['hand_number']), '')
        hc = {}
        for part in filter(None, s.split(',')):
            seat, c = part.split('=')
            hc[seat] = re.findall(r'..', c)
        h['hole_cards'] = hc; h['hole_cards_hidden'] = False
    json.dump(d, open(R + 'full/' + mid + '.json', 'w')); n += 1
print(n, 'full replays written')
