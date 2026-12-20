import json, sys
from collections import defaultdict

D = json.load(open(sys.argv[1]))
D.sort(key=lambda s: int(s['season']))

def clean(n): return (n or '').replace('\u00b4', "'").strip()

# owners keyed by user_id; canonical name = latest season team name
owners = {}
for s in D:
    for u in s['users']:
        o = owners.setdefault(u['user_id'], {'id': u['user_id'], 'handle': u['display_name'], 'names': []})
        nm = clean(u['metadata'].get('team_name')) or u['display_name']
        o['handle'] = u['display_name']
        if not o['names'] or o['names'][-1]['name'] != nm:
            o['names'].append({'name': nm, 'from': int(s['season'])})
        o['names'][-1]['to'] = int(s['season'])
        o['name'] = nm
oids = sorted(owners, key=lambda k: owners[k]['name'].lower())
oix = {k: i for i, k in enumerate(oids)}

seasons = []
games = []  # completed games
weekly = defaultdict(list)  # (season,week) -> [(owner, pts)] regular season

PLACE_W = {1: (1, 2), 3: (3, 4), 5: (5, 6)}
PLACE_L = {1: (12, 11), 3: (10, 9), 5: (8, 7)}

for s in D:
    yr = int(s['season']); st = s['settings']
    pws = st['playoff_week_start']; last = min(st.get('last_scored_leg', 17), 17)
    r2o = {r['roster_id']: oix[r['owner_id']] for r in s['rosters']}
    teams = {}
    for r in s['rosters']:
        x = r['settings']
        teams[r2o[r['roster_id']]] = dict(o=r2o[r['roster_id']], w=x['wins'], l=x['losses'], t=x.get('ties', 0),
            pf=round(x['fpts'] + x.get('fpts_decimal', 0) / 100, 2), pa=round(x['fpts_against'] + x.get('fpts_against_decimal', 0) / 100, 2),
            name=next(clean(u['metadata'].get('team_name')) or u['display_name'] for u in s['users'] if u['user_id'] == r['owner_id']))
    # bracket lookup: week -> frozenset(pair) -> (bracket, p, m)
    blook = {}
    for bname, br in (('w', s['winners_bracket']), ('l', s['losers_bracket'])):
        for g in br:
            if g.get('t1') and g.get('t2'):
                blook[(pws + g['r'] - 1, frozenset((g['t1'], g['t2'])))] = (bname, g.get('p'), g['r'])
    for wk in range(1, last + 1):
        ms = s['matchups'].get(str(wk), [])
        by = defaultdict(list)
        for m in ms:
            if m['matchup_id'] is not None: by[m['matchup_id']].append(m)
        for mid, pair in by.items():
            if len(pair) != 2: continue
            a, b = pair
            if wk < pws:
                kind = 'reg'
            else:
                bi = blook.get((wk, frozenset((a['roster_id'], b['roster_id']))))
                if not bi: continue
                if bi[0] == 'w':
                    kind = 'final' if bi[1] == 1 else ('po' if bi[1] is None else 'place')
                else:
                    continue  # toilet bowl: left out of records and head-to-head
            games.append(dict(s=yr, wk=wk, a=r2o[a['roster_id']], ap=a['points'], b=r2o[b['roster_id']], bp=b['points'], k=kind))
        if wk < pws:
            for m in ms:
                weekly[(yr, wk)].append((r2o[m['roster_id']], m['points']))
    # seeds: wins desc, pf desc
    order = sorted(teams.values(), key=lambda t: (-t['w'], -t['pf']))
    for i, t in enumerate(order): t['seed'] = i + 1
    # final places
    done = any(g.get('p') == 1 and g.get('w') for g in s['winners_bracket'])
    if done:
        for g in s['winners_bracket']:
            if g.get('p') in PLACE_W and g.get('w'):
                teams[r2o[g['w']]]['place'] = PLACE_W[g['p']][0]; teams[r2o[g['l']]]['place'] = PLACE_W[g['p']][1]
        for g in s['losers_bracket']:
            if g.get('p') in PLACE_L and g.get('w'):
                teams[r2o[g['w']]]['place'] = PLACE_L[g['p']][0]; teams[r2o[g['l']]]['place'] = PLACE_L[g['p']][1]
    playoff = set()
    for g in s['winners_bracket']:
        for k in ('t1', 't2'):
            if g.get(k): playoff.add(r2o[g[k]])
    for o in playoff: teams[o]['po'] = 1
    # all-play
    for o in teams: teams[o].update(apw=0, apl=0, xw=0.0, hi=0, lo=0)
    for wk in range(1, pws):
        sc = weekly.get((yr, wk), [])
        if not sc: continue
        mx = max(p for _, p in sc); mn = min(p for _, p in sc)
        for o, p in sc:
            w = sum(1 for o2, p2 in sc if o2 != o and p > p2); l = sum(1 for o2, p2 in sc if o2 != o and p < p2)
            t = teams[o]; t['apw'] += w; t['apl'] += l; t['xw'] += w / (len(sc) - 1)
            if p == mx: t['hi'] += 1
            if p == mn: t['lo'] += 1
    for t in teams.values():
        t['xw'] = round(t['xw'], 2); t['luck'] = round(t['w'] - t['xw'], 2)
    final = None
    for g in games:
        if g['s'] == yr and g['k'] == 'final':
            final = g
    seasons.append(dict(y=yr, done=done, teams=sorted(teams.values(), key=lambda t: t.get('place', 99) if done else t['seed']), final=final))

