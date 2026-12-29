"""Fetch the seat photos from Wikimedia Commons, with who took each one, when, and under which license.

Each line below was picked by looking at the photo. `on` is the plane in the picture. `same` lists layouts that are
that plane, and `near` lists layouts with the same airline's same kind of seat on a different plane or version, where the page says the
photo is from another plane. Cabins with no photo that fits are left out, not filled with the wrong seat.

    python3 pipeline/photos.py        downloads what's missing and rewrites data/photos.json
"""
import html, json, re, shutil, ssl, subprocess, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = {'User-Agent': 'photo-credits-script/1.0'}
TLS = ssl.create_default_context(cafile='/etc/ssl/cert.pem' if Path('/etc/ssl/cert.pem').exists() else None)
OPEN = re.compile(r'^(CC0|CC BY(-SA)? \d|Public domain)')

# name, Commons file, cabin, plane in the photo, same, near
PICKS = [
    ('dal-first', 'A220 First Class (44703804685).jpg', 'F', 'A220', '221 223', '739 73J 73R 319 320 321 3NE 738 75D 75G 75Y 717'),
    ('dal-comfort-737', 'Boeing 737-900 (26889681761).jpg', 'C', '737-900ER', '739', '73J 73R 738'),
    ('dal-comfort-a321', 'Interior of Delta Air Lines Airbus A321.jpg', 'C', 'A321', '321', '319 320 3NE 221 223'),
    ('dal-main-a220', 'A220 Interior (45617530511).jpg', 'M', 'A220', '221 223', '717'),
    ('dal-main-a321', 'Delta Air Lines Airbus A321neo N531DA interior May 2026.jpg', 'M', 'A321neo', '3NE', '321 319 320 739 73J 73R 738 75D 75G 75S 75Y'),
    ('dal-main-767', '20-FEB-2023 - DL980 - BOG-ATL (B767-300 - N1604R) (02).jpg', 'M', '767-300', '76K 76L', '764'),
    ('dal-main-a330', '28-FEB-2023 - DL8 HND-LAX (A330-900neo - N419DX) (02).jpg', 'M', 'A330-900neo', '339', '332 333'),
    ('dal-main-a350', 'Delta Air Lines Airbus A350-900 N512DN interior May 2026 2.jpg', 'M', 'A350-900', '359', '35H'),
    ('dal-one', 'DAL A350 MEDIA DAY (37108365893).jpg', 'D', 'A350-900', '359', '35H 339'),
    ('dal-premium', 'DAL A350 MEDIA DAY (37778204561).jpg', 'W', 'A350-900', '359', '35H 339 332 333 76K 764'),
    ('ual-polaris-787', '13-APR-2022 - UA1990 LAX-EWR (B787-10 - N16009) (01).jpg', 'J', '787-10', 'UAL-B78X-1', 'UAL-B788-1 UAL-B789-1'),
    ('ual-polaris-777', 'United Polaris Seat.jpg', 'J', '777-300ER', 'UAL-B77W-1', 'UAL-B772-2 UAL-B763-1 UAL-B763-2 UAL-B764-1'),
    ('ual-premium-787', 'United Premium Plus seat on a 787.jpg', 'W', '787', 'UAL-B788-1 UAL-B789-1 UAL-B78X-1', 'UAL-B77W-1 UAL-B772-2 UAL-B763-1 UAL-B763-2 UAL-B764-1'),
    ('ual-first', 'United A321neo First.jpg', 'F', 'A321neo', 'UAL-A21N-1', 'UAL-B737-1 UAL-B738-1 UAL-B738-2 UAL-B738-3 UAL-B739-1 UAL-B739-2 UAL-B739-3 UAL-B38M-1 UAL-B38M-2 UAL-B39M-1 UAL-B39M-2 UAL-A319-1 UAL-A320-1 UAL-B753-1'),
    ('ual-plus', 'Economy Plus seat on a 737 Max.jpg', 'P', '737 MAX', 'UAL-B38M-1 UAL-B38M-2 UAL-B39M-1 UAL-B39M-2', 'UAL-B737-1 UAL-B738-1 UAL-B738-2 UAL-B738-3 UAL-B739-1 UAL-B739-2 UAL-B739-3 UAL-A21N-1 UAL-A319-1 UAL-A320-1 UAL-B753-1 UAL-B752-1'),
    ('ual-economy-737', 'Economy Cabin on a 737 Max.jpg', 'Y', '737 MAX', 'UAL-B38M-1 UAL-B38M-2 UAL-B39M-1 UAL-B39M-2', 'UAL-B737-1 UAL-B738-1 UAL-B738-2 UAL-B738-3 UAL-B739-1 UAL-B739-2 UAL-B739-3 UAL-A21N-1'),
    ('ual-economy-757', 'United Airlines Boeing 757-200 N58101 interior economy cabin January 2026 1.jpg', 'Y', '757-200', 'UAL-B752-1', 'UAL-B753-1'),
    ('ual-economy-789', '18-JUL-2022 - UA837 SFO-NRT (B787-9 - N15969) (02).jpg', 'Y', '787-9', 'UAL-B789-1', 'UAL-B788-1 UAL-B78X-1'),
    ('ual-economy-777', 'United Boeing 777-300ER N2250U economy interior February 2026.jpg', 'Y', '777-300ER', 'UAL-B77W-1', 'UAL-B772-1 UAL-B772-2 UAL-B772-3 UAL-B763-1 UAL-B763-2 UAL-B764-1'),
    ('baw-suite', 'British Airways Club Suites seat aboard Boeing 787-10 G-ZBLE, 31 January 2024.jpg', 'J', '787-10', 'BAW-B78X-1 BAW-B78X-2', 'BAW-B772-1 BAW-B772-3 BAW-B77W-1 BAW-A35K-1 BAW-B788-1 BAW-B789-2'),
    ('baw-club-old', 'Club World BA777200ER GYMMU.jpg', 'J', '777-200ER', 'BAW-B772-2', 'BAW-B789-1 BAW-A388-1'),
    ('baw-economy', 'Upper deck of British Airways Airbus A380.jpg', 'Y', 'A380', 'BAW-A388-1', 'BAW-B772-1 BAW-B772-2 BAW-B772-3 BAW-B77W-1 BAW-A35K-1 BAW-B788-1 BAW-B789-1 BAW-B789-2 BAW-B78X-1 BAW-B78X-2'),
    ('baw-short', '12-JAN-2024 - BA706 LHR-VIE (G-EUPS - A319) (02).jpg', 'S', 'A319', 'BAW-A319-1', 'BAW-A320-1 BAW-A20N-1 BAW-A321-1 BAW-A21N-1'),
    ('dlh-short', 'Lufthansa Business Class Seat A321.JPG', 'S', 'A321', 'DLH-A321-1', 'DLH-A319-1 DLH-A320-1 DLH-A20N-1 DLH-A21N-1'),
    ('dlh-economy', 'Lufthansa 787 economy.jpg', 'Y', '787', 'DLH-B789-1', 'DLH-A359-1 DLH-A333-1 DLH-A343-1 DLH-A388-1 DLH-B748-1 DLH-B744-1'),
    ('uae-first', 'Emirates A380 First Class Suite ITB 2017 (2).JPG', 'F', 'A380 display', 'UAE-A388-1 UAE-A388-2 UAE-A388-3', ''),
    ('uae-business-a380', 'Emirates Business-Klasse.jpg', 'J', 'A380', 'UAE-A388-1 UAE-A388-2 UAE-A388-3 UAE-A388-4', ''),
    ('uae-business-777', 'Emirates B777-300 Business Class ITB 2017 (1).JPG', 'J', '777-300ER display', 'UAE-B77W-2 UAE-B77W-3', 'UAE-B77L-1'),
    ('uae-economy-a380', 'Emirates A380 economy ITB 2017 (1).JPG', 'Y', 'A380 display', 'UAE-A388-1 UAE-A388-2 UAE-A388-3 UAE-A388-4', ''),
    ('uae-economy-777', 'Emirates 777 Economy Sept 2016.jpg', 'Y', '777-300ER', 'UAE-B77W-1 UAE-B77W-2 UAE-B77W-3', 'UAE-B77L-1'),
    ('sia-first', 'Singapore Airlines First Class.jpg', 'F', '777-300ER', 'SIA-B77W-1', ''),
    ('sia-business', 'SIA 787-10 regional business (27191924378).jpg', 'J', '787-10', 'SIA-B78X-1', 'SIA-A359-3'),
    ('sia-premium', 'Premium Economy seat (32K) on 9V-SWH (B777-312ER) 202402211608.jpg', 'W', '777-300ER', 'SIA-B77W-1', 'SIA-A359-1 SIA-A359-2 SIA-A388-1 SIA-A388-2'),
    ('sia-economy', 'SIA 787-10 regional economy (40354390274).jpg', 'Y', '787-10', 'SIA-B78X-1', 'SIA-A359-1 SIA-A359-3 SIA-B77W-1 SIA-A388-1 SIA-A388-2'),
    ('ana-first', 'ANA B777-300ER①.JPG', 'F', '777-300ER', 'ANA-B77W-2', ''),
    ('ana-room', 'ANA Business Class - THE Room.jpg', 'J', '777-300ER', 'ANA-B77W-1', ''),
    ('ana-business-777', 'ANA B777-300ER③.JPG', 'J', '777-300ER', 'ANA-B77W-2', ''),
    ('ana-business-787', 'JA814A class C seat.JPG', 'J', '787-8', 'ANA-B788-2', 'ANA-B789-1 ANA-B789-2 ANA-B78X-1'),
    ('ana-premium', 'ANA B777-300ER⑤.JPG', 'W', '777-300ER', 'ANA-B77W-2', 'ANA-B77W-1 ANA-B788-2 ANA-B789-1 ANA-B789-2 ANA-B78X-1'),
    ('ana-economy-777', 'ANA B777-300ER⑥.JPG', 'Y', '777-300ER', 'ANA-B77W-2', 'ANA-B77W-1'),
    ('ana-economy-787', 'JA840A economy seating 2026-05-16.jpg', 'Y', '787-8', 'ANA-B788-1 ANA-B788-2', 'ANA-B789-1 ANA-B789-2 ANA-B78X-1'),
    ('ana-economy-737', 'ANA B737-800 Newseat.JPG', 'Y', '737-800', 'ANA-B738-1', ''),
    ('ryr', 'Interior Ryanair.jpeg', 'S', '737-800', 'RYR-B738-1', 'RYR-B38M-1'),
    ('aal-first', 'American’s first 737 Max (23864024057).jpg', 'F', '737 MAX 8', 'AAL-B38M-1', 'AAL-B738-1 AAL-A319-1 AAL-A319-2 AAL-A320-1 AAL-A321-1 AAL-A21N-1'),
    ('aal-extra', 'American’s first 737 Max (24856280448).jpg', 'P', '737 MAX 8', 'AAL-B38M-1', 'AAL-B738-1 AAL-A319-1 AAL-A319-2 AAL-A320-1 AAL-A321-1 AAL-A21N-1'),
    ('aal-main', 'American Airlines Airbus A321neo economy cabin 2.jpg', 'Y', 'A321neo', 'AAL-A21N-1', 'AAL-A319-1 AAL-A319-2 AAL-A320-1 AAL-A321-1 AAL-B738-1 AAL-B38M-1'),
]
MONTHS = 'January February March April May June July August September October November December'.split()


