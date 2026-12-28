import unittest
from live import CHS, OLD, VERSIONS, Feed, POLL, Rebuilds, Watch, clean, dist, pick_leg

ATL = {'iata': 'ATL', 'lat': 33.6367, 'lon': -84.4281}
CHSA = {'iata': 'CHS', 'lat': CHS[0], 'lon': CHS[1]}
BOS = {'iata': 'BOS', 'lat': 42.36, 'lon': -71.0}


def plane(tail='N1', chs=30, alt=8000, ground=False, arriving=True, flight='DAL1', kind='B739'):
    return dict(tail=tail, chs=chs, alt=alt, ground=ground, arriving=arriving, flight=flight, type=kind)


class Tests(unittest.TestCase):
    def test_distance(self):
        self.assertAlmostEqual(dist((ATL['lat'], ATL['lon']), CHS), 225, delta=5)

    def test_leg_follows_the_way_the_plane_is_pointing(self):
        mid = (33.27, -82.2)
        trip = [ATL, CHSA, ATL]
        self.assertEqual(pick_leg(trip, mid, 100)[1]['iata'], 'CHS')
        self.assertEqual(pick_leg(trip, mid, 280)[1]['iata'], 'ATL')

    def test_wrong_route_is_not_believed(self):
        self.assertIsNone(pick_leg([ATL, BOS], CHS, 180))

    def test_landing_seen_on_the_ground(self):
        w = Watch(); w.step([plane()], 1000); w.step([plane(chs=1, alt=0, ground=True)], 1240)
        self.assertIn('N1', w.here)

    def test_landing_when_it_drops_off_the_feed(self):
        w = Watch(); w.step([plane()], 1000); w.step([], 1000 + POLL)
        self.assertEqual(w.here['N1']['at'], 1000 + 600)

    def test_quick_recheck_does_not_lose_a_landing(self):
        w = Watch(); w.step([plane()], 1000); w.step([], 1020); self.assertEqual(w.here, {})
        w.step([], 1000 + POLL); self.assertIn('N1', w.here)

    def test_high_plane_that_vanishes_did_not_land(self):
        w = Watch(); w.step([plane(chs=120, alt=30000)], 1000); w.step([], 1240)
        self.assertEqual(w.here, {})

    def test_takeoff_clears_it(self):
        w = Watch(); w.step([plane(chs=1, alt=0, ground=True)], 1000)
        w.step([plane(chs=12, alt=7000, arriving=False, flight='DAL2')], 1240)
        self.assertEqual((w.here, w.gone['N1']['flight']), ({}, 'DAL2'))

    def test_parked_plane_stays_when_it_goes_quiet(self):
        w = Watch(); w.step([plane(chs=1, alt=0, ground=True)], 1000)
        for i in range(1, 9): w.step([], 1000 + i * POLL)
        self.assertIn('N1', w.here)

    def test_long_gap_starts_over(self):
        w = Watch(); w.step([plane(chs=1, alt=0, ground=True)], 1000); w.step([], 9000)
        self.assertEqual((w.here, w.since), ({}, 9000))

    def test_state_survives_a_restart(self):
        w = Watch(); w.step([plane(chs=1, alt=0, ground=True)], 1000)
        self.assertEqual(Watch(w.state()).here, w.here)

    def test_polling_stays_inside_the_limit(self):
        f = Feed(); f.left, f.reset = 500, 86400
        self.assertLess(86400 / f.wait(), 500 - 50)
        f.left, f.reset = 100, 80000
        self.assertGreaterEqual(f.wait(), 2000)
        f.left, f.reset = 10, 500
        self.assertEqual(f.wait(), 505)

    def test_rebuild_needs_two_days_away_from_atlanta(self):
        t = 'N942DZ'
        far = {'ATL': (33.64, -84.43), 'SJC': (37.36, -121.93)}
        pt = lambda c: dict(zip(('code', 'lat', 'lon'), (c, *far.get(c, (33, -85)))))
        x = lambda a, b, tail=t: dict(tail=tail, ground=False, **{'from': pt(a), 'to': pt(b)})
        self.assertIn(t, OLD)
        r = Rebuilds(); r.step([x('ATL', 'CHS'), x('MSP', 'SEA')], '2026-12-28'); r.step([x('SEA', 'SLC')], '2026-12-28')
        self.assertEqual(r.done(), {})
        r.step([x('MSP', 'SEA')], '2026-12-30'); self.assertEqual(r.done(), {t: '2026-12-28'})
        r = Rebuilds(); [r.step([x('MSP', 'SEA', 'N864DN')], d) for d in ('1', '2')]; self.assertEqual(r.done(), {})
        r = Rebuilds(); r.step([x('ATL', 'SJC', 'N938DZ'), x('ATL', 'SJC')], '1'); self.assertEqual(r.done(), {'N938DZ': '1'})

    def test_every_737_900er_has_a_version(self):
        self.assertEqual(len(VERSIONS), 163)
        self.assertEqual(VERSIONS['N953DZ']['now'], '739')
        self.assertEqual(VERSIONS['N942DZ']['now'], '73R')

    def test_only_usable_delta_flights(self):
        ok = {'flight': 'DAL12 ', 'r': 'N1', 't': 'B739', 'lat': 33, 'lon': -80, 'alt_baro': 'ground'}
        self.assertTrue(clean(ok)['ground'])
        for bad in ({**ok, 'flight': 'EDV12'}, {**ok, 'r': None}, {**ok, 'seen_pos': 900}):
            self.assertIsNone(clean(bad))


if __name__ == '__main__':
    unittest.main()
