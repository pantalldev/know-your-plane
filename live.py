"""Know your plane. Pick a route and a time, see the seats that usually fly it. Serves the page and looks up single flights.

Run:  python3 live.py                     then open http://127.0.0.1:8790
      python3 live.py --static folder     to save a page that needs no server, with every flight seen so far

A flight in the air is looked up directly. For the rest, this remembers which plane flew each flight: every three hours it
looks at everything in the air. Positions come from adsb.lol (free without an account: 500 requests a day, about 10 a minute).
Routes come from the public per-flight files at vrs-standing-data.adsb.lol.
"""
import json, math, re, shutil, sqlite3, ssl, sys, threading, time, unicodedata, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = 8790
FRESH = 3 * 3600        # seconds between looks at everything in the air
REMEMBER = 21 * 86400   # how long a sighting is worth anything
PACE = 8                # seconds between requests during a look, which leaves a few a minute for searches
KEEP = 84               # requests a day held back for looking up single flights
read = lambda n: json.loads((HERE / 'data' / n).read_text(encoding='utf-8'))
NAMES, TAILS, VERSIONS, LAYOUTS = read('names.json'), read('tails.json'), read('versions.json'), read('layouts.json')
AIRLINES, TYPES, ALIAS = NAMES['airlines'], NAMES['types'], NAMES['alias']
RECORDS, ROUTES = read('flights.json'), (HERE / 'data' / 'routes.json').read_bytes()
PHOTOS = {p['file'] for p in read('photos.json')}
DRAWN = {(y['air'], y['type']) for y in LAYOUTS['all']}
COMMON = 'B738 A21N B739 A320 B77W B789 A321 B38M B39M B772 A359 A388 A319 A20N B78X A333 B788 B752 B763 A35K'.split()
flown_by = lambda callsign: ALIAS.get(callsign[:3], callsign[:3])
KINDS = COMMON + sorted({t for _, t in DRAWN} - set(COMMON))      # busiest first, so a look that gets cut short still saw the most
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


# ---------- Delta's used 737-900ERs ----------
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

    def route(self, flight):
        got = self.routes.get(flight)
        if got and time.time() - got[0] < 7 * 86400:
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


def clean(x):
    """One aircraft from the feed, or None if it isn't an airline flight we can use."""
    f = (x.get('flight') or '').strip()
    if not re.fullmatch(r'[A-Z]{3}\d[A-Z0-9]{0,4}', f) or not x.get('r') or not x.get('t') or 'lat' not in x or x.get('seen_pos', 0) > 120:
        return None
    ground = x.get('alt_baro') == 'ground'
    p = (x['lat'], x['lon'])
    return {'tail': x['r'], 'type': x['t'], 'air': flown_by(f), 'flight': f, 'lat': p[0], 'lon': p[1], 'ground': ground,
            'alt': 0 if ground else x.get('alt_baro') or x.get('alt_geom') or 0, 'speed': round(x.get('gs') or 0),
            'track': x.get('track', x.get('true_heading'))}


def place(a):
    return {'code': a['iata'] or a['icao'], 'city': a['location'] or a['name'], 'lat': a['lat'], 'lon': a['lon'], 'country': a.get('countryiso2', '')}


def add_route(x, route):
    leg = pick_leg(route, (x['lat'], x['lon']), x['track']) if route else None
    x['from'], x['to'] = (place(leg[0]), place(leg[1])) if leg else (None, None)
    return x


def info(tail, kind, air):
    """[tail, name, seats, year built, type code, airline]. The government list only covers US airlines."""
    seats, year, owner = TAILS.get(tail, (0, '', ''))
    return [tail, TYPES.get(kind, kind), seats if owner == air else 0, year if owner == air else '', kind, air]


