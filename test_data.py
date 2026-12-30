import json, sys, unittest
from datetime import date, timedelta
from pathlib import Path

import live

ROOT = Path(__file__).resolve().parent

sys.path.insert(0, str(Path(__file__).parent / 'pipeline'))
from abroad import read as split
from routes import departures, lookup, score, table
from versions import judge

END = date(2026, 10, 31)


def fly(start, days, a='ATL', b='CHS'):
    d = date.fromisoformat(start)
    return [(str(d + timedelta(i)), a, b) for i in range(days)]


class Rebuilt(unittest.TestCase):
    def test_gap_then_flying_everywhere_is_a_rebuild(self):
        v = judge(fly('2026-01-01', 100) + fly('2026-06-01', 153, 'MSP', 'SEA'), '73R', END)
        self.assertEqual((v['now'], v['back'], 'likely' in v), ('739', '2026-06-01', False))

    def test_gap_without_the_new_routes_is_only_likely(self):
        self.assertEqual(judge(fly('2026-01-01', 100) + fly('2026-06-01', 153), '73J', END)['likely'], 1)

    def test_atlanta_only_is_still_the_old_layout(self):
        self.assertEqual(judge(fly('2026-01-01', 304), '73J', END), {'was': '73J', 'now': '73J', 'last': '2026-10-31'})

    def test_one_odd_trip_changes_nothing(self):
        self.assertEqual(judge(fly('2026-01-01', 304) + fly('2026-05-01', 1, 'MCI', 'SLC'), '73R', END)['now'], '73R')

    def test_going_quiet_at_the_end_is_flagged(self):
        self.assertEqual(judge(fly('2026-01-01', 280), '73R', END)['shop'], 1)


class Departures(unittest.TestCase):
    row = staticmethod(lambda at, cabin='A', a='ATL', n='1': ('DAL', a, 'LAX', at, ('A21N', cabin), n))

    def test_nearby_times_are_one_departure_and_far_ones_are_not(self):
        got = departures([self.row(m) for m in (480, 485, 495, 495, 600, 600, 600, 600)])['DAL', 'ATL', 'LAX']
        self.assertEqual([(d[0], d[2]) for d in got], [(495, [['A21N', 'A', 4]]), (600, [['A21N', 'A', 4]])])

    def test_a_long_chain_of_close_times_is_split(self):
        self.assertGreater(len(departures([self.row(m) for m in range(480, 640, 10) for _ in range(4)])['DAL', 'ATL', 'LAX']), 2)

    def test_most_common_cabin_comes_first_and_rare_flights_are_dropped(self):
        got = departures([self.row(480, c) for c in 'BAAAB'] + [self.row(900)] * 3 + [self.row(480, a='BOS')])
        self.assertEqual(got, {('DAL', 'ATL', 'LAX'): [(480, '1', [['A21N', 'A', 3], ['A21N', 'B', 2]])]})


class Odds(unittest.TestCase):
    def test_history_is_scored_against_the_nearest_departure(self):
        row = Departures.row
        past = lookup([row(480)] * 20 + [row(900, 'B')] * 20)
        self.assertEqual(past['DAL', 'ATL', 'LAX'], [(480, ('A21N', 'A'), 3, 2), (900, ('A21N', 'B'), 3, 2)])
        got, missed = score(past, {row(500)[:5]: 3, row(500, 'B')[:5]: 1, row(700)[:5]: 2})
        self.assertEqual((got, missed['DAL']), ({('DAL', 3, 2): [3, 4]}, 2))

    def test_a_small_sample_leans_on_every_airline(self):
        scores = [{('DAL', i, j): [9000, 10000] for i in range(4) for j in range(4)} | {('AAY', 3, 3): [0, 10]}]
        got = table(scores)
        self.assertEqual((got['DAL'][3][3], got['AAY'][3][3]), (90, 89))


