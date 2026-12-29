"""Airlines, plane names, and the government's seat counts by tail number. Writes data/names.json and data/tails.json."""
import json

from common import DATA, inventory, tail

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
SKW OO SkyWest|RPA YX Republic|ENY MQ Envoy|JIA OH PSA|EDV 9E Endeavor|QXE QX Horizon|PDT PT Piedmont|GJS G7 GoJet|JZA QK Jazz|APJ MM Peach|SKY BC Skymark|AKJ QP Akasa Air|TOM BY TUI|VJC VJ VietJet
DWI DM Arajet|POE PD Porter|SJX JX Starlux|TZP ZG Zipair|APZ YP Air Premia|BWA BW Caribbean Airlines|OCN 4Y Discover|FJI FJ Fiji Airways|FBU BF French bee|NBT N0 Norse Atlantic|DJT B0 La Compagnie|THT TN Air Tahiti Nui|JNA LJ Jin Air
JJA 7C Jeju Air|CAY KX Cayman Airways|RZO S4 Azores Airlines|SKU H2 Sky Airline|MXY MX Breeze|FLE F8 Flair|LVL LL Level|EDW WK Edelweiss|CSC 3U Sichuan Airlines|UZB HY Uzbekistan Airways|ASL JU Air Serbia|NOS NO Neos|BMA 2T BermudAir
ASH YV Mesa|UCA C5 CommuteAir'''
# second callsigns these airlines use for planes painted, sold and seated as their own, then regional partners that fly for only one airline
ALIAS = {'SHT': 'BAW', 'CFE': 'BAW', 'RUK': 'RYR', 'AKX': 'ANA', 'ENY': 'AAL', 'JIA': 'AAL', 'PDT': 'AAL', 'EDV': 'DAL', 'QXE': 'ASA', 'GJS': 'UAL', 'UCA': 'UAL', 'ASH': 'UAL', 'JZA': 'ACA', 'TAM': 'LAN'}
# the government files a few under old or invented codes, and some brands under one code per country
FILED = {'P3': 'POE', '4C': 'LAN', 'XL': 'LAN', 'LP': 'LAN', 'TA': 'AVA', 'LR': 'AVA', '2K': 'AVA', 'N3': 'VOI', 'Q6': 'VOI', 'Z0': 'NBT', '07Q': 'FLE', 'H8': 'SKU', '5D': 'AMX', '8R': 'EDW', 'NOS': 'NOS', 'HA': 'ASA'}
TYPES = '''
A19N Airbus A319neo|A20N Airbus A320neo|A21N Airbus A321neo|A306 Airbus A300|A310 Airbus A310|A318 Airbus A318|A319 Airbus A319|A320 Airbus A320|A321 Airbus A321|A330 Airbus A330|A332 Airbus A330-200|A333 Airbus A330-300
A337 Airbus Beluga|A338 Airbus A330-800|A339 Airbus A330-900|A342 Airbus A340-200|A343 Airbus A340-300|A345 Airbus A340-500|A346 Airbus A340-600|A359 Airbus A350-900|A35K Airbus A350-1000|A388 Airbus A380|BCS1 Airbus A220-100|BCS3 Airbus A220-300
B37M Boeing 737 MAX 7|B38M Boeing 737 MAX 8|B39M Boeing 737 MAX 9|B3XM Boeing 737 MAX 10|B712 Boeing 717|B733 Boeing 737-300|B734 Boeing 737-400|B735 Boeing 737-500|B736 Boeing 737-600|B737 Boeing 737-700|B738 Boeing 737-800|B739 Boeing 737-900
B744 Boeing 747-400|B748 Boeing 747-8|B752 Boeing 757-200|B753 Boeing 757-300|B762 Boeing 767-200|B763 Boeing 767-300|B764 Boeing 767-400|B772 Boeing 777-200|B77L Boeing 777-200LR|B773 Boeing 777-300|B77W Boeing 777-300ER|B778 Boeing 777-8|B779 Boeing 777-9
B788 Boeing 787-8|B789 Boeing 787-9|B78X Boeing 787-10|E135 Embraer 135|E145 Embraer 145|E45X Embraer 145|E170 Embraer 170|E75L Embraer 175|E75S Embraer 175|E190 Embraer 190|E195 Embraer 195|E290 Embraer 190-E2|E295 Embraer 195-E2
CRJ2 Bombardier CRJ200|CRJ7 Bombardier CRJ700|CRJ9 Bombardier CRJ900|CRJX Bombardier CRJ1000|DH8A Dash 8-100|DH8B Dash 8-200|DH8C Dash 8-300|DH8D Dash 8 Q400|AT43 ATR 42|AT45 ATR 42|AT46 ATR 42|AT72 ATR 72|AT75 ATR 72|AT76 ATR 72
MD11 McDonnell Douglas MD-11|MD82 McDonnell Douglas MD-82|MD83 McDonnell Douglas MD-83|MD88 McDonnell Douglas MD-88|C919 Comac C919|AJ27 Comac C909|SU95 Sukhoi Superjet|F100 Fokker 100|SF34 Saab 340|C208 Cessna Caravan|B190 Beechcraft 1900'''
table = lambda s, n: [x.split(' ', n) for x in s.replace('\n', '|').split('|') if x]



def filed():
    """{the government's airline code: our airline}"""
    air = {b: ALIAS.get(a, a) for a, b, _ in table(AIRLINES, 2)}
    return {**air, **FILED}


def main():
    air = {a: [b, c] for a, b, c in table(AIRLINES, 2)}
    assert len({v[0] for v in air.values()}) == len(air), 'two airlines share a ticket code'
    names = dict(airlines=air, alias=ALIAS, types=dict(table(TYPES, 1)))
    (DATA / 'names.json').write_text(json.dumps(names, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
    print(len(air), 'airlines,', len(names['types']), 'plane types')

    us, tails = filed(), {}
    for r in inventory(2025):
        if r['CARRIER'] in us and float(r['NUMBER_OF_SEATS'] or 0):
            tails[tail(r['TAIL_NUMBER'])] = [int(float(r['NUMBER_OF_SEATS'])), r['MANUFACTURE_YEAR'], us[r['CARRIER']]]
    (DATA / 'tails.json').write_text(json.dumps(tails, separators=(',', ':')))
    print(len(tails), 'US planes with seat counts')


if __name__ == '__main__':
    main()