class App:
    def __init__(self, db):
        self.feed, self.lock = Feed(), threading.RLock()
        self.db = sqlite3.connect(db, check_same_thread=False)
        self.db.execute('create table if not exists kv(k text primary key, v text)')
        self.rebuilds = Rebuilds(self.load('rebuilds'))
        self.db.execute('create table if not exists seen(flight text, a text, b text, at int, plane text, ends text, primary key(flight, a, b))')
        self.looked, self.tried = self.load('looked') or 0, 0

    def load(self, k):
        row = self.db.execute('select v from kv where k=?', (k,)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, **kv):
        with self.lock:
            self.db.executemany('insert or replace into kv values(?,?)', [(k, json.dumps(v)) for k, v in kv.items()])
            self.db.commit()

    # ---------- remembering which plane flew each flight ----------
    def run(self):
        while True:
            short = self.feed.left is not None and self.feed.left < KEEP + len(KINDS)
            if not short and time.time() - max(self.looked, self.tried) > FRESH:
                self.tried = time.time()
                self.look()
            time.sleep(60)

    def look(self):
        """One request per plane type, well spaced, covering every plane in the air that has a cabin here."""
        missed = 0
        for kind in KINDS:
            for _ in range(2):
                try:
                    got = [x for x in map(clean, self.feed.get(f'https://api.adsb.lol/v2/type/{kind}')['ac']) if x and not x['ground'] and (x['air'], x['type']) in DRAWN]
                except (OSError, ValueError, KeyError) as e:
                    print('look failed for', kind, repr(e), file=sys.stderr, flush=True)
                    if not isinstance(e, Slow) or e.secs > 90:
                        missed += 1
                        break
                    time.sleep(e.secs + 1)
                    continue
                with ThreadPoolExecutor(4) as ex:
                    got = list(ex.map(lambda x: add_route(x, self.feed.route(x['flight'])), got))
                self.remember(got, int(time.time()))
                break
            if missed > 5:
                return
            time.sleep(PACE)
        self.looked = int(time.time())
        self.save(looked=self.looked)

    def remember(self, planes, now):
        with self.lock:
            self.rebuilds.step([x for x in planes if x['tail'] in OLD], time.strftime('%Y-%m-%d', time.localtime(now)))
            end = lambda p: [p['code'], p['city'], p['country']] if p else None
            self.db.executemany('insert or replace into seen values(?,?,?,?,?,?)', [
                (x['flight'], x['from']['code'] if x['from'] else '', x['to']['code'] if x['to'] else '', now,
                 json.dumps(info(x['tail'], x['type'], x['air'])), json.dumps([end(x['from']), end(x['to'])])) for x in planes])
            self.db.execute('delete from seen where at < ?', (now - REMEMBER,))
            self.save(rebuilds=self.rebuilds.days)

    def flown(self):
        """What the page needs to answer for a flight that isn't in the air: sightings, newest first, and the government's records."""
        with self.lock:
            rows = self.db.execute('select flight, at, plane, ends from seen order by at desc').fetchall()
        seen, done = {}, self.rebuilds.done()
        for f, at, plane, ends in rows:
            p = json.loads(plane)
            seen.setdefault(f, []).append([at, p, *json.loads(ends), done.get(p[0])])
        return json.dumps({**RECORDS, 'seen': seen}, separators=(',', ':'), ensure_ascii=False).encode()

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
                if (x['air'], x['type']) in DRAWN and not x['ground']:
                    self.remember([x], int(time.time()))
                out = {'status': 'live', **x, 'plane': info(x['tail'], x['type'], x['air']), 'rebuilt': self.rebuilds.done().get(x['tail'])}
            elif kind == 'tail':
                out = {'status': 'parked', 'tail': what}
            else:
                out = {'status': 'quiet', 'flight': what, 'stops': [place(a) for a in self.feed.route(what)]}
            self.feed.flights[what] = (time.time(), out)
            return out


def page(live=True):
    j = lambda n: (HERE / 'data' / n).read_text(encoding='utf-8').replace('</', '<\\/')
    out = (HERE / 'page.html').read_text(encoding='utf-8').replace('/*COMPARE*/', (HERE / 'compare.js').read_text(encoding='utf-8'))
    for hole, name in (('LAYOUTS', 'layouts'), ('VERSIONS', 'versions'), ('NAMES', 'names'), ('PHOTOS', 'photos')):
        out = out.replace(f'/*{hole}*/', j(name + '.json'))
    return out.replace('/*LIVE*/true', '/*LIVE*/' + json.dumps(live)).encode()


def static(app, out):
    """Write the page, its photos and everything known about flights so that they need no server."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'index.html').write_bytes(page(live=False))
    (out / 'flights.json').write_bytes(app.flown())
    (out / 'routes.json').write_bytes(ROUTES)
    shutil.copytree(HERE / 'photos', out / 'photos', dirs_exist_ok=True)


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
            if url.path == '/flights.json':
                return self.send(200, app.flown())
            if url.path == '/routes.json':
                return self.send(200, ROUTES)
            if url.path == '/api/flight':
                return self.send(200, json.dumps(app.flight(urllib.parse.parse_qs(url.query).get('q', [''])[0][:40])).encode())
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
    if sys.argv[1:2] == ['--static']:
        sys.exit(static(app, sys.argv[2]))
    threading.Thread(target=app.run, daemon=True).start()
    print(f'Open http://127.0.0.1:{PORT}', flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), handler(app)).serve_forever()
