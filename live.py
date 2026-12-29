"""Know your plane, live. Finds flights anywhere in the world and serves the page.

Run:  python3 live.py                       then open http://127.0.0.1:8790
      python3 live.py --snapshot out.html   to save the world as last seen into one page

Positions come from adsb.lol (free without an account: 500 requests a day, about 10 a minute).
Routes come from the public per-flight files at vrs-standing-data.adsb.lol.
"""
import json, math, re, shutil, sqlite3, ssl, sys, threading, time, unicodedata, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = 8790
RADIUS = 250            # nautical miles, the most the feed allows
POLL = 240              # seconds, so a full day of watching an airport stays inside the limit
FRESH = 60 * 60         # how old the world map may get before it's worth another round of requests
PACE = 8                # seconds between requests while filling in the world map, which leaves a few a minute for searches
KEEP = 84               # requests a day held back for looking up single flights
GAP = 15 * 60           # after a longer gap we can't trust who is parked at the airport
STALE = 30 * 3600
read = lambda n: json.loads((HERE / 'data' / n).read_text(encoding='utf-8'))
WORLD, TAILS, VERSIONS, LAYOUTS = read('world.json'), read('tails.json'), read('versions.json'), read('layouts.json')
AIRLINES, TYPES, ALIAS = WORLD['airlines'], WORLD['types'], WORLD['alias']
PORTS = {p[0]: {'code': p[0], 'city': p[1], 'name': p[2], 'lat': p[3], 'lon': p[4], 'country': p[5]} for p in WORLD['airports']}
PHOTOS = {p['file'] for p in read('photos.json')}
DRAWN = {(y['air'], y['type']) for y in LAYOUTS['all']}
COMMON = 'B738 A21N B739 A320 B77W B789 A321 B38M B39M B772 A359 A388 A319 A20N B78X A333 B788 B752 B763 A35K'.split()
flown_by = lambda callsign: ALIAS.get(callsign[:3], callsign[:3])
KINDS = COMMON + sorted({t for _, t in DRAWN} - set(COMMON))      # busiest first, so the map fills up quickly
TICKET = {v[0]: k for k, v in AIRLINES.items()}
PLAIN = lambda s: re.sub(r'[^A-Z0-9]', '', unicodedata.normalize('NFKD', s).upper())
SPOKEN = {PLAIN(v[1]): k for k, v in AIRLINES.items()}
OLD = {t for t, v in VERSIONS.items() if v['now'] != '739' or v.get('likely')}   # not rebuilt as far as the records go


# ---------- what someone typed ----------
def understand(q):
    """('call', callsign), ('tail', registration), ('number', digits) or None. BA117, BAW117 and British Airways 117 are the same flight."""
    q = q.strip().upper()
    s = PLAIN(q)
    if m := re.fullmatch(r'N[1-9]\d{0,4}[A-Z]{0,2}', s):
        return 'tail', s
    if '-' in q and re.fullmatch(r'[A-Z0-9]{1,3}-[A-Z0-9]{2,5}', q) and not (q.split('-')[0] in TICKET and q.split('-')[1].isdigit()):
        return 'tail', q
    if (m := re.fullmatch(r'([A-Z0-9]{2})0*(\d{1,4})', s)) and m[1] in TICKET:
        return 'call', TICKET[m[1]] + m[2]
    if m := re.fullmatch(r'(JA\d{2,3}[A-Z]{1,2}|JA\d{4}|HL\d{4})', s):
        return 'tail', s
    if m := re.fullmatch(r'(.+?)(\d{1,4})', s):
        names = [k for n, k in SPOKEN.items() if n == m[1]] or [k for n, k in SPOKEN.items() if len(m[1]) > 3 and n.startswith(m[1])]
        if len(names) == 1:
            return 'call', names[0] + str(int(m[2]))
    if m := re.fullmatch(r'([A-Z]{3})0*(\d[A-Z0-9]{0,4})', s):
        return 'call', m[1] + m[2]
    return ('number', s) if s.isdigit() else None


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


