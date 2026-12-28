"""Before takeoff, how often can we name the plane? Replays Delta departures from Charleston, August to October 2026.

Uses only what a watcher at Charleston would have: planes that landed and haven't left, planes in the air on the
way in, and the plane type from the traveler's booking. It assumes that type doesn't change and that every
arrival was seen. For planes still in the air it uses the scheduled landing time.
"""
import collections
from datetime import datetime, timedelta

from common import aircraft, flights, tail


def at(day, hhmm):
    s = hhmm.zfill(4)
    return day + timedelta(hours=int(s[:-2]), minutes=int(s[-2:]))


def load():
    arrive, leave = [], []
    for m in (8, 9, 10):
        for r in flights(m):
            if r['Reporting_Airline'] != 'DL' or 'CHS' not in (r['Origin'], r['Dest']) or not r['Tail_Number'] or not r['ArrDelay']:
                continue
            day, t = datetime.fromisoformat(r['FlightDate'][:10]), tail(r['Tail_Number'])
            due = at(day, r['CRSDepTime'])
            left = due + timedelta(minutes=float(r['DepDelay'] or 0))
            if r['Origin'] == 'CHS':
                leave.append((t, due, left))
            else:
                land = at(day, r['CRSArrTime'])
                land += timedelta(days=land < due - timedelta(hours=3))
                arrive.append((t, left, land, land + timedelta(minutes=float(r['ArrDelay']))))
    # in time order, so a plane that visited twice is judged by its latest departure
    return arrive, sorted(leave, key=lambda x: x[2])


def main():
    kind, (arrive, leave) = aircraft(), load()
    for lead in (120, 60, 30):
        n = collections.Counter()
        for mine, due, _ in leave:
            now = due - timedelta(minutes=lead)
            old = now - timedelta(hours=30)
            gone = {t: left for t, _, left in leave if old <= left <= now}
            here = [(landed, t) for t, _, _, landed in arrive if old <= landed <= now and gone.get(t, datetime.min) <= landed]
            coming = [(landed, t) for t, left, land, landed in arrive if left <= now < landed and land <= due - timedelta(minutes=25)]
            same = [t for _, t in sorted(here + coming) if kind.get(t) and kind[t][0] == kind.get(mine, ('',))[0]]
            n['flights'] += 1
            n['first right'] += same[:1] == [mine]
            n['only one'] += len(same) == 1
            n['only one, right'] += same == [mine]
        print(f"{lead} min before, {n['flights']} flights: longest-waiting plane right {n['first right'] / n['flights']:.1%}; "
              f"only one candidate {n['only one'] / n['flights']:.1%}, and it was right {n['only one, right'] / n['only one']:.1%}")


if __name__ == '__main__':
    main()
