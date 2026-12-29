"""The world map, airports, airlines and plane names. Writes data/world.json and data/tails.json.

There's no coastline file. The land is simply a dot for every known airfield on Earth.
"""
import csv, json

from common import DATA, DOWNLOADS, inventory, tail

# callsign prefix, ticket code, name
AIRLINES = '''
AAL AA American|AAR OZ Asiana|AAY G4 Allegiant|ABY G9 Air Arabia|ACA AC Air Canada|AEA UX Air Europa|AEE A3 Aegean|AFL SU Aeroflot|AFR AF Air France|AIC AI Air India
AMX AM Aeromexico|ANA NH ANA|ANZ NZ Air New Zealand|ARG AR Aerolineas Argentinas|ASA AS Alaska|AUA OS Austrian|AVA AV Avianca|AXB IX Air India Express|AXM AK AirAsia|AZU AD Azul
BAW BA British Airways|BEL SN Brussels Airlines|BTI BT airBaltic|CAL CI China Airlines|CCA CA Air China|CEB 5J Cebu Pacific|CES MU China Eastern|CFG DE Condor|CHH HU Hainan Airlines|CMP CM Copa
CPA CX Cathay Pacific|CSN CZ China Southern|CXA MF XiamenAir|DAH AH Air Algérie|DAL DL Delta|DLH LH Lufthansa|EIN EI Aer Lingus|ELY LY El Al|ETD EY Etihad|ETH ET Ethiopian
EVA BR EVA Air|EWG EW Eurowings|EXS LS Jet2|EZY U2 easyJet|FDB FZ flydubai|FFT F9 Frontier|FIN AY Finnair|GFA GF Gulf Air|GIA GA Garuda Indonesia|GLO G3 Gol
HAL HA Hawaiian|HVN VN Vietnam Airlines|IBE IB Iberia|ICE FI Icelandair|IGO 6E IndiGo|ITY AZ ITA Airways|JAL JL Japan Airlines|JBU B6 JetBlue|JST JQ Jetstar|KAC KU Kuwait Airways
KAL KE Korean Air|KLM KL KLM|KQA KQ Kenya Airways|LAN LA LATAM|LOT LO LOT Polish|MAS MH Malaysia Airlines|MEA ME Middle East Airlines|MSR MS EgyptAir|NOZ DY Norwegian|OMA WY Oman Air
PAL PR Philippine Airlines|PGT PC Pegasus|PIA PK Pakistan International|QFA QF Qantas|QTR QR Qatar Airways|RAM AT Royal Air Maroc|RJA RJ Royal Jordanian|ROU RV Air Canada Rouge|RYR FR Ryanair|SAA SA South African Airways
SAS SK SAS|SCX SY Sun Country|SIA SQ Singapore Airlines|SVA SV Saudia|SWA WN Southwest|SWR LX Swiss|TAP TP TAP Air Portugal|TAR TU Tunisair|TGW TR Scoot|THA TG Thai Airways
THY TK Turkish Airlines|TRA HV Transavia|TSC TS Air Transat|TVF TO Transavia France|UAE EK Emirates|UAL UA United|VIR VS Virgin Atlantic|VIV VB Viva|VLG VY Vueling|VOE V7 Volotea
VOI Y4 Volaris|VOZ VA Virgin Australia|WIF WF Widerøe|WJA WS WestJet|WZZ W6 Wizz Air|EJU EC easyJet Europe|EZS DS easyJet Switzerland|TAM JJ LATAM Brasil
SKW OO SkyWest|RPA YX Republic|ENY MQ Envoy|JIA OH PSA|EDV 9E Endeavor|QXE QX Horizon|PDT PT Piedmont|GJS G7 GoJet|JZA QK Jazz|APJ MM Peach|SKY BC Skymark|AKJ QP Akasa Air|TOM BY TUI|VJC VJ VietJet'''
# second callsigns these airlines use for planes painted, sold and seated as their own
ALIAS = {'SHT': 'BAW', 'CFE': 'BAW', 'RUK': 'RYR', 'AKX': 'ANA'}
TYPES = '''
A19N Airbus A319neo|A20N Airbus A320neo|A21N Airbus A321neo|A306 Airbus A300|A310 Airbus A310|A318 Airbus A318|A319 Airbus A319|A320 Airbus A320|A321 Airbus A321|A332 Airbus A330-200|A333 Airbus A330-300
A337 Airbus Beluga|A338 Airbus A330-800|A339 Airbus A330-900|A342 Airbus A340-200|A343 Airbus A340-300|A345 Airbus A340-500|A346 Airbus A340-600|A359 Airbus A350-900|A35K Airbus A350-1000|A388 Airbus A380|BCS1 Airbus A220-100|BCS3 Airbus A220-300
B37M Boeing 737 MAX 7|B38M Boeing 737 MAX 8|B39M Boeing 737 MAX 9|B3XM Boeing 737 MAX 10|B712 Boeing 717|B733 Boeing 737-300|B734 Boeing 737-400|B735 Boeing 737-500|B736 Boeing 737-600|B737 Boeing 737-700|B738 Boeing 737-800|B739 Boeing 737-900
B744 Boeing 747-400|B748 Boeing 747-8|B752 Boeing 757-200|B753 Boeing 757-300|B762 Boeing 767-200|B763 Boeing 767-300|B764 Boeing 767-400|B772 Boeing 777-200|B77L Boeing 777-200LR|B773 Boeing 777-300|B77W Boeing 777-300ER|B778 Boeing 777-8|B779 Boeing 777-9
B788 Boeing 787-8|B789 Boeing 787-9|B78X Boeing 787-10|E135 Embraer 135|E145 Embraer 145|E45X Embraer 145|E170 Embraer 170|E75L Embraer 175|E75S Embraer 175|E190 Embraer 190|E195 Embraer 195|E290 Embraer 190-E2|E295 Embraer 195-E2
CRJ2 Bombardier CRJ200|CRJ7 Bombardier CRJ700|CRJ9 Bombardier CRJ900|CRJX Bombardier CRJ1000|DH8A Dash 8-100|DH8B Dash 8-200|DH8C Dash 8-300|DH8D Dash 8 Q400|AT43 ATR 42|AT45 ATR 42|AT46 ATR 42|AT72 ATR 72|AT75 ATR 72|AT76 ATR 72
MD11 McDonnell Douglas MD-11|MD82 McDonnell Douglas MD-82|MD83 McDonnell Douglas MD-83|MD88 McDonnell Douglas MD-88|C919 Comac C919|AJ27 Comac C909|SU95 Sukhoi Superjet|F100 Fokker 100|SF34 Saab 340|C208 Cessna Caravan|B190 Beechcraft 1900'''
table = lambda s, n: [x.split(' ', n) for x in s.replace('\n', '|').split('|') if x]