# ---------- who is at the airport ----------
class Watch:
    """Works out which planes are parked at one airport from a run of snapshots."""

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
            if x['ground'] and x['near'] < 3:
                self.here.setdefault(t, {'at': now, 'type': x['type'], 'flight': x['flight'], 'exact': self.last is not None and now != self.since})
            elif t in self.here and not x['ground'] and x['alt'] >= 1500 and not x['arriving']:
                self.gone[t] = {'at': now, 'flight': x['flight'], 'type': x['type']}
                del self.here[t]
            elif t in self.here and x['near'] > 15:   # turned up somewhere else
                del self.here[t]
            self.seen[t] = {**x, 'at': now, 'low': low}
        for t, x in list(self.seen.items()):
            if t in up:
                continue
            if now - x['at'] < POLL * .9:   # too soon to say
                continue
            # Planes drop off the feed close to the ground. Low, close and pointed here means it landed.
            if t not in self.here and x['arriving'] and x['near'] < 40 and x['alt'] < 12000 and not x['ground']:
                self.here[t] = {'at': x['at'] + int(x['near'] / 180 * 3600), 'type': x['type'], 'flight': x['flight'], 'exact': True}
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


class Slow(OSError):
    """The feed wants us to wait: under a minute if we asked too quickly, hours if the day's requests are gone."""

    def __init__(self, secs):
        super().__init__(f'asked to wait {secs}s')
        self.secs = secs


def trouble(e):
    return {'status': 'feed'} if not isinstance(e, Slow) else {'status': 'wait', 'secs': e.secs} if e.secs <= 90 else {'status': 'limit'}


class Feed:
    def __init__(self):
        self.left, self.reset, self.lock = None, 86400, threading.Lock()
        self.routes, self.flights = {}, {}

    def get(self, url):
        q = urllib.request.Request(url, headers={'User-Agent': 'python-urllib', 'Accept': 'application/json'})
        try:
            r = urllib.request.urlopen(q, timeout=20, context=TLS)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                again = e.headers.get('Retry-After', '')
                raise Slow(int(again) if again.isdigit() else 900) from e
            raise
        with r:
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
            r = self.get(f'https://vrs-standing-data.adsb.lol/routes/{flight[:2]}/{flight}.json')['_airports']
        except urllib.error.HTTPError as e:
            if e.code != 404:
                return []
            r = []
        except (OSError, ValueError, KeyError):
            return []
        self.routes[flight] = (time.time(), r)
        return r


def clean(x, port=None):
    """One aircraft from the feed, or None if it isn't an airline flight we can use."""
    f = (x.get('flight') or '').strip()
    if not re.fullmatch(r'[A-Z]{3}\d[A-Z0-9]{0,4}', f) or not x.get('r') or not x.get('t') or 'lat' not in x or x.get('seen_pos', 0) > 120:
        return None
    ground = x.get('alt_baro') == 'ground'
    p = (x['lat'], x['lon'])
    return {'tail': x['r'], 'type': x['t'], 'air': flown_by(f), 'flight': f, 'lat': p[0], 'lon': p[1], 'ground': ground,
            'alt': 0 if ground else x.get('alt_baro') or x.get('alt_geom') or 0, 'speed': round(x.get('gs') or 0),
            'track': x.get('track', x.get('true_heading')), 'climb': x.get('baro_rate', x.get('geom_rate', 0)) or 0,
            'near': round(dist(p, (port['lat'], port['lon'])), 1) if port else None}


def place(a):
    return {'code': a['iata'] or a['icao'], 'city': a['location'] or a['name'], 'lat': a['lat'], 'lon': a['lon'], 'country': a.get('countryiso2', '')}


