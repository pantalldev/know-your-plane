"""Know your plane, live. Watches Delta planes around Charleston and serves the page.

Run:  python3 live.py      then open http://127.0.0.1:8790

Positions come from adsb.lol (free, 500 requests a day without an account).
Routes come from the public per-flight files at vrs-standing-data.adsb.lol.
"""
import json, math, re, sqlite3, ssl, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = 8790
CHS = (32.8986, -80.0405)
RADIUS = 250            # nautical miles, the most the feed allows
POLL = 240              # seconds, so a full day of watching stays inside the limit
KEEP = 84               # requests a day held back for single flights and the hourly rebuild check
GAP = 15 * 60           # after a longer gap we can't trust who is parked here
STALE = 30 * 3600
NAMES = {'B738': 'Boeing 737-800', 'B739': 'Boeing 737-900ER', 'BCS3': 'Airbus A220-300', 'BCS1': 'Airbus A220-100',
         'A319': 'Airbus A319', 'A320': 'Airbus A320', 'A321': 'Airbus A321', 'A21N': 'Airbus A321neo', 'B712': 'Boeing 717',
         'B752': 'Boeing 757-200', 'B753': 'Boeing 757-300', 'B763': 'Boeing 767-300', 'B764': 'Boeing 767-400',
         'A332': 'Airbus A330-200', 'A333': 'Airbus A330-300', 'A339': 'Airbus A330-900', 'A359': 'Airbus A350-900'}
TAILS = json.loads((HERE / 'data/tails.json').read_text())
VERSIONS = json.loads((HERE / 'data/versions.json').read_text())
OLD = {t for t, v in VERSIONS.items() if v['now'] != '739' or v.get('likely')}   # not rebuilt as far as the records go


# ---------- geometry ----------
def dist(a, b):
    la, lo, lb, mo = map(math.radians, (*a, *b))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((mo - lo) / 2) ** 2
    return 6880 * math.asin(min(1, math.sqrt(h)))


def off_course(p, track, to):
    la, lo, lb, mo = map(math.radians, (*p, *to))
    b = math.degrees(math.atan2(math.sin(mo - lo) * math.cos(lb), math.cos(la) * math.sin(lb) - math.sin(la) * math.cos(lb) * math.cos(mo - lo)))
    return abs((track - b + 180) % 360 - 180)


def pick_leg(route, p, track):
    """The route files are sometimes out of date. Only believe a leg the plane is actually flying."""
    best = None
    for o, d in zip(route, route[1:]):
        a, b = (o['lat'], o['lon']), (d['lat'], d['lon'])
        whole, gone, left = dist(a, b), dist(a, p), dist(p, b)
        detour = gone + left - whole
        near_end = min(gone, left) < 60
        if detour < max(60, .12 * whole) and (near_end or track is None or off_course(p, track, b) < 50):
            turn = 0 if track is None else off_course(p, track, b)
            if best is None or detour + turn < best[0]:
                best = (detour + turn, o, d)
    return best and (best[1], best[2])


# ---------- who is at Charleston ----------
class Watch:
    """Works out which Delta planes are parked at Charleston from a run of snapshots."""

    def __init__(self, state=None):
        s = state or {}
        self.since, self.last = s.get('since'), s.get('last')
        self.here, self.seen, self.gone = s.get('here', {}), s.get('seen', {}), s.get('gone', {})

    def state(self):
        return {k: getattr(self, k) for k in ('since', 'last', 'here', 'seen', 'gone')}

    def step(self, planes, now):
        if self.last is None or now - self.last > GAP:
            self.since, self.here, self.seen = now, {}, {}
        up = set()
        for x in planes:
            t = x['tail']
            up.add(t)
            low = x['alt'] < 1500
            if x['ground'] and x['chs'] < 3:
                self.here.setdefault(t, {'at': now, 'type': x['type'], 'flight': x['flight'], 'exact': self.last is not None and now != self.since})
            elif t in self.here and not x['ground'] and x['alt'] >= 1500 and not x['arriving']:
                self.gone[t] = {'at': now, 'flight': x['flight'], 'type': x['type']}
                del self.here[t]
            elif t in self.here and x['chs'] > 15:   # turned up somewhere else
                del self.here[t]
            self.seen[t] = {**x, 'at': now, 'low': low}
        for t, x in list(self.seen.items()):
            if t in up:
                continue
            if now - x['at'] < POLL * .9:   # too soon to say
                continue
            # Planes drop off the feed close to the ground. Low, close and pointed here means it landed.
            if t not in self.here and x['arriving'] and x['chs'] < 40 and x['alt'] < 12000 and not x['ground']:
                self.here[t] = {'at': x['at'] + int(x['chs'] / 180 * 3600), 'type': x['type'], 'flight': x['flight'], 'exact': True}
            del self.seen[t]
        for d, age in ((self.here, STALE), (self.gone, 3 * 3600)):
            for t in [t for t, v in d.items() if now - v['at'] > age]:
                del d[t]
        self.last = now


