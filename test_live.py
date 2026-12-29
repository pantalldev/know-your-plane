import tempfile, time, unittest
from pathlib import Path
from unittest import mock

import live
from live import OLD, PORTS, POLL, VERSIONS, App, Feed, Rebuilds, Slow, Watch, add_route, clean, dist, info, pick_leg, trouble, understand

CHS = PORTS['CHS']
AT = lambda p: (p['lat'], p['lon'])
stop = lambda c: {'iata': c, 'icao': 'X' + c, 'name': c, 'location': PORTS[c]['city'], 'countryiso2': PORTS[c]['country'], 'lat': PORTS[c]['lat'], 'lon': PORTS[c]['lon']}
ATL, CHSA, BOS, LHR, LAX = map(stop, ('ATL', 'CHS', 'BOS', 'LHR', 'LAX'))


def plane(tail='N1', near=30, alt=8000, ground=False, arriving=True, flight='DAL1', kind='B739'):
    return dict(tail=tail, near=near, alt=alt, ground=ground, arriving=arriving, flight=flight, type=kind)


class Typing(unittest.TestCase):
    def test_every_way_of_writing_a_flight(self):
        for q in ('BA117', 'ba 0117', 'BAW117', 'British Airways 117', 'BA-117'):
            self.assertEqual(understand(q), ('call', 'BAW117'), q)
        for q, want in {'U2 8001': 'EZY8001', '5J 123': 'CEB123', 'Delta 2940': 'DAL2940', 'singapore 22': 'SIA22', 'UAE73K': 'UAE73K', 'NH181': 'ANA181'}.items():
            self.assertEqual(understand(q), ('call', want), q)

    def test_tail_numbers(self):
        for q, want in {'n942dz': 'N942DZ', 'G-XWBA': 'G-XWBA', '9V-SMA': '9V-SMA', 'JA382A': 'JA382A', 'HL7612': 'HL7612'}.items():
            self.assertEqual(understand(q), ('tail', want), q)

    def test_not_enough_to_go_on(self):
        self.assertEqual(understand('117'), ('number', '117'))
        for q in ('', 'hello', '../../etc', 'BA'):
            self.assertIsNone(understand(q), q)


class Routes(unittest.TestCase):
    def test_distance(self):
        self.assertAlmostEqual(dist(AT(ATL), AT(CHS)), 225, delta=5)

    def test_leg_follows_the_way_the_plane_is_pointing(self):
        mid, trip = (33.27, -82.2), [ATL, CHSA, ATL]
        self.assertEqual(pick_leg(trip, mid, 100)[1]['iata'], 'CHS')
        self.assertEqual(pick_leg(trip, mid, 280)[1]['iata'], 'ATL')

    def test_wrong_route_is_not_believed(self):
        self.assertIsNone(pick_leg([ATL, BOS], AT(CHS), 180))

    def test_long_flight_near_the_top_of_the_world(self):
        self.assertEqual(pick_leg([LHR, LAX, LHR], (62, -50), 270)[1]['iata'], 'LAX')

    def test_arriving_means_at_the_airport_being_watched(self):
        x = dict(lat=33.27, lon=-82.2, track=100, speed=300, ground=False, near=110, alt=20000, climb=0)
        self.assertTrue(add_route(dict(x), [ATL, CHSA], CHS)['arriving'])
        self.assertFalse(add_route(dict(x), [ATL, CHSA], PORTS['LHR'])['arriving'])
        self.assertFalse(add_route(dict(x), [ATL, CHSA])['arriving'])


class Parked(unittest.TestCase):
    def test_landing_seen_on_the_ground(self):
        w = Watch(); w.step([plane()], 1000); w.step([plane(near=1, alt=0, ground=True)], 1240)
        self.assertIn('N1', w.here)

    def test_landing_when_it_drops_off_the_feed(self):
        w = Watch(); w.step([plane()], 1000); w.step([], 1000 + POLL)
        self.assertEqual(w.here['N1']['at'], 1000 + 600)

    def test_quick_recheck_does_not_lose_a_landing(self):
        w = Watch(); w.step([plane()], 1000); w.step([], 1020); self.assertEqual(w.here, {})
        w.step([], 1000 + POLL); self.assertIn('N1', w.here)

    def test_high_plane_that_vanishes_did_not_land(self):
        w = Watch(); w.step([plane(near=120, alt=30000)], 1000); w.step([], 1240)
        self.assertEqual(w.here, {})

    def test_takeoff_clears_it(self):
        w = Watch(); w.step([plane(near=1, alt=0, ground=True)], 1000)
        w.step([plane(near=12, alt=7000, arriving=False, flight='DAL2')], 1240)
        self.assertEqual((w.here, w.gone['N1']['flight']), ({}, 'DAL2'))

    def test_parked_plane_stays_when_it_goes_quiet(self):
        w = Watch(); w.step([plane(near=1, alt=0, ground=True)], 1000)
        for i in range(1, 9): w.step([], 1000 + i * POLL)
        self.assertIn('N1', w.here)

    def test_long_gap_starts_over(self):
        w = Watch(); w.step([plane(near=1, alt=0, ground=True)], 1000); w.step([], 9000)
        self.assertEqual((w.here, w.since), ({}, 9000))

    def test_state_survives_a_restart(self):
        w = Watch(); w.step([plane(near=1, alt=0, ground=True)], 1000)
        self.assertEqual(Watch(w.state()).here, w.here)