def add_route(x, route, port=None):
    leg = pick_leg(route, (x['lat'], x['lon']), x['track']) if route else None
    x['from'], x['to'] = (place(leg[0]), place(leg[1])) if leg else (None, None)
    if leg or not port:
        x['arriving'] = bool(leg and port) and leg[1]['iata'] == port['code']
    else:
        x['arriving'] = (not x['ground'] and x['near'] < 40 and x['alt'] < 12000 and x['climb'] < -200 and x['track'] is not None
                         and off_course((x['lat'], x['lon']), x['track'], (port['lat'], port['lon'])) < 40)
    left = dist((x['lat'], x['lon']), (leg[1]['lat'], leg[1]['lon'])) if leg else None
    x['mins'] = max(1, round(left / x['speed'] * 60 + min(6, left / 8))) if leg and x['speed'] > 120 and not x['ground'] else None
    return x


def info(tail, kind, air):
    """[tail, name, seats, year built, type code, airline]. The government list only covers four US airlines."""
    seats, year, owner = TAILS.get(tail, (0, '', ''))
    return [tail, TYPES.get(kind, kind), seats if owner == air else 0, year if owner == air else '', kind, air]


class App:
    def __init__(self, db):
        self.feed, self.lock, self.wake = Feed(), threading.RLock(), threading.Event()
        self.db = sqlite3.connect(db, check_same_thread=False)
        self.db.execute('create table if not exists kv(k text primary key, v text)')
        self.port = PORTS.get(self.load('port'))
        self.watch, self.planes, self.error = Watch(self.load('watch') if self.port else None), [], None
        self.rebuilds = Rebuilds(self.load('rebuilds'))
        self.world, self.busy, self.tried = self.load('world') or {'at': 0, 'kinds': {}}, 0, 0

    def load(self, k):
        row = self.db.execute('select v from kv where k=?', (k,)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, **kv):
        with self.lock:
            self.db.executemany('insert or replace into kv values(?,?)', [(k, json.dumps(v)) for k, v in kv.items()])
            self.db.commit()

    # ---------- one airport, watched for as long as this runs ----------
    def choose(self, code):
        """Watch this airport instead. Only one at a time: each costs most of a day's free requests."""
        with self.lock:
            if code != (self.port and self.port['code']):
                self.port, self.watch, self.planes, self.error = PORTS.get(code), Watch(), [], None
                self.save(port=code, watch=self.watch.state())
                self.wake.set()

    def poll(self):
        port = self.port
        raw = self.feed.get(f"https://api.adsb.lol/v2/point/{port['lat']}/{port['lon']}/{RADIUS}")['ac']
        got = [x for x in (clean(r, port) for r in raw) if x]
        with ThreadPoolExecutor(8) as ex:
            got = list(ex.map(lambda x: add_route(x, self.feed.route(x['flight']), port), got))
        with self.lock:
            if port is not self.port:       # they picked another airport while we were asking
                return
            self.watch.step(got, int(time.time()))
            self.planes, self.error = got, None
            self.save(watch=self.watch.state())

    def run(self):
        while True:
            pause = None
            if self.port:
                try:
                    self.poll()
                    pause = self.feed.wait()
                except Exception as e:   # keep watching whatever the feed does
                    t = trouble(e)
                    with self.lock:
                        self.error = t['status'] if t['status'] != 'wait' else None
                    print('poll failed:', repr(e), file=sys.stderr, flush=True)
                    pause = {'limit': 900, 'wait': t.get('secs', 0) + 1}.get(t['status'], 60)
            self.wake.wait(pause)
            self.wake.clear()

    def view(self):
        with self.lock:
            w = self.watch
            item = lambda t, v: {'plane': info(t, v['type'], flown_by(v['flight'])), **v}
            return {'now': int(time.time()), 'port': self.port, 'since': w.since, 'last': w.last, 'error': self.error, 'rebuilt': self.rebuilds.done(),
                    'here': [item(t, v) for t, v in sorted(w.here.items(), key=lambda i: i[1]['at'])],
                    'gone': [item(t, v) for t, v in sorted(w.gone.items(), key=lambda i: -i[1]['at'])],
                    'planes': [{**x, 'plane': info(x['tail'], x['type'], x['air'])} for x in self.planes]}

    # ---------- the whole world, a plane type at a time ----------
    def globe(self):
        """The last look at every plane we have a cabin for. Starts a new look in the background when that one is old."""
        with self.lock:
            short = self.feed.left is not None and self.feed.left < KEEP + len(KINDS)
            if not self.busy and not short and time.time() - max(self.world['at'], self.tried) > FRESH:
                self.busy, self.tried = 1, time.time()
                threading.Thread(target=self.look, daemon=True).start()
            planes = [p for k in KINDS for p in self.world['kinds'].get(k, [])]
            return {'at': self.world['at'], 'planes': planes, 'busy': self.busy and [self.busy, len(KINDS)]}

    def look(self):
        """One request per plane type, well spaced. Each type replaces its older positions as it arrives."""
        missed = 0
        for n, kind in enumerate(KINDS, 1):
            for _ in range(2):
                try:
                    got = [x for x in map(clean, self.feed.get(f'https://api.adsb.lol/v2/type/{kind}')['ac']) if x and (x['air'], x['type']) in DRAWN]
                except (OSError, ValueError, KeyError) as e:
                    print('world look failed for', kind, repr(e), file=sys.stderr, flush=True)
                    if not isinstance(e, Slow) or e.secs > 90:
                        missed += 1
                        break
                    time.sleep(e.secs + 1)
                    continue
                old = [add_route(x, self.feed.route(x['flight'])) for x in got if x['tail'] in OLD]
                with self.lock:
                    self.rebuilds.step(old, time.strftime('%Y-%m-%d'))
                    self.world['kinds'][kind] = [[x['tail'], x['type'], x['flight'], round(x['lat'], 2), round(x['lon'], 2), round(x['track'] or 0), int(x['ground']), x['alt'], x['speed']] for x in got]
                    self.busy = n
                break
            if missed > 5:
                break
            time.sleep(PACE)
        with self.lock:
            if missed <= 5:
                self.world['at'] = int(time.time())
            self.busy = 0
            self.save(world=self.world, rebuilds=self.rebuilds.days)

    # ---------- one flight ----------
    def flight(self, typed):
        kind, what = understand(typed) or ('', '')
        if kind not in ('call', 'tail'):
            return {'status': 'number' if kind else 'unclear'}
        with self.feed.lock:
            got = self.feed.flights.get(what)
            if got and time.time() - got[0] < 60:
                return got[1]
            if self.feed.left is not None and self.feed.left <= 2:
                return {'status': 'limit'}
            try:
                ac = self.feed.get(f"https://api.adsb.lol/v2/{'callsign' if kind == 'call' else 'reg'}/{what}")['ac']
            except (OSError, ValueError, KeyError) as e:
                return trouble(e)
            raw = [x for x in map(clean, ac) if x]
            if raw:
                x = add_route(raw[0], self.feed.route(raw[0]['flight']))
                out = {'status': 'live', **x, 'plane': info(x['tail'], x['type'], x['air'])}
            elif kind == 'tail':
                out = {'status': 'parked', 'tail': what}
            else:
                route = self.feed.route(what)
                out = {'status': 'quiet', 'flight': what, 'stops': [place(a) for a in route], 'maybe': self.disguised(flown_by(what), route)}
            self.feed.flights[what] = (time.time(), out)
            return out

    def disguised(self, air, route):
        """Plenty of flights use a different code on the radio than on the ticket: BA117 might be up there as BAW12K.
        Those codes have routes on file too, so list the airline's planes flying the same trip under one."""
        legs = {(a['icao'], b['icao']) for a, b in zip(route, route[1:])}
        near = [p for k in KINDS for p in self.world['kinds'].get(k, []) if flown_by(p[2]) == air and not (p[2].startswith(air) and p[2][3:].isdigit())][:150] if legs and (self.busy or time.time() - self.world['at'] < FRESH + 600) else []
        with ThreadPoolExecutor(8) as ex:
            routes = list(ex.map(lambda p: self.feed.route(p[2]), near))
        out = []
        for p, r in zip(near, routes):
            leg = pick_leg(r, (p[3], p[4]), p[5]) if r else None
            if leg and (leg[0]['icao'], leg[1]['icao']) in legs:
                out.append({'flight': p[2], 'plane': info(p[0], p[1], air), 'from': place(leg[0]), 'to': place(leg[1])})
        return out


