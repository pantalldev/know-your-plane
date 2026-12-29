"""Which plane usually flies each US flight number, from the newest two weeks of government records. Writes data/flights.json.

A layout is named only where the plane's tail number settles it: the airlines in COUNTED by seat count, Delta's 737-900ERs by
versions.json, and the few in ONLY. Otherwise only the plane type is kept.
"""
import collections, json

from common import DATA, MONTHS, aircraft, flights, tail

# Envoy and PSA only fly for American. SkyWest and Republic fly for several airlines, and these records don't say which.
US = {'DL': 'DAL', 'UA': 'UAL', 'AA': 'AAL', 'WN': 'SWA', 'AS': 'ASA', 'B6': 'JBU', 'F9': 'FFT', 'G4': 'AAY', 'MQ': 'AAL', 'OH': 'AAL', 'OO': 'SKW', 'YX': 'RPA'}
COUNTED = ('DAL', 'AAL', 'JBU', 'FFT', 'AAY')      # the government's seat counts match what these airlines publish
DAYS = 14
# Seat counts that don't equal a published layout but still leave only one it can be. Delta's six 148-seat A321neos aren't the 194-seat
# version, and it publishes one other. United's 220s all joined before 2026, before its XLR and Coastliner. Its 267-seat 777s are the
# long-haul ones: at home they only fly between big hubs, while the 291s fly to Hawaii.
ONLY = {('DAL', 'A21N', 148): '3NE44', ('UAL', 'A21N', 220): 'UAL-A21N-1', ('UAL', 'B772', 267): 'UAL-B772-2'}


def layouts():
    """A function from (airline, tail) to (type code, layout id or '')."""
    read = lambda n: json.loads((DATA / n).read_text(encoding='utf-8'))
    kinds, tails, versions, drawn = aircraft(), read('tails.json'), read('versions.json'), collections.defaultdict(list)
    for y in read('layouts.json')['all']:
        drawn[y['air'], y['type']].append((y['id'], y.get('total') or sum(n for _, n in y['seats'])))

    def of(air, t):
        kind = kinds.get(t, ('', ''))[0]
        if t in versions:
            return kind, versions[t]['now']
        if (air, kind, tails.get(t, (0,))[0]) in ONLY:
            return kind, ONLY[air, kind, tails[t][0]]
        fits = drawn[air, kind] if len(drawn[air, kind]) == 1 else [y for y in drawn[air, kind] if air in COUNTED and y[1] == tails.get(t, (0,))[0]]
        return kind, fits[0][0] if len(fits) == 1 else ''
    return of


def main():
    rows, cities = [], {}
    for r in flights(MONTHS[-1]):
        if r['Reporting_Airline'] in US and r['Tail_Number'] and r['Cancelled'][:1] == '0':
            rows.append((r['FlightDate'][:10], US[r['Reporting_Airline']], r['Flight_Number_Reporting_Airline'], r['Origin'], r['Dest'], tail(r['Tail_Number'])))
            cities[r['Origin']] = r['OriginCityName'].split(',')[0].split('/')[0]
    days = sorted({r[0] for r in rows})[-DAYS:]
    of, flown = layouts(), collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for day, air, n, a, b, t in rows:
        kind, layout = of(air, t)
        if day >= days[0] and kind:
            flown[air + n][a, b][kind, layout] += 1
    out = {f: sorted(([a, b, [[k, y, c] for (k, y), c in seen.most_common()]] for (a, b), seen in legs.items()), key=lambda l: -sum(x[2] for x in l[2])) for f, legs in sorted(flown.items())}
    s = json.dumps({'from': days[0], 'to': days[-1], 'cities': dict(sorted(cities.items())), 'flights': out}, separators=(',', ':'), ensure_ascii=False)
    (DATA / 'flights.json').write_text(s, encoding='utf-8')
    print(len(out), 'flight numbers,', sum(map(len, out.values())), 'trips,', days[0], 'to', days[-1], len(s) // 1024, 'KB')


if __name__ == '__main__':
    main()