def get(url):
    for wait in (0, 15, 45):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30, context=TLS) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
    raise SystemExit('Commons is asking for fewer requests. Try again later.')


def plain(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def when(s):
    """'2016-04-29 13:26' or 'Taken on 12 April 2022' to 'April 2016'."""
    if m := re.search(r'\b(20\d\d)-(\d\d)', s):
        return f'{MONTHS[int(m[2]) - 1]} {m[1]}'
    m = re.search(rf'({"|".join(MONTHS)})\s+(?:\d+, )?(20\d\d)', s)
    assert m, f'no date in {s!r}'
    return f'{m[1]} {m[2]}'


def details(titles):
    q = dict(action='query', format='json', prop='imageinfo', iiprop='extmetadata|url', iiurlwidth=960,
             iiextmetadatafilter='LicenseShortName|LicenseUrl|Artist|DateTimeOriginal', iiextmetadatalanguage='en', titles='|'.join('File:' + t for t in titles))
    d = json.loads(get('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(q)))
    return {p['title'][5:]: p['imageinfo'][0] for p in d['query']['pages'].values()}


def main():
    titles = [p[1] for p in PICKS]
    info = {}
    for i in range(0, len(titles), 25):
        info |= details(titles[i:i + 25])
        time.sleep(2)
    out = []
    for name, title, cabin, on, same, near in PICKS:
        i = info[title]
        m = {k: plain(v.get('value')) for k, v in i['extmetadata'].items()}
        assert OPEN.match(m['LicenseShortName']), (title, m['LicenseShortName'])
        file = ROOT / 'photos' / f'{name}.jpg'
        if not file.exists():
            file.write_bytes(get(i['thumburl']))
            if shutil.which('sips'):        # on a Mac, make each one small enough to load quickly
                subprocess.run(['sips', '--resampleWidth', '820', '-s', 'formatOptions', '55', str(file)], check=True, capture_output=True)
            time.sleep(1)
        out.append(dict(file=file.name, cab=cabin, on=on, same=same.split(), near=near.split(), date=when(m['DateTimeOriginal']),
                        by=re.sub(r' from Washington.*| \( talk.*', '', m['Artist']), lic=m['LicenseShortName'], licurl=m.get('LicenseUrl', ''), page=i['descriptionurl']))
    (ROOT / 'data' / 'photos.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'{len(out)} photos')


if __name__ == '__main__':
    main()
