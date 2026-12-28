"""Download the public source files into downloads/ (about 340 MB). Skips anything already there."""
import html, re, subprocess, tempfile, urllib.parse, zipfile
from pathlib import Path

from common import DOWNLOADS, MONTHS, YEARS

FLIGHTS = 'https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_{}.zip'
INVENTORY = 'https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEH&QO_fu146_anzr=Nv4%20Pn44vr4%20Sv0n0pvny'
FIELDS = ('YEAR CARRIER MANUFACTURE_YEAR SERIAL_NUMBER TAIL_NUMBER AIRCRAFT_STATUS OPERATING_STATUS '
          'NUMBER_OF_SEATS MODEL ACQUISITION_DATE UNIQUE_CARRIER').split()
OTHERS = {'aircraft.csv.gz': 'https://raw.githubusercontent.com/wiedehopf/tar1090-db/csv/aircraft.csv.gz',
          'airports.csv': 'https://davidmegginson.github.io/ourairports-data/airports.csv',
          'states-10m.json': 'https://cdn.jsdelivr.net/npm/us-atlas@3.0.1/states-10m.json'}


def curl(*a):
    return subprocess.run(['curl', '-fsSL', '-m', '300', *a], capture_output=True, check=True).stdout


def save(url, path, *extra):
    part = path.with_suffix(path.suffix + '.part')
    curl(*extra, '-o', str(part), url)
    if path.suffix == '.zip' and not zipfile.is_zipfile(part):
        part.unlink()
        raise RuntimeError(f'{path.name}: the site sent something that is not a zip')
    part.rename(path)


def inventory(year, path):
    """The inventory only comes through a web form, so load the form and send it back filled in."""
    with tempfile.TemporaryDirectory() as t:
        jar, body = f'{t}/jar', Path(t) / 'body'
        page = curl('-c', jar, INVENTORY).decode(errors='replace')
        form = {}
        for tag in re.findall(r'<input[^>]*type="hidden"[^>]*>', page):
            n, v = re.search(r'name="([^"]*)"', tag), re.search(r'value="([^"]*)"', tag)
            if n:
                form[n[1]] = html.unescape(v[1]) if v else ''
        form |= {'cboGeography': 'All', 'cboYear': year, 'cboPeriod': 'All', 'btnDownload': 'Download', 'chkDownloadZip': 'on'}
        form |= {f: 'on' for f in FIELDS}
        body.write_text(urllib.parse.urlencode(form))
        save(INVENTORY, path, '-b', jar, '-c', jar, '-e', INVENTORY, '--data', f'@{body}')


def attempt(path, get):
    if path.exists():
        return
    for left in (2, 1, 0):      # the DOT site often fails once and then works
        try:
            get()
            return print('got', path.name, flush=True)
        except (RuntimeError, subprocess.CalledProcessError):
            if not left:
                raise


if __name__ == '__main__':
    DOWNLOADS.mkdir(exist_ok=True)
    for m in MONTHS:
        p = DOWNLOADS / f'flights-{m}.zip'
        attempt(p, lambda: save(FLIGHTS.format(m), p))
    for y in YEARS:
        p = DOWNLOADS / f'inventory-{y}.zip'
        attempt(p, lambda: inventory(y, p))
    for name, url in OTHERS.items():
        p = DOWNLOADS / name
        attempt(p, lambda: save(url, p))