# all-time per owner
at = {i: dict(o=i, w=0, l=0, pf=0, pa=0, titles=0, finals=0, po=0, places=[], apw=0, apl=0, xw=0, luck=0, hi=0, lo=0,
              pw=0, pl=0, best=None, worst=None, seasons=0) for i in range(len(oids))}
for s in seasons:
    for t in s['teams']:
        a = at[t['o']]
        for k in ('w', 'l', 'pf', 'pa', 'apw', 'apl', 'xw', 'luck', 'hi', 'lo'): a[k] += t[k]
        a['po'] += t.get('po', 0); a['seasons'] += 1
        if 'place' in t:
            a['places'].append(t['place'])
            if t['place'] == 1: a['titles'] += 1
            if t['place'] <= 2: a['finals'] += 1
for g in games:
    if g['k'] in ('po', 'final', 'place'):
        for x, xp, yp in ((g['a'], g['ap'], g['bp']), (g['b'], g['bp'], g['ap'])):
            if xp > yp: at[x]['pw'] += 1
            elif xp < yp: at[x]['pl'] += 1
for a in at.values():
    a['pf'] = round(a['pf'], 2); a['pa'] = round(a['pa'], 2); a['xw'] = round(a['xw'], 2); a['luck'] = round(a['luck'], 2)
    a['avgPlace'] = round(sum(a['places']) / len(a['places']), 2) if a['places'] else None

# per-team game lists (all completed games), best/worst week
team_games = defaultdict(list)
for g in games:
    team_games[g['a']].append((g['s'], g['wk'], g['ap'], g['b'], g['bp'], g['k']))
    team_games[g['b']].append((g['s'], g['wk'], g['bp'], g['a'], g['ap'], g['k']))

# head to head (all completed games)
h2h = [[[0, 0] for _ in oids] for _ in oids]
for g in games:
    if g['ap'] > g['bp']: h2h[g['a']][g['b']][0] += 1; h2h[g['b']][g['a']][1] += 1
    elif g['ap'] < g['bp']: h2h[g['a']][g['b']][1] += 1; h2h[g['b']][g['a']][0] += 1

# records
def gl(g, flip=False):
    if flip: return dict(s=g['s'], wk=g['wk'], a=g['b'], ap=g['bp'], b=g['a'], bp=g['ap'], k=g['k'])
    return dict(g)
