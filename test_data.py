import json, sys, unittest
from datetime import date, timedelta
from pathlib import Path

import live

ROOT = Path(__file__).resolve().parent

sys.path.insert(0, str(Path(__file__).parent / 'pipeline'))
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


class Files(unittest.TestCase):
    def test_page_builds_with_all_its_data(self):
        p = live.page().decode()
        for hole in ('/*DATA*/', '/*LAYOUTS*/', '/*VERSIONS*/', '/*WORLD*/', '/*PHOTOS*/'):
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
