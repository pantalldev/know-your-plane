"""Which cabins fly each route between the US and another country, from the government's monthly T-100 records. Used by routes.py.

The records have no flight times or tail numbers, but they do have seats and departures for each airline, route, plane type and month.
Seats divided by departures is the average cabin, and it usually lands right on one of the layouts the airline publishes: United's
787-9s average 257 or 222, and those are its two versions. That works for foreign airlines too, since they all have to report.
"""
import bisect, collections, csv, io, json, zipfile

from common import DATA, DOWNLOADS
from flights import COUNTED
from names import filed

AIR = filed()
# the records' plane codes; some cover several types, and the seat average picks between them. 699 is labelled XLR but is mostly plain A321s.
CODES = {339: 'A339', 359: 'A359', 612: 'B737', 614: 'B738', 622: 'B752', 623: 'B753', 624: 'B764', 626: 'B763', 627: 'B772 B77L', 634: 'B739', 637: 'B77W B773',
         687: 'A333 A332', 694: 'A320 A20N', 696: 'A332 A333', 698: 'A319', 699: 'A321 A21N', 721: 'A21N', 723: 'BCS1', 724: 'BCS3', 819: 'B744', 821: 'B748', 836: 'A35K',
         837: 'B78X', 838: 'B38M', 839: 'B39M', 871: 'A343', 874: 'A346', 882: 'A388', 887: 'B788', 888: 'B739', 889: 'B789',
         335: 'A35K', 482: 'DH8D', 530: 'CRJ7', 629: 'CRJ2', 631: 'CRJ7', 638: 'CRJ9', 657: 'CRJ7', 673: 'E75L', 675: 'E145', 677: 'E170', 678: 'E190', 722: 'A20N', 748: 'E195 E295', 824: 'A339'}
MIXED = {687: 'A330', 696: 'A330'}      # what to call the plane when its code covers two types and nothing settles which
WRONG = {('AIC', 626): 'B77W', ('AIC', 836): 'A359'}      # Air India files its 777s, 328 to 346 seats, as 767s, and its 316-seat A350-900s as A350-1000s
# TAP files its long-range A321neos as A330-900s: the averages bunch at 163 to 168 seats and at 285 to 298, and a route with both lands in between
PAIR = {('TAP', 824): (('A21N', 168), ('A339', 298))}
FEW = 4         # flights in a month
CLOSE = 2       # seats: airlines block a seat here and there, so averages run a little under
OFF = .04       # where an airline's list may be incomplete, an only version this much bigger or smaller than the average isn't the one that flew
LEAN = 2000     # an airline's own odds are pulled toward every airline's, as if it had this many more flights like them
APART = 10      # seats two versions must differ by before an average between them is read as a mix


def rows():
    z = zipfile.ZipFile(DOWNLOADS / 'abroad-2026.zip')
    for r in csv.DictReader(io.TextIOWrapper(z.open('T_T100I_SEGMENT_ALL_CARRIER.csv'), 'latin-1')):
        n = round(float(r['DEPARTURES_PERFORMED']))
        if r['CLASS'] == 'F' and r['AIRCRAFT_CONFIG'] == '1' and n and float(r['SEATS']):     # scheduled passenger flights
            yield r, n, float(r['SEATS']) / n