class Limits(unittest.TestCase):
    def test_polling_stays_inside_the_limit(self):
        f = Feed(); f.left, f.reset = 500, 86400
        self.assertLess(86400 / f.wait(), 500 - 50)
        f.left, f.reset = 100, 80000
        self.assertGreaterEqual(f.wait(), 2000)
        f.left, f.reset = 10, 500
        self.assertEqual(f.wait(), 505)

    def test_too_fast_is_not_the_same_as_used_up(self):
        self.assertEqual(trouble(Slow(38)), {'status': 'wait', 'secs': 38})
        self.assertEqual(trouble(Slow(9000)), {'status': 'limit'})
        self.assertEqual(trouble(ValueError()), {'status': 'feed'})


class Versions(unittest.TestCase):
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


class Planes(unittest.TestCase):
    ok = {'flight': 'DAL12 ', 'r': 'N1', 't': 'B739', 'lat': 33, 'lon': -80, 'alt_baro': 'ground'}

    def test_airline_flights_only(self):
        self.assertTrue(clean(self.ok)['ground'])
        self.assertEqual(clean({**self.ok, 'flight': 'KLM60R'})['air'], 'KLM')
        for bad in ({'flight': 'N123AB'}, {'flight': ''}, {'r': None}, {'t': None}, {'seen_pos': 900}):
            self.assertIsNone(clean({**self.ok, **bad}), bad)

    def test_sister_callsigns_belong_to_the_airline(self):
        self.assertEqual(clean({**self.ok, 'flight': 'SHT17L'})['air'], 'BAW')

    def test_seat_counts_only_follow_the_owner(self):
        self.assertEqual(info('N942DZ', 'B739', 'DAL')[2], 180 if VERSIONS['N942DZ']['was'] != '73R' else 173)
        self.assertEqual(info('N942DZ', 'B739', 'BAW')[2:4], [0, ''])


class Running(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.app = App(Path(self.dir.name) / 'x.db')

    def tearDown(self):
        self.app.db.close(); self.dir.cleanup()

    def test_flight_on_a_different_radio_code_is_still_found(self):
        self.app.world = {'at': time.time(), 'kinds': {'B77W': [['G-STBA', 'B77W', 'BAW7D', 62, -50, 270, 0], ['G-STBB', 'B77W', 'BAW9X', 62, -50, 270, 0], ['G-STBC', 'B77W', 'BAW55', 62, -50, 270, 0]]}}
        routes = {'BAW283': [LHR, LAX], 'BAW7D': [LHR, LAX], 'BAW9X': [LHR, BOS], 'BAW55': [LHR, LAX]}
        with mock.patch.object(self.app.feed, 'get', return_value={'ac': []}), mock.patch.object(self.app.feed, 'route', side_effect=lambda f: routes.get(f, [])):
            got = self.app.flight('BA283')
        self.assertEqual((got['status'], [m['plane'][0] for m in got['maybe']]), ('quiet', ['G-STBA']))

    def test_switching_airport_forgets_the_old_one_and_is_remembered(self):
        self.app.choose('CHS'); self.app.watch.step([plane(near=1, alt=0, ground=True)], 1000)
        self.app.choose('LHR')
        self.assertEqual((self.app.view()['here'], self.app.view()['port']['code']), ([], 'LHR'))
        again = App(Path(self.dir.name) / 'x.db'); self.assertEqual(again.port['code'], 'LHR'); again.db.close()

    def test_world_map_waits_out_the_minute_limit(self):
        ac = {'ac': [{**Planes.ok, 't': 'B738'}]}
        with mock.patch.object(live, 'KINDS', ['B738', 'A21N']), mock.patch.object(live.time, 'sleep') as nap, mock.patch.object(self.app.feed, 'get', side_effect=[Slow(38), ac, ac]):
            self.app.look()
        self.assertEqual(nap.call_args_list[0].args, (39,))
        self.assertEqual(set(self.app.world['kinds']), {'B738', 'A21N'})

    def test_world_map_stops_when_the_day_is_used_up(self):
        with mock.patch.object(live.time, 'sleep'), mock.patch.object(self.app.feed, 'get', side_effect=Slow(9000)) as get:
            self.app.look()
        self.assertEqual((get.call_count, self.app.world['at'], self.app.busy), (6, 0, 0))


if __name__ == '__main__':
    unittest.main()