class Rebuilds:
    """Old-layout 737-900ERs stay on Atlanta routes, and none went past 961 miles from January to October 2026.
    Breaking that on two different days means it's been rebuilt. One day could be the trip to the shop,
    so one is only enough for a plane that has already been away."""

    FAR = 950   # nautical miles, about 1,090 regular miles

    def __init__(self, days=None):
        self.days = days or {}

    def step(self, planes, day):
        for x in planes:
            if x['tail'] in OLD and x['from'] and not x['ground'] and self.unusual(x['from'], x['to']):
                seen = self.days.setdefault(x['tail'], [])
                if day not in seen:
                    seen.append(day)

    def done(self):
        been = lambda t: VERSIONS[t].get('shop') or VERSIONS[t].get('likely')
        return {t: d[0] for t, d in self.days.items() if len(d) > 1 or been(t)}

    def unusual(self, a, b):
        return 'ATL' not in (a['code'], b['code']) or dist((a['lat'], a['lon']), (b['lat'], b['lon'])) > self.FAR


# ---------- the feed ----------
def tls():
    c = ssl.create_default_context()
    if not c.cert_store_stats()['x509_ca'] and Path('/etc/ssl/cert.pem').exists():
        c.load_verify_locations('/etc/ssl/cert.pem')
    return c


TLS = tls()


class Feed:
    def __init__(self):
        self.left, self.reset, self.lock = None, 86400, threading.Lock()
        self.routes, self.flights = {}, {}

    def get(self, url):
        q = urllib.request.Request(url, headers={'User-Agent': 'python-urllib', 'Accept': 'application/json'})
        with urllib.request.urlopen(q, timeout=20, context=TLS) as r:
            if 'x-ratelimit-remaining' in r.headers:
                self.left, self.reset = int(r.headers['x-ratelimit-remaining']), int(r.headers.get('x-ratelimit-reset', 86400))
            return json.load(r)

    def wait(self):
        """Seconds until the next poll, slower when today's requests are running low."""
        spare = (self.left if self.left is not None else 500) - KEEP
        return min(3600, self.reset + 5) if spare <= 0 else max(POLL, self.reset / spare)

    def route(self, flight):
        got = self.routes.get(flight)
        if got and time.time() - got[0] < 6 * 3600:
            return got[1]
        try:
            r = self.get(f'https://vrs-standing-data.adsb.lol/routes/DA/{flight}.json')['_airports']
        except urllib.error.HTTPError as e:
            if e.code != 404:
                return []
            r = []
        except (OSError, ValueError, KeyError):
            return []
        self.routes[flight] = (time.time(), r)
        return r


def clean(x):
    """One aircraft from the feed, or None if it isn't a Delta mainline flight we can use."""
    f = (x.get('flight') or '').strip()
    if not re.fullmatch(r'DAL\d{1,4}', f) or not x.get('r') or 'lat' not in x or x.get('seen_pos', 0) > 120:
        return None
    ground = x.get('alt_baro') == 'ground'
    p = (x['lat'], x['lon'])
    return {'tail': x['r'], 'type': x.get('t', ''), 'flight': f, 'lat': p[0], 'lon': p[1], 'ground': ground,
            'alt': 0 if ground else x.get('alt_baro') or x.get('alt_geom') or 0, 'speed': round(x.get('gs') or 0),
            'track': x.get('track', x.get('true_heading')), 'climb': x.get('baro_rate', x.get('geom_rate', 0)) or 0, 'chs': round(dist(p, CHS), 1)}


def place(a):
    return {'code': a['iata'], 'city': a['location'], 'lat': a['lat'], 'lon': a['lon']}


def add_route(x, route):
    leg = pick_leg(route, (x['lat'], x['lon']), x['track']) if route else None
    x['from'], x['to'] = (place(leg[0]), place(leg[1])) if leg else (None, None)
    if leg:
        x['arriving'] = leg[1]['iata'] == 'CHS'
    else:
        x['arriving'] = (not x['ground'] and x['chs'] < 40 and x['alt'] < 12000 and x['climb'] < -200 and x['track'] is not None
                         and off_course((x['lat'], x['lon']), x['track'], CHS) < 40)
    left = dist((x['lat'], x['lon']), (leg[1]['lat'], leg[1]['lon'])) if leg else None
    x['mins'] = max(1, round(left / x['speed'] * 60 + min(6, left / 8))) if leg and x['speed'] > 120 and not x['ground'] else None
    return x


def info(tail, kind):
    seats, year = TAILS.get(tail, (0, ''))
    return [tail, NAMES.get(kind, kind), seats, year, kind]


