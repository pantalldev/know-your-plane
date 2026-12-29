"""Which cabin has flown each US route at each time of day, from the newest month of government records. Writes data/routes.json.
Routes to other countries come from abroad.py, which has no times.

Flights by one airline on one route that leave within a few minutes of each other count as the same departure, whatever their
flight number, because airlines renumber flights far more often than they move them.

ODDS is a real test, not a guess: it builds the same history from the month before, then checks it against every flight in the newest.
"""
import bisect, collections, json
from concurrent.futures import ProcessPoolExecutor

import abroad
from common import DATA, MONTHS, flights, tail
from flights import US, layouts

GAP, SPAN = 15, 45      # minutes: a longer gap starts a new departure, and none may stretch past the span
FEW = 4                 # fewer flights than this in a month isn't a pattern
STEPS = (0, 50, 75, 95) # how steady a departure is: the share flown by its most common cabin


def load(month):
    """Rows of (airline, from, to, minutes after midnight, (type, layout) or (type, '', seats) if the airline's plane isn't in layouts.json, flight number), other airlines on each route, city names."""
    of, known, rows, others, cities = layouts(), {}, [], collections.Counter(), {}
    read = lambda n: json.loads((DATA / n).read_text(encoding='utf-8'))
    drawn, tails = {(y['air'], y['type']) for y in read('layouts.json')['all']}, read('tails.json')
    for r in flights(month):
        if r['Cancelled'][:1] != '0':
            continue
        a, b, air = r['Origin'], r['Dest'], US.get(r['Reporting_Airline'])
        cities[a] = r['OriginCityName'].split(',')[0].split('/')[0]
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


def test(before, after):
    """{airline: [% of flights whose cabin was right, one per step]}, plus the overall share and how many flights were covered."""
    past, hits, missed = departures(before), collections.defaultdict(lambda: [0, 0]), collections.Counter()
    for air, a, b, at, cabin, _ in after:
        l = past.get((air, a, b))
        near = l and min(l, key=lambda d: abs(d[0] - at))
        if not near or abs(near[0] - at) > 60:
            missed[air] += 1
            continue
        share = 100 * near[2][0][2] / sum(x[2] for x in near[2])
        h = hits[air, bisect.bisect(STEPS, share) - 1]
        h[0] += (*near[2][0][:2], *near[2][0][3:]) == cabin
        h[1] += 1
    out = {}
    for air in dict.fromkeys(US.values()):
        got = [hits[air, i] for i in range(len(STEPS))]
        right, n = sum(g[0] for g in got), sum(g[1] for g in got)
        out[air] = [round(100 * r / m) if m >= 200 else 0 for r, m in got]
        print(air, f'right {100 * right / n:.0f}% of {n}, no history for {missed[air]};', 'by steadiness', [f'{o}% of {g[1]}' for o, g in zip(out[air], got)])
    return out


def main():
    with ProcessPoolExecutor(2) as ex:
        (before, _, _), (rows, others, cities) = ex.map(load, MONTHS[-2:])
    routes, also = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(dict)
    for (air, a, b), l in sorted(departures(rows).items()):
        routes[a][b] += [[air, *d] for d in l]
    for (a, b, air), n in sorted(others.items()):
        if n >= FEW:
            also[a][b] = also[a].get(b, []) + [air]
    away, ends = abroad.build(STEPS)
    lands = {c: l for c, (_, l) in sorted(ends.items()) if l != 'US'}
    home = set(cities.values())      # San Jose is in California and Costa Rica
    cities = {**{c: f'{n}, {l}' if n in home and l != 'US' else n for c, (n, l) in ends.items()}, **cities}
    out = {'month': f'2026-{MONTHS[-1]:02}', 'steps': STEPS, 'odds': test(before, rows), 'cities': dict(sorted(cities.items())), 'routes': routes, 'also': also, 'lands': lands, 'abroad': away}
    s = json.dumps(out, separators=(',', ':'), ensure_ascii=False)
    (DATA / 'routes.json').write_text(s, encoding='utf-8')
    print(sum(len(b) for b in routes.values()), 'routes,', sum(len(l) for b in routes.values() for l in b.values()), 'departures,', len(s) // 1024, 'KB')


if __name__ == '__main__':
    main()