allteam = []
for g in games:
    allteam.append((g['ap'], g, False)); allteam.append((g['bp'], g, True))
rec = {}
x = max(allteam, key=lambda z: z[0]); rec['high'] = gl(x[1], x[2])
x = min(allteam, key=lambda z: z[0]); rec['low'] = gl(x[1], x[2])
win = lambda g: (g, False) if g['ap'] > g['bp'] else (g, True)
x = max(games, key=lambda g: abs(g['ap'] - g['bp'])); rec['blowout'] = gl(*win(x))
x = min((g for g in games if g['ap'] != g['bp']), key=lambda g: abs(g['ap'] - g['bp'])); rec['close'] = gl(*win(x))
x = max(games, key=lambda g: g['ap'] + g['bp']); rec['combined'] = gl(*win(x))
x = min(games, key=lambda g: g['ap'] + g['bp']); rec['combinedLow'] = gl(*win(x))
losers = [(min(g['ap'], g['bp']), g) for g in games if g['ap'] != g['bp']]
x = max(losers, key=lambda z: z[0]); rec['bestLoss'] = gl(*win(x[1]))
winners = [(max(g['ap'], g['bp']), g) for g in games if g['ap'] != g['bp']]
x = min(winners, key=lambda z: z[0]); rec['worstWin'] = gl(*win(x[1]))
# top-10 weekly scores
top10 = sorted(allteam, key=lambda z: -z[0])[:10]
bottom10 = sorted(allteam, key=lambda z: z[0])[:10]
rec['top10'] = [gl(z[1], z[2]) for z in top10]
rec['bottom10'] = [gl(z[1], z[2]) for z in bottom10]
# season records
srows = [(s['y'], t) for s in seasons for t in s['teams']]
rec['seasonPF'] = sorted([dict(s=y, o=t['o'], v=t['pf'], w=t['w'], l=t['l']) for y, t in srows], key=lambda r: -r['v'])[:5]
rec['seasonPFlow'] = sorted([dict(s=y, o=t['o'], v=t['pf'], w=t['w'], l=t['l']) for y, t in srows], key=lambda r: r['v'])[:5]
rec['luckiest'] = sorted([dict(s=y, o=t['o'], v=t['luck'], w=t['w'], l=t['l'], xw=t['xw']) for y, t in srows], key=lambda r: -r['v'])[:5]
rec['unluckiest'] = sorted([dict(s=y, o=t['o'], v=t['luck'], w=t['w'], l=t['l'], xw=t['xw']) for y, t in srows], key=lambda r: r['v'])[:5]

# streaks (regular season, chronological across seasons)
streak = {}
for o in range(len(oids)):
    seq = sorted([(s, wk, 1 if p > op else (0 if p < op else None)) for (s, wk, p, opp, op, k) in team_games[o] if k == 'reg'])
    bw = bl = cw = cl = 0; bwe = ble = None; cws = cls = None
    for s, wk, r in seq:
        if r == 1:
            cw += 1; cl = 0
            if cw == 1: cws = (s, wk)
            if cw > bw: bw = cw; bwe = (cws, (s, wk))
        elif r == 0:
            cl += 1; cw = 0
            if cl == 1: cls = (s, wk)
            if cl > bl: bl = cl; ble = (cls, (s, wk))
    streak[o] = dict(w=bw, we=bwe, l=bl, le=ble)
bw = max(streak.items(), key=lambda kv: kv[1]['w']); bl = max(streak.items(), key=lambda kv: kv[1]['l'])
rec['winStreak'] = dict(o=bw[0], n=bw[1]['w'], span=bw[1]['we'])
rec['loseStreak'] = dict(o=bl[0], n=bl[1]['l'], span=bl[1]['le'])

