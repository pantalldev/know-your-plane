"""Which cabins fly each route between the US and another country, from the government's monthly T-100 records. Used by routes.py.

The records have no flight times or tail numbers, but they do have seats and departures for each airline, route, plane type and month.
Seats divided by departures is the average cabin, and it usually lands right on one of the layouts the airline publishes: United's
787-9s average 257 or 222, and those are its two versions. That works for foreign airlines too, since they all have to report.
"""
import bisect, collections, csv, io, json, zipfile

from common import DATA, DOWNLOADS

AIR = dict(DL='DAL', UA='UAL', AA='AAL', WN='SWA', BA='BAW', FR='RYR', LH='DLH', EK='UAE', SQ='SIA', NH='ANA')
# the records' plane codes; some cover several types, and the seat average picks between them. 699 is labelled XLR but is mostly plain A321s.
CODES = {339: 'A339', 359: 'A359', 612: 'B737', 614: 'B738', 622: 'B752', 623: 'B753', 624: 'B764', 626: 'B763', 627: 'B772 B77L', 634: 'B739', 637: 'B77W B773',
         687: 'A333 A332', 694: 'A320 A20N', 696: 'A332 A333', 698: 'A319', 699: 'A321 A21N', 721: 'A21N', 723: 'BCS1', 724: 'BCS3', 819: 'B744', 821: 'B748', 836: 'A35K',
         837: 'B78X', 838: 'B38M', 839: 'B39M', 871: 'A343', 874: 'A346', 882: 'A388', 887: 'B788', 888: 'B739', 889: 'B789'}
FEW = 4         # flights in a month
CLOSE = 2       # seats: airlines block a seat here and there, so averages run a little under
APART = 10      # seats two versions must differ by before an average between them is read as a mix


def rows():
    z = zipfile.ZipFile(DOWNLOADS / 'abroad-2026.zip')
    for r in csv.DictReader(io.TextIOWrapper(z.open('T_T100I_SEGMENT_ALL_CARRIER.csv'), 'latin-1')):
        n = round(float(r['DEPARTURES_PERFORMED']))
        if r['CLASS'] == 'F' and r['AIRCRAFT_CONFIG'] == '1' and n and float(r['SEATS']):     # scheduled passenger flights
            yield r, n, float(r['SEATS']) / n


def read(drawn, kinds, seats, n):
    """Split n flights averaging this many seats into [(type, layout or '', flights)]. drawn is one airline's [(type, layout, seats)]."""
    fits = [y for y in drawn if y[0] in kinds]
    exact = [y for y in drawn if abs(y[2] - seats) <= .5]
    if fits and min(abs(y[2] - seats) for y in fits) > .15 * seats and len(exact) == 1:
        return [(*exact[0][:2], n)]             # filed under the wrong plane: Lufthansa's 371-seat "A340" is its 747
    if not fits:
        return [('', '', n)]
    near = min(fits, key=lambda y: abs(y[2] - seats))
    same = [y for y in fits if y[0] == near[0]]
    if len(same) == 1:
        return [(*near[:2], n)]
    totals = sorted({y[2] for y in same})
    only = lambda t: next(iter(ids)) if len(ids := {y[1] for y in same if y[2] == t}) == 1 else ''
    gaps = sorted(abs(t - seats) for t in totals)
    if gaps[0] <= CLOSE and (len(gaps) == 1 or gaps[1] >= 2 * gaps[0]):
        return [(near[0], only(near[2]), n)]
    if len(totals) == 2 and totals[0] < seats < totals[1] and totals[1] - totals[0] >= APART:
        more = round(n * (seats - totals[0]) / (totals[1] - totals[0]))
        return [(near[0], only(t), m) for t, m in ((totals[0], n - more), (totals[1], more)) if m]
    return [(near[0], '', n)]


def months():
    """{month: {(airline, from, to): Counter of (type, layout)}}, other airlines, and [city, country] by airport."""
    drawn, by, others, ends, odd = collections.defaultdict(list), collections.defaultdict(lambda: collections.defaultdict(collections.Counter)), collections.defaultdict(collections.Counter), {}, collections.Counter()
    for y in json.loads((DATA / 'layouts.json').read_text(encoding='utf-8'))['all']:
        drawn[y['air']].append((y['type'], y['id'], y.get('total') or sum(n for _, n in y['seats'])))
    for r, n, seats in rows():
        a, b, m, code = r['ORIGIN'], r['DEST'], int(float(r['MONTH'])), int(float(r['AIRCRAFT_TYPE']))
        for x, side in ((a, 'ORIGIN'), (b, 'DEST')):
            ends[x] = [r[side + '_CITY_NAME'].split(',')[0].split('/')[0], r[side + '_COUNTRY']]
        air = AIR.get(r['UNIQUE_CARRIER'])
        if not air:
            others[m][a, b, r['UNIQUE_CARRIER'], r['CARRIER_NAME']] += n
            continue
        if code not in CODES:
            odd[air, code] += n
        for kind, layout, k in read(drawn[air], CODES.get(code, '').split(), seats, n):
            by[m][air, a, b][kind, layout] += k
    if odd:
        print('plane codes not known:', dict(odd))
    return by, others, ends


def test(by, steps):
    """Take each route's most common cabin one month and count how often it flew the next. {airline: [% right, one per step]}"""
    hits = collections.defaultdict(lambda: [0, 0])
    for m in sorted(by)[:-1]:
        for trip, before in by[m].items():
            after, n = by[m + 1].get(trip), sum(before.values())
            top, k = before.most_common(1)[0]
            if after and n >= FEW and top[0]:
                h = hits[trip[0], bisect.bisect(steps, 100 * k / n) - 1]
                h[0] += after[top]
                h[1] += sum(after.values())
    out = {}
    for air in sorted({a for a, _ in hits}):
        got = [hits[air, i] for i in range(len(steps))]
        out[air] = [round(100 * r / n) if n >= 200 else 0 for r, n in got]
        print(air, f'abroad: right {100 * sum(g[0] for g in got) / sum(g[1] for g in got):.0f}% of {sum(g[1] for g in got)};', 'by steadiness', [f'{o}% of {g[1]}' for o, g in zip(out[air], got)])
    return out


def build(steps):
    """The newest month each route was flown, so a winter route still shows up in September's records."""
    by, others, ends = months()
    routes, also, names = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(dict), {}
    done = set()
    for m in sorted(by, reverse=True):
        for (air, a, b), seen in sorted(by[m].items()):
            if (air, a, b) not in done and sum(seen.values()) >= FEW and any(k for k, _ in seen):
                done.add((air, a, b))
                routes[a][b].append([air, m, [[*c, n] for c, n in sorted(seen.items(), key=lambda x: (not x[0][0], -x[1]))]])
    for (a, b, code, name), n in sorted(others[max(others)].items()):
        if n >= FEW:
            also[a][b] = also[a].get(b, []) + [code]
            names[code] = name
    known = sum(n for r in routes.values() for l in r.values() for _, _, c in l for k, y, n in c if y)
    print(len(done), 'airline routes abroad; the version is settled on', f'{100 * known / sum(n for r in routes.values() for l in r.values() for _, _, c in l for *_, n in c):.0f}% of flights')
    return {'month': max(by), 'routes': routes, 'also': also, 'names': names, 'odds': test(by, steps)}, ends