class Abroad(unittest.TestCase):
    UA = [('B763', 'a', 167), ('B763', 'b', 203), ('B739', 'x', 179), ('B739', 'y', 179), ('B78X', 'z', 318)]

    def test_seats_per_flight_name_the_version(self):
        self.assertEqual(split(self.UA, ['B763'], 167.4, 30), [('B763', 'a', 30)])
        self.assertEqual(split(self.UA, ['B78X'], 310, 9), [('B78X', 'z', 9)])

    def test_an_average_between_two_versions_is_a_mix(self):
        self.assertEqual(split(self.UA, ['B763'], 185, 30), [('B763', 'a', 15), ('B763', 'b', 15)])

    def test_no_version_is_named_when_seats_cannot_tell(self):
        self.assertEqual(split(self.UA, ['B739'], 179, 5), [('B739', '', 5)])
        self.assertEqual(split(self.UA + [('B763', 'c', 230)], ['B763'], 185, 5), [('B763', '', 5)])

    def test_plane_with_no_layout_keeps_its_type(self):
        self.assertEqual(split(self.UA, ['A388'], 480, 5), [('A388', '', 5)])
        self.assertEqual(split([], ['A332', 'A333'], 285, 5, name='A330'), [('A330', '', 5)])

    def test_an_only_version_of_the_wrong_size_is_not_named_if_there_may_be_others(self):
        self.assertEqual(split([('A359', 'a', 331, True)], ['A359'], 290, 5), [('A359', '', 5)])
        self.assertEqual(split([('B77W', 'a', 264, False)], ['B77W'], 244, 5), [('B77W', 'a', 5)])      # Singapore files fewer seats than it has

    def test_plane_type_the_seats_rule_out_is_moved_even_without_that_type(self):
        self.assertEqual(split([('A21N', 'a', 184)], ['A332'], 184, 5, (224, 291)), [('A21N', 'a', 5)])

    def test_wrongly_filed_plane_is_moved(self):
        self.assertEqual(split(self.UA, ['B763'], 318, 5), [('B78X', 'z', 5)])


