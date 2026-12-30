"""Which cabin has flown each US route at each time of day, from the newest month of government records. Writes data/routes.json.
Routes to other countries come from abroad.py, which has no times.

Flights by one airline on one route that leave within a few minutes of each other count as the same departure, whatever their
flight number, because airlines renumber flights far more often than they move them.

The odds are a real test, not a guess: odds() builds the same history from every earlier month and checks it against the flights one
to nine months later, because people book months ahead and the records are already two months old.
"""
import bisect, collections, json
from concurrent.futures import ProcessPoolExecutor

import abroad
from common import DATA, MONTHS, flights, tail
from flights import US, layouts

GAP, SPAN = 15, 45      # minutes: a longer gap starts a new departure, and none may stretch past the span
FEW = 4                 # fewer flights than this in a month isn't a pattern
STEPS = (0, 50, 75, 95) # how steady a departure is: the share flown by its most common cabin
WIDE = (0, 25, 50, 75)  # how common that cabin is on the airline's whole route, which matters more the further ahead you look
LEAN = 2000             # an airline's own odds are pulled toward every airline's, as if it had this many more flights like them


def load(month):
    """Rows of (airline, from, to, minutes after midnight, (type, layout) or (type, '', seats) if the airline's plane isn't in layouts.json, flight number), other airlines on each route, city names."""
    of, known, rows, others, cities = layouts(), {}, [], collections.Counter(), {}
    read = lambda n: json.loads((DATA / n).read_text(encoding='utf-8'))
    drawn, tails = {(y['air'], y['type']) for y in read('layouts.json')['all']}, read('tails.json')
    for r in flights(month):
        if r['Cancelled'][:1] != '0':
            continue
        a, b, air = r['Origin'], r['Dest'], US.get(r['Reporting_Airline'])
        cities[a] = r['OriginCityName']
        if not air:
            others[a, b, r['Reporting_Airline']] += 1
        elif r['Tail_Number']:
            t = tail(r['Tail_Number'])
            if (air, t) not in known:
                known[air, t] = of(air, t)
                if (air, known[air, t][0]) not in drawn and t in tails:
                    known[air, t] += (tails[t][0],)
            if known[air, t][0]:
                at = r['CRSDepTime'].zfill(4)
                rows.append((air, a, b, int(at[:2]) % 24 * 60 + int(at[2:]), known[air, t], r['Flight_Number_Reporting_Airline']))
    return rows, others, cities


def departures(rows):
    """{(airline, from, to): [(usual time, flight number, [[type, layout, flights], ...]), ...]}, earliest first."""
    trips, out = collections.defaultdict(list), {}
    for air, a, b, at, cabin, n in rows:
        trips[air, a, b].append((at, cabin, n))
    for trip, l in trips.items():
        l.sort(key=lambda x: x[0])
        groups = [[l[0]]]
        for x in l[1:]:
            g = groups[-1]
            groups.append([x]) if x[0] - g[-1][0] > GAP or x[0] - g[0][0] > SPAN else g.append(x)
        kept = [g for g in groups if len(g) >= FEW]
        if kept:
            top = lambda g, i: collections.Counter(x[i] for x in g).most_common(1)[0][0]
            out[trip] = [(top(g, 0), top(g, 2), [[*c[:2], n, *c[2:]] for c, n in collections.Counter(x[1] for x in g).most_common()]) for g in kept]
    return out


def lookup(rows):
    """{(airline, from, to): [(usual time, most common cabin, step of STEPS, step of WIDE), ...]}"""
    out, name = {}, lambda x: (*x[:2], *x[3:])
    for trip, l in departures(rows).items():
        route = collections.Counter()
        for _, _, mix in l:
            for x in mix:
                route[name(x)] += x[2]
        step = lambda steps, share: bisect.bisect(steps, 100 * share + 1e-6) - 1
        out[trip] = [(at, name(mix[0]), step(STEPS, mix[0][2] / sum(x[2] for x in mix)), step(WIDE, route[name(mix[0])] / route.total())) for at, _, mix in l]
    return out


def score(past, after):
    """{(airline, step, wide step): [flights whose cabin was right, flights]}, and flights with no history within an hour."""
    hits, missed = collections.defaultdict(lambda: [0, 0]), collections.Counter()
    for (air, a, b, at, cabin), n in after.items():
        l = past.get((air, a, b))
        near = l and min(l, key=lambda d: abs(d[0] - at))
        if not near or abs(near[0] - at) > 60:
            missed[air] += n
            continue
        h = hits[(air, *near[2:])]
        h[0] += n * (near[1] == cabin)
        h[1] += n
    return dict(hits), missed