class App:
    def __init__(self, db):
        self.feed, self.lock = Feed(), threading.RLock()
        self.db = sqlite3.connect(db, check_same_thread=False)
        self.db.execute('create table if not exists kv(k text primary key, v text)')
        row = self.db.execute("select v from kv where k='watch'").fetchone()
        self.watch, self.planes, self.error = Watch(json.loads(row[0]) if row else None), [], None
        row = self.db.execute("select v from kv where k='rebuilds'").fetchone()
        self.rebuilds, self.checked = Rebuilds(json.loads(row[0]) if row else None), 0

    def poll(self):
        raw = self.feed.get(f'https://api.adsb.lol/v2/point/{CHS[0]}/{CHS[1]}/{RADIUS}')['ac']
        got = [x for x in map(clean, raw) if x]
        with ThreadPoolExecutor(6) as ex:
            got = list(ex.map(lambda x: add_route(x, self.feed.route(x['flight'])), got))
        wide = []
        if time.time() - self.checked >= 3600:   # every 737-900ER in the country, one request
            self.checked = time.time()
            try:
                wide = [x for x in map(clean, self.feed.get('https://api.adsb.lol/v2/type/B739')['ac']) if x and x['tail'] in OLD]
                wide = [add_route(x, self.feed.route(x['flight'])) for x in wide]
            except (OSError, ValueError, KeyError) as e:
                print('rebuild check failed:', repr(e), file=sys.stderr, flush=True)
        with self.lock:
            self.watch.step(got, int(time.time()))
            self.rebuilds.step(got + wide, time.strftime('%Y-%m-%d'))
            self.db.execute("insert or replace into kv values('rebuilds',?)", (json.dumps(self.rebuilds.days),))
            self.planes, self.error = got, None
            self.db.execute("insert or replace into kv values('watch',?)", (json.dumps(self.watch.state()),))
            self.db.commit()

    def run(self):
        while True:
            try:
                self.poll()
                time.sleep(self.feed.wait())
            except Exception as e:   # keep watching whatever the feed does
                with self.lock:
                    self.error = 'limit' if getattr(e, 'code', 0) == 429 else 'feed'
                print('poll failed:', repr(e), file=sys.stderr, flush=True)
                time.sleep(900 if getattr(e, 'code', 0) == 429 else 60)

    def view(self):
        with self.lock:
            w = self.watch
            here = [{'plane': info(t, v['type']), **v} for t, v in sorted(w.here.items(), key=lambda i: i[1]['at'])]
            gone = [{'plane': info(t, v['type']), **v} for t, v in sorted(w.gone.items(), key=lambda i: -i[1]['at'])]
            return {'now': int(time.time()), 'since': w.since, 'last': w.last, 'error': self.error, 'here': here, 'gone': gone, 'rebuilt': self.rebuilds.done(),
                    'planes': [{**x, 'plane': info(x['tail'], x['type'])} for x in self.planes]}

    def flight(self, number):
        f = f'DAL{number}'
        with self.feed.lock:
            got = self.feed.flights.get(f)
            if got and time.time() - got[0] < 60:
                return got[1]
            if self.feed.left is not None and self.feed.left <= 5:
                return {'status': 'limit'}
            try:
                raw = [x for x in map(clean, self.feed.get(f'https://api.adsb.lol/v2/callsign/{f}')['ac']) if x]
            except (OSError, ValueError, KeyError) as e:
                return {'status': 'limit' if getattr(e, 'code', 0) == 429 else 'feed'}
            route = self.feed.route(f)
            if raw:
                x = add_route(raw[0], route)
                out = {'status': 'live', **x, 'plane': info(x['tail'], x['type'])}
            else:
                out = {'status': 'quiet', 'flight': f, 'stops': [place(a) for a in route]}
            self.feed.flights[f] = (time.time(), out)
            return out


def page():
    j = lambda n: (HERE / 'data' / n).read_text().replace('</', '<\\/')
    return (HERE / 'page.html').read_text().replace('/*DATA*/', j('sept17.json')).replace('/*LAYOUTS*/', j('layouts.json')).replace('/*VERSIONS*/', j('versions.json')).encode()


def handler(app):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get('Host', '').split(':')[0] not in ('127.0.0.1', 'localhost'):
                return self.send(403, b'{}')
            path = self.path.split('?')[0]
            m = re.fullmatch(r'/api/flight/(\d{1,4})', path)
            if path == '/':
                return self.send(200, page(), 'text/html; charset=utf-8')
            if path == '/api/live':
                return self.send(200, json.dumps(app.view()).encode())
            if m:
                return self.send(200, json.dumps(app.flight(int(m[1]))).encode())
            self.send(404, b'{}')

        def send(self, code, body, kind='application/json'):
            self.send_response(code)
            for k, v in (('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store')):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    return H


if __name__ == '__main__':
    app = App(HERE / 'live.db')
    threading.Thread(target=app.run, daemon=True).start()
    print(f'Open http://127.0.0.1:{PORT}', flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), handler(app)).serve_forever()