STEP, SOUTH, NORTH, ACROSS = .1, -57, 79, 3600      # degrees, and how many steps go around the world


def dots(pts):
    """Airfields snapped to a tenth of a degree, as the gaps between them reading west to east, south to north."""
    cells = sorted({int((y - SOUTH) / STEP) * ACROSS + int((x + 180) / STEP) % ACROSS for x, y in pts})
    return [b - a for a, b in zip([0] + cells, cells)]


def main():
    with open(DOWNLOADS / 'airports.csv', encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r['type'] not in ('closed', 'heliport')]
    here = lambda r: (float(r['longitude_deg']), float(r['latitude_deg']))
    pts = [here(r) for r in rows if SOUTH < float(r['latitude_deg']) < NORTH]
    ports = [[r['iata_code'], r['municipality'] or r['name'], r['name'], round(here(r)[1], 4), round(here(r)[0], 4), r['iso_country'], {'large_airport': 2, 'medium_airport': 1}.get(r['type'], 0)]
             for r in rows if r['iata_code'] and r['scheduled_service'] == 'yes']
    air = {a: [b, c] for a, b, c in table(AIRLINES, 2)}
    assert len({v[0] for v in air.values()}) == len(air), 'two airlines share a ticket code'
    land = dots(pts)
    out = dict(land=land, airports=sorted(ports), airlines=air, alias=ALIAS, types=dict(table(TYPES, 1)))
    s = json.dumps(out, separators=(',', ':'), ensure_ascii=False)
    (DATA / 'world.json').write_text(s, encoding='utf-8')
    print(len(pts), 'airfields,', len(land), 'dots,', len(ports), 'airports,', len(air), 'airlines,', len(s) // 1024, 'KB')

    us, tails = {'DL': 'DAL', 'UA': 'UAL', 'AA': 'AAL', 'WN': 'SWA'}, {}
    for r in inventory(2025):
        if r['CARRIER'] in us and r['NUMBER_OF_SEATS']:
            tails[tail(r['TAIL_NUMBER'])] = [int(float(r['NUMBER_OF_SEATS'])), r['MANUFACTURE_YEAR'], us[r['CARRIER']]]
    (DATA / 'tails.json').write_text(json.dumps(tails, separators=(',', ':')))
    print(len(tails), 'US planes with seat counts')


if __name__ == '__main__':
    main()