def month(m):
    """One month's history, its flights counted by route, time and cabin, and what main needs from the newest."""
    rows, others, cities = load(m)
    return lookup(rows), collections.Counter(r[:5] for r in rows), (rows, others, cities) if m == MONTHS[-1] else None


def table(scores):
    """{airline: [[% right for each step of WIDE] for each step of STEPS]}, from several months' scores."""
    hits = collections.defaultdict(lambda: [0, 0])
    for one in scores:
        for (air, i, j), (r, n) in one.items():
            for k in (air, i, j), ('', i, j), ('', i, ''), (air,):
                hits[k][0] += r
                hits[k][1] += n
    whole = lambda i, j: hits['', i, j] if hits['', i, j][1] >= 200 else hits['', i, '']
    rate = lambda air, i, j: (hits[air, i, j][0] + LEAN * whole(i, j)[0] / whole(i, j)[1]) / (hits[air, i, j][1] + LEAN)
    cells = range(len(STEPS)), range(len(WIDE))
    return {air: [[round(100 * rate(air, i, j)) for j in cells[1]] for i in cells[0]] for air in dict.fromkeys(US.values())}


def odds(months):
    """{airline: [table, ...]}, one per month between the records and the flight. Also prints how the odds from earlier months held up in the newest."""
    pairs = {(a, b): score(months[a][0], months[b][1]) for a in MONTHS for b in MONTHS if a < b}
    out, new = collections.defaultdict(list), MONTHS[-1]
    for gap in range(1, len(MONTHS)):
        for air, t in table(got for (a, b), (got, _) in pairs.items() if b - a == gap).items():
            out[air].append(t)
        got, missed = pairs[new - gap, new]
        whole = lambda air: [sum(h[i] for k, h in got.items() if air in ('', k[0])) for i in (0, 1)]
        right, n = whole('')
        print(f'{gap} ahead: right {100 * right / n:.1f}%, no history for {100 * missed.total() / (n + missed.total()):.0f}%;',
              ', '.join(f'{air} {100 * r / m:.0f}%' for air in out for r, m in [whole(air)]))
        if gap < len(MONTHS) - 1:
            said, bins = table(g for (a, b), (g, _) in pairs.items() if b - a == gap and b != new), collections.defaultdict(lambda: [0, 0, 0])
            for (air, i, j), (r, m) in got.items():
                for x, v in zip(range(3), (r, m, m * said[air][i][j])):
                    bins[said[air][i][j] // 20][x] += v
            print('   said and happened:', ', '.join(f'{v[2] / v[1]:.0f}% {100 * v[0] / v[1]:.0f}%' for _, v in sorted(bins.items())))
    return out


def main():
    with ProcessPoolExecutor(3) as ex:
        months = dict(zip(MONTHS, ex.map(month, MONTHS)))
    rows, others, cities = months[MONTHS[-1]][2]
    routes, also = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(dict)
    for (air, a, b), l in sorted(departures(rows).items()):
        routes[a][b] += [[air, *d] for d in l]
    for (a, b, air), n in sorted(others.items()):
        if n >= FEW:
            also[a][b] = also[a].get(b, []) + [air]
    towns = {c: (n.split(',')[0].split('/')[0], n[-2:]) for c, n in cities.items()}      # Charleston is in South Carolina and West Virginia
    states = collections.defaultdict(set)
    for town, state in towns.values():
        states[town].add(state)
    cities = {c: f'{town}, {state}' if len(states[town]) > 1 else town for c, (town, state) in towns.items()}
    away, ends = abroad.build(STEPS)
    lands = {c: l for c, (_, l) in sorted(ends.items()) if l != 'US'}
    home = set(states)      # San Jose is in California and Costa Rica
    cities = {**{c: f'{n}, {l}' if n in home and l != 'US' else n for c, (n, l) in ends.items()}, **cities}
    out = {'month': f'2026-{MONTHS[-1]:02}', 'steps': STEPS, 'wide': WIDE, 'odds': odds(months), 'cities': dict(sorted(cities.items())), 'routes': routes, 'also': also, 'lands': lands, 'abroad': away}
    s = json.dumps(out, separators=(',', ':'), ensure_ascii=False)
    (DATA / 'routes.json').write_text(s, encoding='utf-8')
    print(sum(len(b) for b in routes.values()), 'routes,', sum(len(l) for b in routes.values() for l in b.values()), 'departures,', len(s) // 1024, 'KB')


if __name__ == '__main__':
    main()