def page():
    j = lambda n: (HERE / 'data' / n).read_text(encoding='utf-8').replace('</', '<\\/')
    out = (HERE / 'page.html').read_text(encoding='utf-8')
    for hole, name in (('DATA', 'sept17'), ('LAYOUTS', 'layouts'), ('VERSIONS', 'versions'), ('WORLD', 'world'), ('PHOTOS', 'photos')):
        out = out.replace(f'/*{hole}*/', j(name + '.json'))
    return out.encode()


def snapshot(app, out):
    """Write the page and its photos so that they need no server: the world as last seen, with each plane's route already looked up."""
    planes = [p for k in KINDS for p in app.world['kinds'].get(k, []) if not p[6]]
    with ThreadPoolExecutor(8) as ex:
        routes = list(ex.map(lambda p: app.feed.route(p[2]), planes))
    full = []
    for p, r in zip(planes, routes):
        leg = pick_leg(r, (p[3], p[4]), p[5]) if r else None
        plane = info(p[0], p[1], flown_by(p[2]))
        full.append([*p[:7], *((leg[0]['iata'], leg[1]['iata']) if leg else ('', '')), *(p[7:9] or (0, 0)), plane[2], plane[3]])
    head = '<title>Know your plane</title><meta name="description" content="See inside the plane, seat by seat: ten airlines and every plane they had in the air at one moment."><link rel="icon" href="/favicon.svg">'
    html = page().decode().replace('/*SNAP*/null', json.dumps({'at': app.world['at'], 'planes': full}, separators=(',', ':')).replace('</', '<\\/')).replace('<title>Know your plane</title>', head)
    Path(out).write_text(html, encoding='utf-8')
    shutil.copytree(HERE / 'photos', Path(out).parent / 'photos', dirs_exist_ok=True)
    print(f"{len(full)} planes, {sum(bool(p[7]) for p in full)} with a route, {len(html) // 1024} KB")


