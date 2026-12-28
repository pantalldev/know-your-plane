"""Work out which 737-900ER layout every Delta plane has. Writes data/versions.json and data/tails.json.

Delta bought 130 of these new (N801-N930) and 33 used (N931-N963). The used ones came with one of two older
layouts and are being rebuilt to match the rest. Delta said the ones still waiting would stay on short flights
from Atlanta, so a rebuild leaves a mark in the flight records: weeks out of service, then steady flying that
doesn't touch Atlanta.
"""
import collections, json
from concurrent.futures import ProcessPoolExecutor
from datetime import date

from common import DATA, MONTHS, YEARS, aircraft, flights, inventory, tail

SHOP = 30       # days out of service that count as a rebuild
QUIET = 12      # days silent at the end of the records that suggest one has started; ordinary gaps never pass 11


def delta(month):
    out = []
    for r in flights(month):
        if r['Reporting_Airline'] == 'DL' and r['Tail_Number'] and r['Cancelled'][:1] == '0':
            t = tail(r['Tail_Number'])
            if t[1:4].isdigit() and 801 <= int(t[1:4]) <= 963:
                out.append((t, r['FlightDate'][:10], r['Origin'], r['Dest']))
    return out


def away(legs):
    """Steady flying that skips Atlanta: four such flights inside a week."""
    n = sorted(date.fromisoformat(d) for d, o, e in legs if 'ATL' not in (o, e))
    return any((n[i + 3] - n[i]).days <= 7 for i in range(len(n) - 3))


def judge(legs, was, end):
    """What a used plane's flights say about its layout."""
    days = sorted({date.fromisoformat(d) for d, *_ in legs})
    gaps = [(a, b) for a, b in zip(days, days[1:]) if (b - a).days >= SHOP]
    v = {'was': was}
    if gaps:
        out, back = gaps[-1]
        v |= {'now': '739', 'out': str(out), 'back': str(back)}
        if not away([l for l in legs if l[0] >= str(back)]):
            v['likely'] = 1
    elif away(legs):
        v |= {'now': '739', 'back': str(days[0])}
    else:
        v |= {'now': was, 'last': str(days[-1])}
        if (end - days[-1]).days >= QUIET:
            v['shop'] = 1
    return v


def main():
    seats, tails = collections.defaultdict(dict), {}
    for y in YEARS:
        for r in inventory(y):
            if r['CARRIER'] == 'DL' and r['NUMBER_OF_SEATS']:
                n = int(float(r['NUMBER_OF_SEATS']))
                seats[tail(r['TAIL_NUMBER'])][y] = n
                if y == YEARS[-1]:
                    tails[tail(r['TAIL_NUMBER'])] = [n, r['MANUFACTURE_YEAR']]
    kind, legs = aircraft(), collections.defaultdict(list)
    with ProcessPoolExecutor(4) as ex:
        for month in ex.map(delta, MONTHS):
            for t, *leg in month:
                if kind.get(t, ('',))[0] == 'B739':
                    legs[t].append(tuple(leg))
    end = max(date.fromisoformat(l[0]) for x in legs.values() for l in x)

    out, checked = {}, 0
    for t in sorted(legs):
        if int(t[1:4]) <= 930:
            assert seats[t][2025] == 180 and away(legs[t]), f'{t} does not behave like the main version'
            out[t] = {'now': '739', 'new': 1}
        else:
            out[t] = v = judge(legs[t], '73R' if seats[t][2023] == 173 else '73J', end)
            if v['was'] == '73R':   # 173 seats before, 180 after, so the year-end 2025 inventory can check us
                early = away([l for l in legs[t] if l[0] < '2026-01-09'])
                assert early == (seats[t][2025] == 180), f'{t} disagrees with the inventory'
                checked += 1
    (DATA / 'versions.json').write_text(json.dumps(out, separators=(',', ':')))
    (DATA / 'tails.json').write_text(json.dumps(tails, separators=(',', ':')))
    print(len(out), 'planes,', collections.Counter(v['now'] for v in out.values()), '| inventory agrees on all', checked, 'it can check')


if __name__ == '__main__':
    main()
