"""Download the public source files into downloads/ (about 340 MB). Skips anything already there."""
import html, re, subprocess, tempfile, urllib.parse, zipfile
from pathlib import Path

from common import DOWNLOADS, MONTHS, YEARS

FLIGHTS = 'https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_{}.zip'
INVENTORY = 'https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEH&QO_fu146_anzr=Nv4%20Pn44vr4%20Sv0n0pvny'
FIELDS = ('YEAR CARRIER MANUFACTURE_YEAR SERIAL_NUMBER TAIL_NUMBER AIRCRAFT_STATUS OPERATING_STATUS '
          'NUMBER_OF_SEATS MODEL ACQUISITION_DATE UNIQUE_CARRIER').split()
ABROAD = 'https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FJE&QO_fu146_anzr=Nv4%20Pn44vr45'
ABROAD_FIELDS = ('DEPARTURES_SCHEDULED DEPARTURES_PERFORMED SEATS PASSENGERS UNIQUE_CARRIER CARRIER_NAME ORIGIN ORIGIN_CITY_NAME ORIGIN_COUNTRY '
                 'DEST DEST_CITY_NAME DEST_COUNTRY AIRCRAFT_TYPE AIRCRAFT_CONFIG YEAR MONTH CLASS').split()
OTHERS = {'aircraft-types.csv': 'https://www.transtats.bts.gov/Download_Lookup.asp?Y11x72=Y_NVePeNSg_glcR',
          'aircraft.csv.gz': 'https://raw.githubusercontent.com/wiedehopf/tar1090-db/csv/aircraft.csv.gz'}


def curl(*a):
    return subprocess.run(['curl', '-fsSL', '-m', '300', *a], capture_output=True, check=True).stdout


def save(url, path, *extra):
    part = path.with_suffix(path.suffix + '.part')
    curl(*extra, '-o', str(part), url)
    if path.suffix == '.zip' and not zipfile.is_zipfile(part):
        part.unlink()
        raise RuntimeError(f'{path.name}: the site sent something that is not a zip')
    part.rename(path)


def form(url, fields, year, path):
    """Some tables only come through a web form, so load the form and send it back filled in."""
    with tempfile.TemporaryDirectory() as t:
        jar, body = f'{t}/jar', Path(t) / 'body'
        page = curl('-c', jar, url).decode(errors='replace')
        sent = {}
        for tag in re.findall(r'<input[^>]*type="hidden"[^>]*>', page):
            n, v = re.search(r'name="([^"]*)"', tag), re.search(r'value="([^"]*)"', tag)
            if n:
                sent[n[1]] = html.unescape(v[1]) if v else ''
        sent |= {'cboGeography': 'All', 'cboYear': year, 'cboPeriod': 'All', 'btnDownload': 'Download', 'chkDownloadZip': 'on'}
        sent |= {f: 'on' for f in fields}
        body.write_text(urllib.parse.urlencode(sent))
        save(url, path, '-b', jar, '-c', jar, '-e', url, '--data', f'@{body}')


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
        attempt(p, lambda: form(INVENTORY, FIELDS, y, p))
    p = DOWNLOADS / 'abroad-2026.zip'
    attempt(p, lambda: form(ABROAD, ABROAD_FIELDS, 2026, p))
    for name, url in OTHERS.items():
        p = DOWNLOADS / name
        attempt(p, lambda: save(url, p))
