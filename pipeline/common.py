"""Shared readers for the public files the pipeline downloads."""
import csv, gzip, io, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOWNLOADS, DATA = ROOT / 'downloads', ROOT / 'data'
MONTHS = range(1, 11)               # January to October 2026
YEARS = (2023, 2024, 2025)          # inventories; Delta's used planes joined in 2022 and 2023


def tail(s):
    s = s.strip().upper()
    return s if not s or s[0] == 'N' else 'N' + s


def flights(month):
    """Rows of one month of the DOT on-time file."""
    z = zipfile.ZipFile(DOWNLOADS / f'flights-{month}.zip')
    name = next(n for n in z.namelist() if n.endswith('.csv'))
    yield from csv.DictReader(io.TextIOWrapper(z.open(name), 'latin-1'))


def inventory(year):
    """DOT Schedule B-43: every plane each airline owns, with its seat count."""
    z = zipfile.ZipFile(DOWNLOADS / f'inventory-{year}.zip')
    name = next(n for n in z.namelist() if 'B43' in n)
    yield from csv.DictReader(io.TextIOWrapper(z.open(name), 'latin-1'))


def aircraft():
    """tail -> (type code, long name)"""
    with gzip.open(DOWNLOADS / 'aircraft.csv.gz', 'rt', errors='replace') as f:
        return {r[1]: (r[2], r[4]) for r in csv.reader(f, delimiter=';') if len(r) > 5 and r[1]}