# per-team extras
cards = {}
for o in range(len(oids)):
    tg = team_games[o]
    best = max(tg, key=lambda z: z[2]); worst = min(tg, key=lambda z: z[2])
    opp = []
    for j in range(len(oids)):
        if j == o: continue
        w, l = h2h[o][j]
        if w + l: opp.append((j, w, l))
    nem = sorted(opp, key=lambda z: (z[1] - z[2], -z[2]))[0]
    vic = sorted(opp, key=lambda z: (-(z[1] - z[2]), -z[1]))[0]
    cards[o] = dict(best=dict(s=best[0], wk=best[1], p=best[2], opp=best[3], op=best[4], k=best[5]),
                    worst=dict(s=worst[0], wk=worst[1], p=worst[2], opp=worst[3], op=worst[4], k=worst[5]),
                    nemesis=dict(o=nem[0], w=nem[1], l=nem[2]), victim=dict(o=vic[0], w=vic[1], l=vic[2]),
                    streak=streak[o])

# weekly scoring for a distribution/trend: per season per owner list of reg scores
wscores = {}
for (y, wk), sc in weekly.items():
    for o, p in sc:
        wscores.setdefault(str(y), {}).setdefault(o, [None] * 14)[wk - 1] = p
lg_avg = {str(y): round(sum(p for (yy, wk), sc in weekly.items() if yy == y for _, p in sc) / sum(len(sc) for (yy, wk), sc in weekly.items() if yy == y), 2) for y in sorted({k[0] for k in weekly})}

out = dict(owners=[dict(i=oix[k], handle=owners[k]['handle'], name=owners[k]['name'], names=owners[k]['names']) for k in oids],
           seasons=seasons, alltime=list(at.values()), h2h=h2h, rec=rec, cards=cards, weekly=wscores, lgavg=lg_avg,
           games=len([g for g in games]), reggames=len([g for g in games if g['k'] == 'reg']))
json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'))

# report
N = lambda i: owners[oids[i]]['name']
for s in seasons:
    print(s['y'], 'done' if s['done'] else 'IN PROGRESS', [(t.get('place', '-'), t['seed'], N(t['o']), f"{t['w']}-{t['l']}", t['pf'], t['luck']) for t in s['teams']][:3])
    if s['final']: f = s['final']; print('  final', N(f['a']), f['ap'], N(f['b']), f['bp'])
print()
for a in sorted(at.values(), key=lambda a: (-a['titles'], a['avgPlace'] or 99)):
    print(f"{N(a['o']):28} {a['w']}-{a['l']} pf {a['pf']:.2f} titles {a['titles']} finals {a['finals']} po {a['po']} avg {a['avgPlace']} places {a['places']} ap {a['apw']}-{a['apl']} luck {a['luck']:+.2f} hi {a['hi']} lo {a['lo']} pow {a['pw']}-{a['pl']}")
print()
for k in ('high', 'low', 'blowout', 'close', 'combined', 'combinedLow', 'bestLoss', 'worstWin'):
    g = rec[k]; print(k, g['s'], g['wk'], g['k'], N(g['a']), g['ap'], 'vs', N(g['b']), g['bp'])
print('winStreak', N(rec['winStreak']['o']), rec['winStreak']['n'], rec['winStreak']['span'])
print('loseStreak', N(rec['loseStreak']['o']), rec['loseStreak']['n'], rec['loseStreak']['span'])
for k in ('seasonPF', 'seasonPFlow', 'luckiest', 'unluckiest'):
    print(k, [(r['s'], N(r['o']), r['v']) for r in rec[k][:3]])
print('games', out['games'], 'reg', out['reggames'], 'lgavg', lg_avg)
for o in range(len(oids)):
    c = cards[o]; print(N(o), 'nem', N(c['nemesis']['o']), c['nemesis']['w'], c['nemesis']['l'], 'vic', N(c['victim']['o']), c['victim']['w'], c['victim']['l'], 'names', [n['name'] for n in owners[oids[o]]['names']])
