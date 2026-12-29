import tempfile, time, unittest
from pathlib import Path
from unittest import mock

import live
from live import OLD, VERSIONS, App, Rebuilds, Slow, add_route, clean, dist, info, pick_leg, trouble, understand

PORTS = {'ATL': ('Atlanta', 'US', 33.6367, -84.4281), 'CHS': ('Charleston', 'US', 32.8986, -80.0405), 'BOS': ('Boston', 'US', 42.3643, -71.0052),
         'LHR': ('London', 'GB', 51.4706, -0.4619), 'LAX': ('Los Angeles', 'US', 33.9425, -118.408)}
AT = lambda p: (p['lat'], p['lon'])
stop = lambda c: {'iata': c, 'icao': 'X' + c, 'name': c, **dict(zip(('location', 'countryiso2', 'lat', 'lon'), PORTS[c]))}
ATL, CHSA, BOS, LHR, LAX = map(stop, ('ATL', 'CHS', 'BOS', 'LHR', 'LAX'))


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
        self.assertAlmostEqual(dist(AT(ATL), AT(CHSA)), 225, delta=5)

    def test_leg_follows_the_way_the_plane_is_pointing(self):
        mid, trip = (33.27, -82.2), [ATL, CHSA, ATL]
        self.assertEqual(pick_leg(trip, mid, 100)[1]['iata'], 'CHS')
        self.assertEqual(pick_leg(trip, mid, 280)[1]['iata'], 'ATL')

    def test_wrong_route_is_not_believed(self):
        self.assertIsNone(pick_leg([ATL, BOS], AT(CHSA), 180))

    def test_long_flight_near_the_top_of_the_world(self):
        self.assertEqual(pick_leg([LHR, LAX, LHR], (62, -50), 270)[1]['iata'], 'LAX')

    def test_flight_gets_its_route_or_none(self):
        x = dict(lat=33.27, lon=-82.2, track=100)
        self.assertEqual(add_route(dict(x), [ATL, CHSA])['to']['city'], 'Charleston')
        self.assertIsNone(add_route(dict(x), [LHR, LAX])['to'])


class Limits(unittest.TestCase):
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

    def test_flight_not_in_the_air_says_where_it_goes(self):
        with mock.patch.object(self.app.feed, 'get', return_value={'ac': []}), mock.patch.object(self.app.feed, 'route', return_value=[LHR, LAX]):
            got = self.app.flight('BA283')
        self.assertEqual((got['status'], got['flight'], [s['code'] for s in got['stops']]), ('quiet', 'BAW283', ['LHR', 'LAX']))

    def test_sightings_keep_the_newest_plane_and_expire(self):
        x = lambda tail: add_route(clean({**Planes.ok, 'alt_baro': 30000, 'r': tail, 'lat': 33.27, 'lon': -82.2, 'track': 100}), [ATL, CHSA])
        self.app.remember([x('N801DZ')], 1000); self.app.remember([x('N802DN')], 2000)
        seen = live.json.loads(self.app.flown())['seen']['DAL12']
        self.assertEqual([(s[0], s[1][0], s[2][0], s[3][0]) for s in seen], [(2000, 'N802DN', 'ATL', 'CHS')])
        self.app.remember([], 2001 + live.REMEMBER)
        self.assertEqual(live.json.loads(self.app.flown())['seen'], {})

    def test_look_waits_out_the_minute_limit(self):
        ac = {'ac': [{**Planes.ok, 't': 'B738', 'alt_baro': 30000}]}
        with mock.patch.object(live, 'KINDS', ['B738', 'A21N']), mock.patch.object(live.time, 'sleep') as nap, mock.patch.object(self.app.feed, 'get', side_effect=[Slow(38), ac, ac]), mock.patch.object(self.app.feed, 'route', return_value=[]):
            self.app.look()
        self.assertEqual(nap.call_args_list[0].args, (39,))
        self.assertTrue(self.app.looked)
        self.assertIn('DAL12', live.json.loads(self.app.flown())['seen'])

    def test_look_stops_when_the_day_is_used_up(self):
        with mock.patch.object(live.time, 'sleep'), mock.patch.object(self.app.feed, 'get', side_effect=Slow(9000)) as get:
            self.app.look()
        self.assertEqual((get.call_count, self.app.looked), (6, 0))


if __name__ == '__main__':
    unittest.main()