def handler(app):
    class H(BaseHTTPRequestHandler):
        def ours(self):
            return self.headers.get('Host', '').split(':')[0] in ('127.0.0.1', 'localhost')

        def do_GET(self):
            if not self.ours():
                return self.send(403, b'{}')
            url = urllib.parse.urlsplit(self.path)
            if url.path == '/':
                return self.send(200, page(), 'text/html; charset=utf-8')
            if url.path.startswith('/photos/') and url.path[8:] in PHOTOS:      # only names on the list, so no other file can be asked for
                return self.send(200, (HERE / 'photos' / url.path[8:]).read_bytes(), 'image/jpeg')
            if url.path == '/api/live':
                return self.send(200, json.dumps(app.view()).encode())
            if url.path == '/api/world':
                return self.send(200, json.dumps(app.globe(), separators=(',', ':')).encode())
            if url.path == '/api/flight':
                return self.send(200, json.dumps(app.flight(urllib.parse.parse_qs(url.query).get('q', [''])[0][:40])).encode())
            self.send(404, b'{}')

        def do_POST(self):      # the extra header can't be sent from another website, so only this page can change the airport
            code = self.path.removeprefix('/api/watch/')
            if not self.ours() or self.headers.get('X-Plane') != '1' or code not in PORTS:
                return self.send(403, b'{}')
            app.choose(code)
            self.send(200, json.dumps(app.view()).encode())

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
    if sys.argv[1:2] == ['--snapshot']:
        sys.exit(snapshot(app, sys.argv[2]))
    threading.Thread(target=app.run, daemon=True).start()
    print(f'Open http://127.0.0.1:{PORT}', flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), handler(app)).serve_forever()