def read(drawn, kinds, seats, n, usual=(0, 999), name=''):
    """Split n flights averaging this many seats into [(type, layout or '', flights)]. drawn is one airline's [(type, layout, seats, list may be incomplete)],
    usual the fewest and most seats any airline here has on that kind of plane, and name what to call it if no layout fits."""
    fits = [y for y in drawn if y[0] in kinds]
    exact = [y for y in drawn if abs(y[2] - seats) <= .5]
    odd = min(abs(y[2] - seats) for y in fits) > .15 * seats if fits else not .9 * usual[0] < seats < 1.1 * usual[1]
    if odd and not fits and len(exact) != 1 and len(same := {y[0] for y in drawn if abs(y[2] - seats) <= .09 * seats}) == 1:
        return [(*same, '', n)]                 # Aer Lingus's A321neos, filed as A330s with some seats blocked
    if odd and len(exact) == 1:
        return [(*exact[0][:2], n)]             # filed under the wrong plane: Lufthansa's 371-seat "A340" is its 747
    if not fits:
        return [(name or ''.join(kinds[:1]), '', n)]
    near = min(fits, key=lambda y: abs(y[2] - seats))
    same = [y for y in fits if y[0] == near[0]]
    if len(same) == 1:
        return [(*near[:2], n) if not near[3:] or not near[3] or abs(near[2] - seats) <= OFF * seats else (name or near[0], '', n)]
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
    """{month: {(airline, from, to): Counter of (type, layout)}}, other airlines, [city, country] by airport, and seats where no layout fits."""
    drawn, sizes, size, sure, by, others, ends, odd = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(collections.Counter), {}, collections.defaultdict(lambda: collections.defaultdict(collections.Counter)), collections.defaultdict(collections.Counter), {}, collections.Counter()
    for y in json.loads((DATA / 'layouts.json').read_text(encoding='utf-8'))['all']:
        n = y.get('total') or sum(n for _, n in y['seats'])
        drawn[y['air']].append((y['type'], y['id'], n, 'via' in y))
        sizes[y['type']].append(n)
        if y.get('via') and y['air'] not in COUNTED:
            sure[y['id']] = n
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
        kinds = (WRONG.get((air, code)) or CODES.get(code, '')).split()
        known = [s for k in kinds for s in sizes[k]]
        usual = (min(known), max(known)) if known else (20, 999)
        if (air, code) in PAIR:
            (one, low), (two, high) = PAIR[air, code]
            k = min(n, max(0, round(n * (seats - low) / (high - low))))
            for kind, total, x in (one, low, n - k), (two, high, k):
                if x:
                    by[m][air, a, b][kind, ''] += x
                    size[m, air, a, b, kind].update(seats=total * x, flights=x)
            continue
        for kind, layout, k in read(drawn[air], kinds, seats, n, usual, MIXED.get(code, '')):
            by[m][air, a, b][kind, layout] += k
            if not layout and .8 * usual[0] < seats < 1.2 * usual[1]:      # Arajet's records say its 737s have 3 seats
                size[m, air, a, b, kind].update(seats=seats * k, flights=k)
        for _, y, total, _ in drawn[air]:
            if abs(total - seats) <= CLOSE:
                sure.pop(y, 0)
    if odd:
        print('plane codes not known:', dict(odd))
    assert not sure, f'no airline record has this many seats: {sure}'
    return by, others, ends, size


def test(by, steps):
    """Take each route's most common cabin and count how often it flew 1, 2, 3... months later.
    {airline: [[% right at each step], ...]}, one entry per month between."""
    out = collections.defaultdict(list)
    airs = sorted({t[0] for m in by for t in by[m]})
    for gap in range(1, max(by) - min(by) + 1):
        hits = collections.defaultdict(lambda: [0, 0])
        for m in by:
            for trip, before in by[m].items() if m + gap in by else ():
                after, n = by[m + gap].get(trip), sum(before.values())
                top, k = before.most_common(1)[0]
                if after and n >= FEW and top[0]:
                    h = hits[trip[0], bisect.bisect(steps, 100 * k / n) - 1]
                    h[0] += after[top]
                    h[1] += sum(after.values())
        every = [[sum(hits[air, i][j] for air in airs) for j in (0, 1)] for i in range(len(steps))]
        for air in airs:
            got = [hits[air, i] for i in range(len(steps))]
            out[air].append([round(100 * (r + LEAN * every[i][0] / every[i][1]) / (n + LEAN)) for i, (r, n) in enumerate(got)])
        if gap in (1, 3, 5):
            whole = {air: [sum(hits[air, i][j] for i in range(len(steps))) for j in (0, 1)] for air in airs}
            print(f'abroad, {gap} ahead:', ', '.join(f'{air} {100 * r / n:.0f}%' for air, (r, n) in whole.items() if n >= 1000),
                  f'| all {100 * sum(r for r, _ in whole.values()) / sum(n for _, n in whole.values()):.0f}%')
    return out


def build(steps):
    """The newest month each route was flown, so a winter route still shows up in September's records."""
    by, others, ends, size = months()
    about = lambda *trip: [round(s['seats'] / s['flights'])] if (s := size.get(trip)) else []
    routes, also, names = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(dict), {}
    done = set()
    for m in sorted(by, reverse=True):
        for (air, a, b), seen in sorted(by[m].items()):
            if (air, a, b) not in done and sum(seen.values()) >= FEW and any(k for k, _ in seen):
                done.add((air, a, b))
                routes[a][b].append([air, m, [[*c, n, *([] if c[1] else about(m, air, a, b, c[0]))] for c, n in sorted(seen.items(), key=lambda x: (not x[0][0], -x[1]))]])
    for (a, b, code, name), n in sorted(others[max(others)].items()):
        if n >= FEW:
            also[a][b] = also[a].get(b, []) + [code]
            names[code] = name
    known = sum(n for r in routes.values() for l in r.values() for _, _, c in l for _, y, n, *_ in c if y)
    print(len(done), 'airline routes abroad; the version is settled on', f'{100 * known / sum(n for r in routes.values() for l in r.values() for _, _, c in l for _, _, n, *_ in c):.0f}% of flights')
    return {'month': max(by), 'routes': routes, 'also': also, 'names': names, 'odds': test(by, steps)}, ends