class Files(unittest.TestCase):
    def test_routes_abroad_use_known_layouts(self):
        r, ids = json.loads(live.ROUTES), {y['id']: (y['air'], y['type']) for y in live.LAYOUTS['all']}
        for a, to in r['abroad']['routes'].items():
            for b, l in to.items():
                self.assertTrue(a in r['cities'] and b in r['cities'] and (a in r['lands'] or b in r['lands'] or a not in r['routes'] or b not in r['routes']), (a, b))
                for air, month, cabins in l:
                    self.assertTrue(cabins[0][0] and 1 <= month <= 12)
                    for kind, layout, n, *seats in cabins:
                        self.assertTrue(not seats or not layout and (not kind or kind in live.TYPES) and seats[0] > 15, (a, b, air, kind, seats))
                        self.assertTrue(n > 0 and (not layout or ids[layout] == (air, kind)), (a, b, layout))

    def test_routes_use_known_layouts_and_cities(self):
        r, ids = json.loads(live.ROUTES), {y['id']: (y['air'], y['type']) for y in live.LAYOUTS['all']}
        for table in r['odds'].values():
            self.assertEqual({(len(gap), len(cell)) for gap in table for cell in gap}, {(len(r['steps']), len(r['wide']))})
        for table in (*r['odds'].values(), *r['abroad']['odds'].values()):
            flat = [n for gap in table for cell in gap for n in (cell if isinstance(cell, list) else [cell])]
            self.assertTrue(all(0 <= n <= 100 for n in flat))
        for a, to in r['routes'].items():
            for b, trips in to.items():
                self.assertTrue(a in r['cities'] and b in r['cities'], (a, b))
                for air, at, n, cabins in trips:
                    self.assertTrue(0 <= at < 1440 and sum(c[2] for c in cabins) >= 4, (a, b, at))
                    for kind, layout, _, *seats in cabins:
                        self.assertTrue(not seats or not layout, (a, b, at))
                        self.assertTrue(not layout or ids[layout] == (air, kind), (a, b, layout))

    def test_every_major_airline_is_there(self):
        r = json.loads(live.ROUTES)
        seen = {l[0] for part in (r['routes'], r['abroad']['routes']) for to in part.values() for rows in to.values() for l in rows}
        want = set('DAL UAL AAL SWA ASA JBU FFT AAY SCX MXY SKW RPA ACA WJA POE AMX VOI VIV AVA CMP LAN GLO AZU ARG BAW VIR EIN AFR KLM DLH SWR AUA BEL SAS FIN ICE LOT IBE AEA TAP ITY THY '
                   'UAE QTR ETD SVA RJA ELY MSR ETH RAM KAC AIC SIA CPA EVA CAL SJX JAL ANA TZP KAL AAR APZ PAL CCA CES CHH QFA ANZ FJI'.split())
        self.assertLessEqual(want, seen)
        self.assertLessEqual(seen, set(live.AIRLINES))

    def test_a_day_of_looks_fits_the_free_requests(self):
        self.assertLessEqual(24 * 3600 // live.FRESH * len(live.KINDS) + live.KEEP, 500)

    def test_page_builds_with_all_its_data(self):
        p = live.page().decode()
        for hole in ('/*COMPARE*/', '/*LAYOUTS*/', '/*VERSIONS*/', '/*NAMES*/', '/*PHOTOS*/'):
            self.assertNotIn(hole, p)

    def test_every_photo_fits_its_cabin_and_is_credited(self):
        photos, layouts, seen = live.read('photos.json'), {y['id']: y for y in live.LAYOUTS['all']}, set()
        self.assertEqual({p['file'] for p in photos}, {f.name for f in (ROOT / 'photos').iterdir() if f.suffix == '.jpg'})
        for p in photos:
            with self.subTest(p['file']):
                self.assertTrue(p['same'] and p['by'] and p['date'] and p['page'].startswith('https://commons.wikimedia.org/'))
                self.assertRegex(p['lic'], r'^(CC0|CC BY(-SA)? \d|Public domain)')
                self.assertEqual(len({layouts[i]['air'] for i in p['same'] + p['near']}), 1)
                for i in p['same'] + p['near']:
                    self.assertIn(p['cab'], [c for c, _ in layouts[i]['seats']])
                    self.assertNotIn((i, p['cab']), seen, 'two photos for one cabin')
                    seen.add((i, p['cab']))

    def test_flight_records_use_known_layouts(self):
        ids = {y['id']: (y['air'], y['type']) for y in live.LAYOUTS['all']}
        for flight, legs in live.RECORDS['flights'].items():
            for a, b, seen in legs:
                self.assertTrue(a in live.RECORDS['cities'] and b in live.RECORDS['cities'], flight)
                for kind, layout, n in seen:
                    self.assertTrue(n > 0 and (not layout or ids[layout] == (flight[:3], kind)), flight)

    def test_every_version_has_a_layout(self):
        self.assertLessEqual({v['now'] for v in live.VERSIONS.values()}, {y['id'] for y in live.LAYOUTS['all']})

    def test_every_drawn_seat_is_counted_once(self):
        for y in live.LAYOUTS['all']:
            seats = [f'{n}{l}' for _, rows in y['decks'] for n, letters, _ in rows for l in letters if l not in '. ']
            self.assertEqual(len(seats), len(set(seats)), y['id'])
            if seats:
                self.assertEqual(len(seats), sum(n for _, n in y['seats']), y['id'])

    def test_exit_rows_exist(self):
        for y in live.LAYOUTS['all']:
            rows = {r[0] for _, deck in y['decks'] for r in deck}
            self.assertFalse(rows and set(y['exits']) - rows, y['id'])

    def test_every_layout_has_a_named_plane_airline_and_source(self):
        for y in live.LAYOUTS['all']:
            self.assertIn(y['type'], live.TYPES)
            self.assertIn(y['air'], live.AIRLINES)
            self.assertTrue(y['url'].startswith('https://'))

    def test_airlines_cover_every_aliased_callsign(self):
        self.assertLessEqual(set(live.ALIAS.values()), set(live.AIRLINES))


if __name__ == '__main__':
    unittest.main()
