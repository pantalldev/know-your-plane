"""Every cabin layout, typed in from the airlines' own seat maps and checked against their own seat counts.

A cabin is (code, seats, letters, rows). Letters are split at the aisles: "ABC DEFG HJK".
Rows are "20-22 23:ABC 24-30e:DG": no letters means the whole row, o or e means odd or even rows only.
"""
import json, re
from common import DATA

READ = '2026-12-28'       # Delta to ANA; the rest were read a day later
OUT, SEEN = [], {}
AIR = {
 'DAL': dict(name='Delta', cab=dict(D='Delta One', W='Delta Premium Select', F='Delta First', C='Delta Comfort', M='Delta Main'), url='https://www.delta.com/us/en/aircraft/'),
 'UAL': dict(name='United', cab=dict(F='United First', J='United Polaris', W='Premium Plus', P='Economy Plus', Y='Economy'), url='https://www.united.com/en/us/fly/company/aircraft/'),
 'AAL': dict(name='American', cab=dict(Q='Flagship Suite Preferred', F='First', J='Business', W='Premium Economy', P='Main Cabin Extra', Y='Main Cabin'), url='https://www.aa.com/web/i18n/travel-info/experience/planes/planes.html'),
 'SWA': dict(name='Southwest', cab=dict(X='Extra Legroom', P='Preferred', Y='Standard'), url='https://www.southwest.com/seats'),
 'BAW': dict(name='British Airways', cab=dict(F='First', J='Club World', W='World Traveller Plus', Y='World Traveller', S='Club Europe and Euro Traveller'), url='https://www.britishairways.com/content/information/seating/seat-maps'),
 'RYR': dict(name='Ryanair', cab=dict(S='Every seat'), url='https://help.ryanair.com/hc/en-us/articles/31352078107921-Seat-Information'),
 'DLH': dict(name='Lufthansa', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy', S='Business and Economy'), url='https://www.lufthansa.com/us/en/'),
 'UAE': dict(name='Emirates', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.emirates.com/us/english/experience/seating-charts/'),
 'SIA': dict(name='Singapore Airlines', cab=dict(F='Suites and First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.singaporeair.com/content/dam/sia/web-assets/pdfs/flying-withus/our-story/'),
 'ANA': dict(name='ANA', cab=dict(F='First', J='Business', P='Premium Class', W='Premium Economy', Y='Economy'), url='https://www.ana.co.jp/en/us/'),
 'AFR': dict(name='Air France', cab=dict(F='La Première', J='Business', W='Premium', Y='Economy', S='Business and Economy'), url='https://wwws.airfrance.us/information/prepare/nos-avions/'),
 'KLM': dict(name='KLM', cab=dict(J='World Business Class', W='Premium Comfort', P='Economy Comfort', Y='Economy', S='Business and Economy'), url='https://www.klm.com/information/travel-class-extra-options/aircraft-types/'),
 'VIR': dict(name='Virgin Atlantic', cab=dict(J='Upper Class', W='Premium', P='Economy Delight', Y='Economy'), url='https://www.virginatlantic.com/en-US/experience/meet-our-fleet'),
 'ASA': dict(name='Alaska', cab=dict(F='First', P='Premium Class', Y='Main Cabin'), url='https://www.alaskaair.com/content/travel-info/our-aircraft/'),
 'JBU': dict(name='JetBlue', cab=dict(J='Mint', P='EvenMore', Y='Core'), url='https://www.jetblue.com/flying-with-us/our-planes/'),
 'FFT': dict(name='Frontier', cab=dict(Y='Every seat'), url='https://www.flyfrontier.com/travel/travel-info/seating-info/'),
 'AAY': dict(name='Allegiant', cab=dict(Y='Every seat'), url='https://newsroom.allegiantair.com/press-releases/press-release-details/2026/ALLEGIANT-TRAVEL-COMPANY-FOURTH-QUARTER-AND-FULL-YEAR-2025-FINANCIAL-RESULTS/'),
 'ACA': dict(name='Air Canada', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.aircanada.com/'),
 'QFA': dict(name='Qantas', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.qantas.com/en-us/onboard/fleet'),
 'ANZ': dict(name='Air New Zealand', cab=dict(F='Business Premier Luxe', J='Business Premier', W='Premium Economy', Y='Economy'), url='https://www.airnewzealand.com/'),
 'CPA': dict(name='Cathay Pacific', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.cathaypacific.com/cx/en_US/flying-with-us/aircraft-and-fleet/'),
 'KAL': dict(name='Korean Air', cab=dict(F='First', J='Prestige', W='Premium', Y='Economy'), url='https://www.koreanair.com/contents/plan-your-travel/in-flight-experience/fleet'),
 'JAL': dict(name='Japan Airlines', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.jal.co.jp/jp/en/aircraft/conf/'),
 'EVA': dict(name='EVA Air', cab=dict(J='Royal Laurel', W='Premium Economy', Y='Economy'), url='https://www.evaair.com/en-us/fly-prepare/'),
 'CAL': dict(name='China Airlines', cab=dict(J='Premium Business', W='Premium Economy', Y='Economy'), url='https://www.china-airlines.com/us/en/'),
 'SJX': dict(name='Starlux', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.starlux-airlines.com/en-US/experience/walk-into-starlux/our-fleet'),
 'PAL': dict(name='Philippine Airlines', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.philippineairlines.com/us/en/'),
 'AIC': dict(name='Air India', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.airindia.com/'),
 'EIN': dict(name='Aer Lingus', cab=dict(J='Business', Y='Economy'), url='https://www.aerlingus.com/experience/our-aircraft/'),
 'QTR': dict(name='Qatar Airways', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.qatarairways.com/'),
 'ETD': dict(name='Etihad', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.etihad.com/en/plan/fly-with-etihad/our-fleet'),
 'THY': dict(name='Turkish Airlines', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://investor.turkishairlines.com/en/financial-and-operational/fleet'),
 'ETH': dict(name='Ethiopian', cab=dict(J='Cloud Nine', Y='Economy'), url='https://www.ethiopianairlines.com/explore/fleet/seat-map'),
 'SWR': dict(name='Swiss', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://newsroom.swiss.com/en/'),
 'AUA': dict(name='Austrian', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.austrian.com/us/en/aircraft-fleet'),
 'SAS': dict(name='SAS', cab=dict(J='Business', W='Plus', Y='Go'), url='https://www.sasgroup.net/newsroom/press-releases/'),
 'LOT': dict(name='LOT Polish', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.lot.com/us/en/explore/about-lot/fleet/'),
 'ITY': dict(name='ITA Airways', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://www.ita-airways.com/us/en/world-of-ita-airways/discover-ita-airways/fleet/long-haul'),
 'IBE': dict(name='Iberia', cab=dict(F='First', J='Business', W='Premium Economy', Y='Economy'), url='https://grupo.iberia.com/fleet'),
 'ICE': dict(name='Icelandair', cab=dict(J='Saga Premium', Y='Economy'), url='https://www.icelandair.com/about/our-fleet/'),
 'CMP': dict(name='Copa', cab=dict(J='Business', Y='Economy'), url='https://www.copaair.com/en-us/travel-experience/our-fleet/'),
}


def parse(tpl, spec):
    """{row: letters}, refusing letters outside the template and any seat given twice."""
    out = {}
    for tok in spec.split():
        which, _, ls = tok.partition(':')
        ls = ls or tpl.replace(' ', '')
        for part in which.split(','):
            a, b, odd = re.fullmatch(r'(\d+)(?:-(\d+))?([oe]?)', part).groups()
            for n in range(int(a), int(b or a) + 1):
                if odd and (n % 2 == 1) != (odd == 'o'):
                    continue
                have = out.setdefault(n, '')
                assert not set(have) & set(ls) and set(ls) <= set(tpl), (tpl, tok, n)
                out[n] = have + ls
    return out


def add(air, typ, ver, cabins, url='', exits=(), up=(), id=None, counted=False, **more):
    """cabins on the main deck, `up` on the upper one. counted: the airline gives a map but no count to check it with."""
    SEEN[air, typ] = SEEN.get((air, typ), 0) + 1
    y = dict(id=id or f'{air}-{typ}-{SEEN[air, typ]}', air=air, type=typ, ver=ver, url=AIR[air]['url'] + url, seats=[], exits=list(exits))
    tot, decks = {}, []
    for name, deck in (('Upper deck', up), ('Main deck', cabins)):
        rows = {}
        for c, want, *plan in deck:
            assert c in AIR[air]['cab'], (air, c)
            if plan:
                got = 0
                for n, ls in parse(*plan).items():
                    got += len(ls)
                    row = rows.setdefault(n, [plan[0], {}])
                    assert row[0] == plan[0] and not set(row[1]) & set(ls), (y['id'], n)
                    row[1].update(dict.fromkeys(ls, c))
                want = got if want is None else want
                assert got == want, f"{y['id']} {ver} {c}: map has {got}, airline says {want}"
            tot[c] = tot.get(c, 0) + want
        if rows:
            draw = [[n, ' '.join(''.join(l if l in z else '.' for l in grp) for grp in t.split()),
                     ' '.join(''.join(z.get(l, '.') for l in grp) for grp in t.split())] for n, (t, z) in sorted(rows.items())]
            decks.append([name if up else '', draw])
    y['seats'] = [[c, tot[c]] for c in AIR[air]['cab'] if c in tot]      # front of the plane first
    y['ver'] = ver.replace('#', str(sum(tot.values())))
    y['decks'] = decks
    if any(' ' in r[1].strip() and r[1].count(' ') > 1 for _, d in decks for r in d):
        y['wide'] = 1
    if counted:
        y['counted'] = 1
    y.update({k: v for k, v in more.items() if v not in (None, '')})
    OUT.append(y)


# ---------- Delta ----------
def dl(id, typ, ver, url, cabins, exits, pitch, width, **k):
    add('DAL', typ, ver, cabins, url, exits, id=id, pitch=pitch, width=width, **k)


S3, S2, F4 = 'ABC DEF', 'AB CDE', 'AB CD'
LR, L_R = dict(front='L', back='LR'), dict(front='L', back='R')
ALL = ['Wi-Fi', 'USB', 'outlet', 'screen', 'live TV']
FCM = lambda p, w: (dict(zip('FCM', p)), dict(zip('FCM', w)))
WIDE = lambda d, m='31–32': dict(D=d, W='38', C='34', M=m)
dl('739', 'B739', '20 in First, 180 seats (739)', 'boeing/737-900er', [('F', 20, F4, '1-5'), ('C', 27, S3, '10:ABC 11-14'), ('M', 133, S3, '15-19 20:BCDE 21-36 37:DEF')], (19, 20), *FCM(('37', '33–34', '30–31'), ('20.9', '17.3', '17.3')), lav=LR, am=[ALL] * 3)
dl('73J', 'B739', '12 in First, 180 seats (73J)', 'boeing/737-900er', [('F', 12, F4, '1-3'), ('C', 6, S3, '10'), ('M', 162, S3, '11-37')], (20, 21), *FCM(('45', '34', '31–32'), ('21', '17.3', '17.3')), lav=LR, am=[['USB', 'outlet', 'screen'], ['USB', 'screen'], ['USB', 'screen']])
dl('73R', 'B739', '12 in First, 173 seats (73R)', 'boeing/737-900er', [('F', 12, F4, '1-3'), ('C', 24, S3, '10-13'), ('M', 137, S3, '14-28 29:ABCDE 30-36')], (20, 21, 30), *FCM(('37', '34', '31–32'), ('20.9', '17.3', '17.3')), lav=LR, am=[['Wi-Fi']] * 3)
dl('221', 'BCS1', '', 'airbus/a220-100', [('F', 12, F4, '1-3'), ('C', 20, S2, '10-13'), ('M', 77, S2, '14 15:ABCD 16-28 29:CDE')], (15,), *FCM(('37', '33', '30–32'), ('20.5', '18.6', '18.6')))
dl('223', 'BCS3', '', 'airbus/a220-300', [('F', 12, F4, '1-3'), ('C', 43, S2, '10-16 17:BCD 18'), ('M', 75, S2, '19-33')], (17,), *FCM(('37', '33–34', '31–32'), ('20.5', '18.6', '18.6')), lav=LR, am=[ALL] * 3)
dl('319', 'A319', '', 'airbus/a319', [('F', 12, F4, '1-3'), ('C', 24, S3, '10-13'), ('M', 96, S3, '14-29')], (15,), *FCM(('35–37', '33', '30–31'), ('21', '18', '18')))
dl('320', 'A320', '', 'airbus/a320', [('F', 16, F4, '1-4'), ('C', 18, S3, '10-12'), ('M', 123, S3, '13-32 33:DEF')], (15, 16), *FCM(('35–36', '34', '30–31'), ('21', '18', '18')), lav=L_R, am=[ALL] * 3)
dl('321', 'A321', '', 'airbus/a321', [('F', 20, F4, '1-5'), ('C', 35, S3, '10-12 13:ABCEF 14-15'), ('M', 136, S3, '16-24 25:DEF 26:BCDE 27-38 39:ABC')], (13, 26), *FCM(('35–37', '31–34', '30–31'), ('20.9', '18', '18')))
dl('3NE', 'A21N', '20 in First, 194 seats', 'airbus/a321-neo', [('F', 20, F4, '1-5'), ('C', 60, S3, '10-11:DEF 12-20'), ('M', 114, S3, '21-39')], (19, 20), *FCM(('37', '33–34', '31'), ('21', '18', '18')))
dl('3NE44', 'A21N', '44 in First, 164 seats', 'airbus/a321-neo', [('F', 44), ('C', 54), ('M', 66)], (), *FCM(('38', '34', '31–32'), ('21', '18', '18')))
dl('717', 'B712', '', 'boeing/717', [('F', 12, F4, '1-3'), ('C', 25, S2, '10-14'), ('M', 73, S2, '15-19 20:BCD 21-29')], (19, 20), *FCM(('37', '33', '30–31'), ('19.6', '18.1', '18.1')), lav=LR, am=[ALL[:3]] * 3)
dl('738', 'B738', '', 'boeing/737-800', [('F', 16, F4, '1-4'), ('C', 54, S3, '10-18'), ('M', 90, S3, '19-33')], (17, 18), *FCM(('38–39', '33–34', '31'), ('20.9', '17.3', '17.3')), lav=LR, am=[ALL] * 3)
C757 = '15-16 17:ABC 18:DE '
dl('75D', 'B752', '199 seats, 35 in Comfort (75D, 75H)', 'boeing/757-200', [('F', 20, F4, '1-5'), ('C', 35, S3, C757 + '19-21'), ('M', 144, S3, '22-45')], (18, 26, 27), *FCM(('36–37', '33–34', '30–32'), ('20.9', '17.2–17.3', '17.2–17.3')))
dl('75G', 'B752', '193 seats, 53 in Comfort (75G)', 'boeing/757-200', [('F', 20, F4, '1-5'), ('C', 53, S3, C757 + '19-24'), ('M', 120, S3, '25-44')], (18, 36), *FCM(('36–37', '33–34', '31'), ('20.9', '17.3', '17.3')))
dl('75S', 'B752', '168 seats, lie-flat beds at the front (75S)', 'boeing/757-200', [('D', 16, F4, '1-4'), ('C', 44, S3, '18:DE 19-25'), ('M', 108, S3, '26-33 34:ABC 35:DEF 36-44')], (18, 36), dict(D='76 (bed)', C='35', M='30–32'), dict(D='19', C='17.3', M='17.1'))
dl('75Y', 'B753', '', 'boeing/757-300', [('F', 24, F4, '1-6'), ('C', 38, S3, '14:DE 15-20'), ('M', 172, S3, '21-27 28:BCDE 29-49')], (14, 27, 28, 41), *FCM(('37–38', '33–34', '30–31'), ('20.9', '17.3', '17.3')))
W7 = 'AB CDE FG'
dl('76K', 'B763', '216 seats, with Premium Select (76K)', 'boeing/767-300er', [('D', 26, 'A BC D', '1-6 7:BC'), ('W', 18, 'AB CD EF', '20-22'), ('C', 29, W7, '30-32 33-34:ABFG'), ('M', 143, W7, '35-54 55:CDE')], (33, 34), WIDE('77 (bed)'), dict(D='20.5', W='19', C='18.1', M='18.1'))
dl('76L', 'B763', '211 seats, no Premium Select (76L)', 'boeing/767-300er', [('D', 36, 'A BC D', '1-9'), ('C', 32, W7, '16:CDE 17-19 20-21:ABFG'), ('M', 143, W7, '22-41 42:CDE')], (20, 21), dict(D='77 (bed)', C='34', M='31–32'), dict(D='20.5', C='18.1', M='18.1'))
dl('764', 'B764', '', 'boeing/767-400er', [('D', 34, 'A BC D', '1-8 9:AD'), ('W', 20, 'AB CD EF', '20-22 23:CD'), ('C', 28, W7, '30-33'), ('M', 156, W7, '34-38 39-40:CDE 41-56 57:CDE')], (40, 41), WIDE('77 (bed)'), dict(D='20', W='19.5', C='18.1', M='18.1'))
A330, W330 = 'AB CDFG HJ', 'AB CDG HJ'
W18 = dict(D='19.7', W='18.5', C='18', M='18')
dl('332', 'A332', '', 'airbus/a330-200', [('D', 34, 'A CG J', '1:CG 2-9'), ('W', 21, W330, '20-22'), ('C', 32, A330, '30-33'), ('M', 136, A330, '34-46 47-50:ABCDGHJ 51:ABHJ')], (38,), WIDE('80 (bed)', '31–33'), W18)
dl('333', 'A333', '', 'airbus/a330-300', [('D', 34, 'A CG J', '1:CG 2-9'), ('W', 21, W330, '20-22'), ('C', 24, A330, '30-32'), ('M', 203, A330, '33-41 42:ABHJ 43-54 55-58:ABCDGHJ 59:CDG')], (43,), WIDE('80 (bed)'), W18)
dl('339', 'A339', '', 'airbus/a330-900', [('D', 29, 'A CG J', '1-7 8:A'), ('W', 28, W330, '20-23'), ('C', 56, A330, '30-36'), ('M', 168, A330, '37-54 55-57:ABCDGHJ 58:CDG')], (42,), WIDE('79–80 (bed)', '31–33'), {**W18, 'D': '22.5'})
A35, W35, D35 = 'ABC DEF GHJ', 'AB DEFG HJ', dict(D='20.46', W='18.5', C='17.4', M='17.4')
dl('359', 'A359', '32 in Delta One, 306 seats (359)', 'airbus/a350', [('D', 32, 'A BC D', '1:BC 2-8 9:BC'), ('W', 48, W35, '20-25'), ('C', 36, A35, '30-33'), ('M', 190, A35, '34-39 40:BCDEFGH 41-54 55:DEF')], (40,), WIDE('76–77 (bed)'), D35)
dl('35H', 'A359', '40 in Delta One, 275 seats (35H)', 'airbus/a350', [('D', 40, 'A BC D', '1:BC 2-8 9:BC 10-11'), ('W', 40, W35, '20-24'), ('C', 36, A35, '30-33'), ('M', 159, A35, '34-36 37:ABCGHJ 38-51')], (37,), WIDE('76–77 (bed)'), D35)

# ---------- United ----------
UF = 'AB EF'


def ua(typ, ver, page, front, plus, eco, exits, pitch, width=None):
    add('UAL', typ, ver, [('F', *front), ('P', plus[0], S3, plus[1]), ('Y', eco[0], S3, eco[1])], page + '.html', exits, pitch=dict(zip('FPY', pitch)), width=dict(zip('FPY', width)) if width else None)


ua('B737', '', 'boeing-737-700', (12, UF, '1-3'), (36, '7-8 10 21-23'), (78, '11-12 15 24-32 34'), (21,), ('38', '34', '30–38'), ('20.4', '17.1', '16.1–17.1'))
P38 = ('37', '34', '30')
ua('B738', '48 in Economy Plus', 'boeing-737-800', (16, UF, '1-4'), (48, '7-8 10-12 14 20-21'), (102, '15 22-32 34-38'), (20, 21), P38)
ua('B738', '54 in Economy Plus', 'boeing-737-800', (16, UF, '1-4'), (54, '7-8 10-12 14-15 20-21'), (96, '22-32 34-38'), (20, 21), P38)
ua('B738', '42 in Economy Plus', 'boeing-737-800', (16, UF, '1-4'), (42, '7-8 10-12 20-21'), (108, '14-15 22-32 34-38'), (20, 21), P38)
P39 = ('37', '34', '30–31')
ua('B739', '42 in Economy Plus', 'boeing-737-900', (20, UF, '1-5'), (42, '7:DEF 8-11 12:ABC 20-21'), (117, '12:DEF 14-15 22-32 34-39'), (20, 21), P39)
ua('B739', '39 in Economy Plus', 'boeing-737-900', (20, UF, '1-5'), (39, '7:DEF 8-11 20-21'), (120, '12 14-15 22-32 34-39'), (20, 21), P39)
ua('B739', '45 in Economy Plus', 'boeing-737-900', (20, UF, '1-5'), (45, '7:DEF 8-12 20-21'), (114, '14-15 22-32 34-39'), (20, 21), ('37', '33–38', '30–31'))
ua('B38M', '16 in First', 'boeing-737-max-8', (16, UF, '1-4'), (54, '7-8 10-12 14-15 20-21'), (96, '22-32 34-38'), (20, 21), ('37', '33–34', '30'))
ua('B38M', '14 in First', 'boeing-737-max-8', (14, UF, '1-3 4:EF'), (54, '7-8 10-12 14-15 20-21'), (96, '22-32 34-38'), (20, 21), ('37', '33–34', '30'))
ua('B39M', '48 in Economy Plus', 'boeing-737-max-9', (20, UF, '1-5'), (48, '7:DEF 8-12 14:DEF 20-21'), (111, '14:ABC 15 22-32 34-39'), (20, 21), ('37', '35–40', '30–31'))
ua('B39M', '45 in Economy Plus', 'boeing-737-max-9', (20, UF, '1-5'), (45, '7:DEF 8-12 20-21'), (114, '14-15 22-32 34-39'), (20, 21), ('37', '35–40', '30–31'))
ua('A319', '', 'airbus-319', (12, UF, '1-3'), (36, '7-8 10-11 15 21'), (78, '22-32 34-35'), (21,), ('37', '35', '30'), ('21.1', '17.7', '17.7'))
ua('A320', '', 'airbus-320', (12, UF, '1-3'), (42, '7-8 10-12 20-21'), (96, '22-32 34-38'), (20, 21), ('39', '35', '30'), ('19', '17', '17'))
ua('A21N', 'A321neo, 200 seats', 'airbus-321neo', (20, UF, '1-5'), (57, '7:DEF 8-11 20-22 23-26:DEF'), (123, '12 14-16 23-26:ABC 27-32 34-41 42:ABC'), (20, 21), ('37', '33–38', '30'), ('21', '18.4', '18.4'))
XLR = dict(J='6′6″ bed', W='38', P='33', Y='30')
add('UAL', 'A21N', 'A321XLR, 150 seats', [('J', 20, 'A F', '1-10'), ('W', 12, UF, '20-22'), ('P', 34, S3, '30-31 32:ACDF 34-36'), ('Y', 84, S3, '37-50')], 'uniteds-fleet.html', (30, 31), pitch=XLR)
add('UAL', 'A21N', 'A321neo Coastliner, 161 seats', [('J', 20, 'A F', '1-10'), ('W', 12, UF, '20-22'), ('P', 36, S3, '30-32 34-36'), ('Y', 93, S3, '37-51 52:ABC')], 'airbus-321coastliner.html', (30, 31))
add('UAL', 'B752', '', [('J', 16, UF, '1-4'), ('P', 42, S3, '7-12 20'), ('Y', 118, S3, '21:BCDE 22-32 34-41')], 'boeing-757-200.html', (7, 20, 21, 22))
add('UAL', 'B753', '', [('F', 24, UF, '1-6'), ('P', 54, S3, '7:DE 8-12 14 21 23 35:BCDE'), ('Y', 156, S3, '15-20 22:BCDE 24-34 35:AF 36-43')], 'boeing-757-300.html', (7, 8, 21, 22, 23, 35))
UW = dict(pitch=dict(J='77 (bed)', W='38', P='34', Y='31'), width=dict(J='20–22', W='18.5–19', P='17–17.3', Y='17–17.3'))
U67 = dict(pitch=UW['pitch'], width=dict(J='20–22', W='18.5–19', P='18.5', Y='18.5'))
J67, W67, Y67 = 'A DF L', 'AB DF KL', 'AB DEF KL'
add('UAL', 'B763', '46 in Polaris', [('J', 46, J67, '1-12,15-18:AL 1-11o,15:F 2-12e,16:D'), ('W', 22, W67, '20:ABKL 21-23'), ('P', 43, Y67, '30:DEF 31-40:ABKL'), ('Y', 56, Y67, '31-44:DEF 41-44:KL 41,43,44:AB')], 'boeing-767-300er.html', **U67)
add('UAL', 'B763', '30 in Polaris', [('J', 30, J67, '1-10:AL 1-10o:F 1-10e:D'), ('W', 24, W67, '20-23'), ('P', 32, Y67, '30-32:AB 30-33:KL 30-35:DEF'), ('Y', 117, Y67, '33-50:AB 34-51:KL 36-50:DEF')], 'boeing-767-300er.html', (30, 31), **U67)
add('UAL', 'B764', '', [('J', 34, J67, '1-11:AL 1-11o:F 2-12e:D'), ('W', 24, W67, '20-23'), ('P', 48, Y67, '30 31:DEF 38-40:AB 38-41:KL 38-45:DEF'), ('Y', 125, Y67, '31:ABKL 32-37 41-53:AB 42-54:KL 46-54:DEF')], 'boeing-767-400er.html', (38,), **U67)
U77, J77, S77 = 'ABC DEFG JKL', 'A DG L', 'ABCJKL'
W77 = 'AB DEFG KL'
add('UAL', 'B772', 'Domestic, 364 seats', [('F', 28, W77, '1-3 4:ABKL'), ('P', 102, U77, f'17-24 25-26:{S77} 39:{S77} 40:DEFG'), ('Y', 234, U77, f'25-37:DEFG 27-36:{S77} 37:ABKL 40-47:{S77} 48-52:AB 48-51:KL 41-53:DEFG')], 'boeing-777-200.html', (17, 39))
add('UAL', 'B772', 'Long haul, 276 seats', [('J', 50, J77, '1-12,15:AL 1-12:DG'), ('W', 24, W77, '20-22'), ('P', 46, U77, f'30:DEFG 31-32 33-34:{S77} 40:{S77} 41:DEFG'), ('Y', 156, U77, f'33-34:DEFG 35-37 38:AB 41:{S77} 42-50 51-52:ABKL 51-53:DEFG')], 'boeing-777-200er.html', (40,), **UW)
add('UAL', 'B772', '32 in First, 362 seats', [('F', 32, W77, '1-4'), ('P', 124, U77, f'16-17:DEFG 18-26 39:{S77} 40-41'), ('Y', 206, U77, '27-36 37:ABKL 42-48 49-51:ABKL 49-53:DEFG')], 'boeing-777-200er.html')
add('UAL', 'B77W', '', [('J', 60, J77, '1-12,15-18:AL 1-6,9-12,15-18:DG'), ('W', 24, W77, '20-22'), ('P', 62, U77, f'30-33 34-35:{S77} 45:{S77} 46:DEFG'), ('Y', 204, U77, f'34-35:DEFG 36-43 46:{S77} 47-55 56-57:ABKL 56-58:DEFG')], 'boeing-777-300er.html', (30, 45), **UW)
U87, W87 = 'ABC DEF JKL', 'AC DEF JL'
add('UAL', 'B788', '', [('J', 28, J67, '1-7'), ('W', 21, W87, '20-22'), ('P', 36, U87, '30-31 32-33:DEF 42 43:JKL'), ('Y', 158, U87, f'32-40:{S77} 34-39:DEF 43:ABCDEF 44-51 52:BC 52-53:DEF')], 'boeing-787-8-dreamliner.html', (42,), **UW)
add('UAL', 'B789', '48 in Polaris', [('J', 48, J67, '1-12'), ('W', 21, W87, '20-22'), ('P', 39, U87, f'30 31-33:{S77} 34:ABC 42:{S77} 44:DEF'), ('Y', 149, U87, f'31-33:DEF 34:DEFJKL 35 43-44:{S77} 45-55 56-57:BCJK 56-57:DEF')], 'boeing-787-9-dreamliner.html', (42,), **UW)
add('UAL', 'B789', '64 in Polaris', [('J', 64, J67, '1-12 14-17'), ('W', 35, W87, '20-24'), ('P', 39, U87, f'30-31:{S77} 32-34'), ('Y', 84, U87, '35-43 44:DEF')], 'boeing-787-9-dreamliner.html', (30,), **UW)
add('UAL', 'B78X', '', [('J', 44, J77, '1-11'), ('W', 21, 'AB DEF KL', '20-22'), ('P', 54, U87, f'30-34 42:{S77} 44:DEF'), ('Y', 199, U87, f'35-39 40:{S77} 43-44:{S77} 45-58 59:BCJK 59-60:DEF')], 'boeing-787-10-dreamliner.html', (42,), **UW)

# ---------- Southwest ----------
SW = [('X', 46, S3, '1-5:DEF 2-6:ABC 14 15:BCDE 16'), ('P', 45, S3, '6-13:DEF 7-13:ABC'), ('Y', 84, S3, '17-30')]
for t in ('B738', 'B38M'):
    add('SWA', t, '', SW, exits=(14, 15), pitch=dict(X='34', P='31–32', Y='31–32'))
add('SWA', 'B737', '', [], total=137)

# ---------- American: counts only, its site doesn't publish a map we can check ----------
AA = lambda t, v, codes, *n: add('AAL', t, v, list(zip(codes, n)))
AA('A319', '8 in First', 'FPY', 8, 24, 96)
AA('A319', '12 in First', 'FPY', 12, 24, 96)
AA('A320', '', 'FPY', 12, 18, 120)
AA('A321', '190 seats', 'FPY', 20, 35, 135)
AA('A321', 'Transcontinental, 102 seats', 'FJPY', 10, 20, 36, 36)
AA('A21N', 'A321neo, 196 seats', 'FPY', 20, 35, 141)
AA('A21N', 'A321XLR, 155 seats', 'JWPY', 20, 12, 12, 111)
AA('B738', '', 'FPY', 16, 24, 132)
AA('B38M', '', 'FPY', 16, 24, 132)
AA('B772', '', 'JWPY', 37, 24, 66, 146)
AA('B77W', '304 seats', 'JWPY', 60, 28, 28, 188)
AA('B77W', '330 seats', 'QJWPY', 8, 62, 44, 30, 186)
AA('B788', '', 'JWPY', 20, 28, 48, 138)
AA('B789', '285 seats', 'JWPY', 30, 21, 34, 200)
AA('B789', '244 seats', 'QJWPY', 8, 43, 32, 18, 143)

# ---------- Ryanair ----------
add('RYR', 'B738', '', [('S', 189, S3, '1:ABC 2-12 14-33')], exits=(1, 16, 17), pitch=dict(S='29'), width=dict(S='15.5 or more'),
    note='Ryanair publishes the seat count and exit rows. That there’s no row 13 comes from other listings, so row numbers past 12 could be one off.')
add('RYR', 'B38M', '737-8200', [('S', 197)], pitch=dict(S='29'), width=dict(S='15.5 or more'))

# ---------- British Airways ----------
CURTAIN = 'Business is at the front of this cabin with the middle seats kept empty. The curtain moves with how many people book it, so the row it starts and stops at changes by flight.'
BA = lambda t, v, c, ex=(), **k: add('BAW', t, v, c, exits=ex, counted=True, **k)
BA('A319', '', [('S', 143, S3, '1-23 24:ABC 25:BC')], (10,), note=CURTAIN)
for t in ('A320', 'A20N'):
    BA(t, '', [('S', 180, S3, '1-30')], (11, 12), note=CURTAIN)
BA('A321', '', [('S', 218, S3, '1-8 9:BCDE 10-22 23:BCDE 24-37')], (9, 10, 23, 24), note=CURTAIN)
BA('A21N', '', [('S', 220, S3, '1-25 26:BCDE 27-37')], (16, 26, 27), note=CURTAIN)
BA('E190', '', [('S', 106, F4, '1:AB 2-27')], (12,), note=CURTAIN)
BJ, BY, BW, B8, BW8, SJK = 'A EF K', 'ABC DEFG HJK', 'AB DEFG JK', 'ABC DEF HJK', 'AB DEF JK', 'ABJK'
BA('B772', 'No First, 272 seats', [('J', 48, BJ, '1-7 10-14'), ('W', 40, BW, '15-19'), ('Y', 184, BY, '25-29 30:DEFG 31-40 41-43:AB 41-44:JK 41-44:DEFG')])
BA('B772', 'Gatwick, 332 seats', [('J', 32, BW, '1-4'), ('W', 48, BW, '10-15'), ('Y', 252, BY, '20-31 32:DEFG 33-42 43-45:ABDEFGJK 46:DEFG')], base='LGW')
BA('B772', 'With First, 237 seats', [('F', 8, BJ, '1-2'), ('J', 49, BJ, '5-7 8:K 9-17'), ('W', 40, BW, '20-24'), ('Y', 140, BY, '25:DEFG 26-35 36-39:ABDEFGJK 40:DEFG')])
BA('B77W', '', [('F', 8, BJ, '1-2'), ('J', 76, BJ, '5-17 18:EF 19-23 24:EF'), ('W', 40, BW, '30-34'), ('Y', 132, BY, '40-49 50-53:ABDEFGJK')])
BA('A35K', '', [('J', 56, BJ, '1-11 15-17'), ('W', 56, BW, '20-26'), ('Y', 219, B8, '30:ABJK 31-35 40:DEF 41-58 59:BC 59:DEF')], (41,))
BA('B788', '', [('J', 31, BJ, '1-4 5:A 6:EF 7-9'), ('W', 37, BW8, '10-14 15:AB'), ('Y', 136, B8, '20:DEF 21-24 25:ABC 30-38 39:BCDEFHJ 40-41:DEF')])
BA('B789', 'Older Club World, 216 seats', [('F', 8, BJ, '1-2'), ('J', 42, BW8, '6-7 10-13'), ('W', 39, BW8, '16-20 21:ABJK'), ('Y', 127, B8, '30-42 43:BCDEFHJ 44:DEF')])
BA('B789', 'Club Suite, 215 seats', [('F', 8, BJ, '1-2'), ('J', 38, BJ, '5-7 8:AK 20-25'), ('W', 39, BW8, '45-49 50:ABJK'), ('Y', 130, B8, '60-72 73:BCDEFHJ 74-75:DEF')])
BA('B78X', '256 seats', [('F', 8, BJ, '1-2'), ('J', 48, BJ, '5-10 11:AK 12-16 17:EF'), ('W', 35, BW8, '20-24'), ('Y', 165, B8, '30-45 46-48:BCDEFHJ')])
BA('B78X', '251 seats', [('F', 8, BJ, '1-2'), ('J', 48, BJ, '5-10 11:AK 12-16 17:EF'), ('W', 35, BW8, '20-24'), ('Y', 160, B8, '30-45 46-47:BCDEFHJ 48:HJ')])
BA('A388', '', [('F', 14, BJ, '1:AK 2-4'), ('J', 44, BW, '10-14 15:ABJK'), ('Y', 199, BY, '20-23 24:ABCEFGHJK 25-31 35-42')],
   up=[('J', 53, BW8, '50:ABJK 51-53 56-59'), ('W', 55, BW8, '60:DEF 61-67 68:DEF'), ('Y', 104, BW, '70-78 80-83')])

# ---------- Lufthansa ----------
LH = lambda t, v, page, c, ex=(), **k: add('DLH', t, v, c, page, ex, **k)
LH('A319', '', '319', [('S', 138, S3, '1-12 14-16 18-25')], (10,), note=CURTAIN)
LH('A320', '', '320', [('S', 168, S3, '1-12 14-16 18-30')], (11, 12), note=CURTAIN)
LH('A20N', '', '32n', [('S', 180, S3, '1-12 14-16 18-32')], (11, 12), note=CURTAIN)
LH('A321', '', '321', [('S', 200, S3, '1:AC 2-3:ACDF 4-8 9:ABCDE 10:EF 11-12 14-16 18-24 25:BCDE 26:ABCEF 27-38')], (10, 11, 26), note=CURTAIN)
LH('A21N', '', '32q', [('S', 215, S3, '1-12 14-16 18-26 27-28:ABC 29:ABCDE 30-39')], (18, 19, 29), note=CURTAIN)
LJ, LW, LE = 'AC DG HK', 'AC DEG HK', 'ABC DEG HJK'
LH('A359', '293 seats', '35a', [('J', 48, LJ, '1-8'), ('W', 21, LW, '12 14-15'), ('Y', 224, LE, '16:ABDEGJK 18-26 27:BCDEGHJ 28-41 42:DEG')], (27,))
LH('A359', 'With First, 267 seats', '35a', [('F', 4), ('J', 38), ('W', 24), ('Y', 201)])
LH('A359', '318 seats', '35a', [('J', 30), ('W', 26), ('Y', 262)])
LH('A35K', '', '35a', [('F', 4), ('J', 49), ('W', 35), ('Y', 212)])
LH('B789', '287 seats', 'boeing787', [('J', 28, 'AC DEFG HK', '1:ADGK 2,6:AEK 3,5,7:CDGH 4:AFK 8:AK 9:H'), ('W', 28, LW, '10-12 14'), ('Y', 231, LE, '15:ABDEGJK 16 18-26 27:BCDEGHJ 28-40 41:BCDEGHJ 42:DEG')], (27,))
LH('B789', '294 seats', 'boeing787', [('J', 26), ('W', 21), ('Y', 247)])
LX = 'AC DEFG HK'
LH('A333', '', '333', [('J', 42, LJ, '1-5 10-11'), ('W', 28, LW, '15-16 18-19'), ('Y', 185, LX, '22:DEG 23-28 29:DEFG 30-40 41-46:ACDEGHK')], (29, 30))
LH('A343', '279 seats', '343', [('J', 30, LJ, '1-5'), ('W', 28, LW, '10-12 14'), ('Y', 221, LX, '16:ACDEGHK 18-27 29:DEFG 30-40 41-46:ACDEGHK')])
LH('A343', '251 seats', '343', [('J', 42), ('W', 28), ('Y', 181)])
LH('A343', '267 seats', '343', [('J', 42), ('Y', 225)])
LH('A388', '', '388', [('W', 52, LX, '50-57:ACHK 52-56:DEFG'), ('Y', 336, BY, '60:ABCHJK 61-73 74:ABCHJK 75:BCHJ 76-94')],
   up=[('F', 8, 'A DG K', '1-2'), ('J', 78, LJ, '10-12 14-16 18-24'), ('Y', 35, LX, '95-98 99:DEG')])
LH('B748', '', '74h', [('F', 8, 'A DG K', '1-2:AK 3'), ('J', 48, LJ, '4-11'), ('W', 32, LX, '21:ACHK 22:DEFG 23-25'), ('Y', 244, BY, '16:ABCHJK 18-20 27-32 33:ABCHJK 34-44 45-47:BCDEFGHJ 48-49:DEFG')], up=[('J', 32, 'AC HK', '81-88')])
LH('B744', '', '74z', [('J', 45, LW, '1-3:ACHK 4:ACDHK 10-12 14'), ('W', 32, LX, '24-27'), ('Y', 272, BY, '29-30 31:ABCHJK 32:BCHJ 33-53 54-56:BCDEFGHJ 57-58:DEFG')], up=[('J', 22, 'AC HK', '81-85 86:HK')])

# ---------- Emirates: counted from its charts, which don't match the totals it prints elsewhere ----------
EJ, E3 = 'AB DEFG JK', 'ABC DEFG HJK'
EK = lambda t, v, c, **k: add('UAE', t, v, c, counted=True, more=1, **k)      # more: Emirates charts another version of each that isn't drawn here
SY = 'ABCHJK'
UP = [('F', None, 'A EF K', '1-3 4:AK'), ('J', None, EJ, '6,22:DG 7-11o,14-20e,23,25:AEFK 8-12e,15-21o,24,26:BDGJ')]
EK('A388', 'Four cabins, # seats', [('W', None, EJ, '33-34:ABJK 35-40'), ('Y', None, E3, f'52:HJK 53:{SY} 54-65 66:ABC 67:BCDEFGHJ 68-78 79-80:{SY} 81-87 88:{SY}')], up=UP)
EK('A388', 'Three cabins, long range, # seats', [('Y', None, E3, f'43-44:{SY} 45-50 51:DEFG 52-53:{SY} 54-65 66:HJK 67:BCDEFGHJ 68-78 79-80:{SY} 81-83 84-88:{SY}')], up=UP)
EK('A388', 'Three cabins, # seats', [('Y', None, E3, f'41-44:{SY} 45-50 51:DEFG 52-53:{SY} 54-65 66:HJK 67:BCDEFGHJ 68-78 79:{SY} 80:BCHJ 81-87 88:{SY}')], up=UP)
EK('A388', 'Two cabins, # seats', [('Y', None, E3, f'41-44:{SY} 45-50 51:DEFG 52-65 66:HJK 67:BCDEFGHJ 68-78 79-80:{SY} 81-87 88:{SY}')],
   up=[('J', None, EJ, '6-12e,15,20,22:AEFK 7-11o,14,16,21,23:BDGJ 19:DG'), ('Y', None, EJ, '24,33:ABJK 25-32 34-39')])
EK('A359', '', [('J', None, EJ, '1-7o:BEFJ 2-8e:ADGK'), ('W', None, BW8, '14-16'), ('Y', None, B8, '19-32 33:BCDEFHJ 34-47')])
EK('B77L', '', [('J', None, 'AB EF JK', '1-4 5:EF 6-7'), ('W', None, EJ, '14-16'), ('Y', None, E3, f'19-27 28:DEFGHJK 29:HJK 30-31:{SY} 32-38 39-41:ABDEFGJK 42:DEFGJK 43:JK')])
EK('B77W', 'Four cabins, # seats', [('F', None, 'A EF K', '1-2'), ('J', None, EJ, '3,5,6,8,10,12:AEFK 4,7,9,11:BDGJ'), ('W', None, EJ, '14-16'), ('Y', None, E3, f'23:DEFG 24-36 37:{SY} 38-45 46-49:ABDEFGJK 50:ABJK')])
EK('B77W', 'Three cabins, # seats', [('F', None, 'A EF K', '1-2'), ('J', None, BW8, '6-11'), ('Y', None, E3, f'17-21 23:DEFG 24-36 37:{SY} 38-45 46-50:ABDEFGJK')])
EK('B77W', 'Two cabins, # seats', [('J', None, BW8, '1:ABDEF 2-5'), ('Y', None, E3, f'8:{SY} 9-12 14-21 22:DEFG 23-35 36:DEFG 37:{SY} 38-45 46-48:ABDEFGJK 49-50:DEFGJK')])

# ---------- Singapore ----------
SQ = lambda t, v, pdf, c, ex=(), **k: add('SIA', t, v, c, pdf, ex, **k)
QJ, QW = 'A DF K', LX
SQ('A359', 'Long haul, 253 seats', 'A350-900-3classes-LongHaul.pdf', [('J', 42, QJ, '11-12 14-17 18:DF 19-22'), ('W', 24, QW, '31-33'), ('Y', 187, LE, f'41-45 46:{SY} 47:BCDEGHJ 48-61 62:DEG')], (47,))
SQ('A359', 'Ultra long range, 161 seats', 'A350-900-ULR.pdf', [('J', 67, QJ, '10:A 11-12 14-16 17:DF 19-29'), ('W', 94, QW, '31-39 40-42:CDEFGH 43:DEFG')], (31,))
SQ('A359', 'Medium haul, 303 seats', 'A350-900-MH.pdf', [('J', 40, QJ, '11-12 14-21'), ('Y', 263, LE, '41-54 55:BCDEGHJ 56-68 69:BCDEGHJK 70:BCDEG')], (55,))
SQ('B77W', '', '777-300ER.pdf', [('F', 4, 'A CD F', '1'), ('J', 48, QJ, '11-12 14-23'), ('W', 28, QW, '31-33 34:DEFG'), ('Y', 184, LE, '41-47 48:ACHK 49-60 61:ACDEGHK 62:HK')], (49,))
SQ('B78X', '', 'boeing787-10.pdf', [('J', 36, QJ, '11-12 14-20'), ('Y', 301, LE, f'41-56 57:{SY} 58-73 74:DEGHK 75:HK')], (58,))
SQ('B38M', '', '737-8.pdf', [('J', 10, 'ABC HJK', '11,14:ACHK 12:BJ'), ('Y', 144, 'ABC HJK', '41-64')], (48, 49))
QU = [('F', 6, 'A F', '1-3'), ('J', 78, QJ, '11-12 14-23 24:AK 91-97')]
QP = ('W', 44, QW, '31-32:ACHK 33-36 37:ACHK')
TAIL = f'68:{SY} 69:DEFG 70:BCDEFGHJ 71-78'
SQ('A388', 'Version 1', 'A380-800-Version-1%201.pdf', [QP, ('Y', 343, BY, f'41:BCHJ 42-44:{SY} 45-57 58:HJK 59:{SY} 60-67 {TAIL} 79:DEFG')], (59, 69, 70), up=QU)
SQ('A388', 'Version 2', 'A380-800-Version-2%201.pdf', [QP, ('Y', 343, BY, f'41:BCHJ 42:{SY} 43-57 59:{SY} 60-61 62:ABCEFGHJK 63-67 {TAIL}')], (59, 69, 70), up=QU)

# ---------- ANA: separate planes for international and domestic flights ----------
NI, ND = 'travel-information/seat-map/', 'guide/prepare/seatmap/domestic/'
NJ, NY, NW = 'AC DEFG HK', 'ABC DFG HJK', 'AC DFG HK'
NH = lambda t, v, c, ex=(), page=NI, **k: add('ANA', t, v, c, page, ex, **k)
SIDE = lambda a, b: f'{a}-{b}o:AH {a}-{b}e:CK '
NH('B789', '246 seats', [('J', 40, NJ, SIDE(1, 11) + '2-8e:EG 3-7o:DF 10:EG 11:DF'), ('W', 14, NW, '15-16'), ('Y', 192, NY, f'20-27 28-40:{SY} 29-42:DFG')], (28,), dom=0)
NH('B789', '215 seats', [('J', 48, NJ, SIDE(1, 7) + '8-12e:AH 9-13o:CK 2-6e:EG 3-7o:DF 9-13o:EG 10-12e:DF'), ('W', 21, NW, '15-17'), ('Y', 146, NY, f'20-22 23-35:{SY} 24-36:DFG 36:AC')], (23,), dom=0)
NH('B78X', '294 seats', [('J', 38, NJ, SIDE(1, 10) + '2-10e:EG 3-9o:DF'), ('W', 21, NW, '15-17'), ('Y', 235, NY, f'20-30:DFG 21-46:{SY} 34-47:DFG 47:ACHK')], (32,), dom=0)
NH('B788', '240 seats', [('J', 42, 'AC DG HK', '1-7'), ('Y', 198, NY, f'12-32:{SY} 13-34:DFG 33:ACHK 34:AC')], (23,), dom=0)
NH('B788', '184 seats', [('J', 32, NW, '1-9o:ADGK 2-8e:CFH'), ('W', 14, NW, '15-16'), ('Y', 138, NY, '20-24 25-33 34:ACDFGHK 35:ACDFG')], (25,), dom=0)
NH('B77W', 'Newer cabin, 212 seats', [('F', 8, 'A DG K', '1-2'), ('J', 64, NJ, '5-19o:AEFK 6-20e:CDGH'), ('W', 24, NJ, '25-27'), ('Y', 116, E3, '30:ABCHJK 31-38 39-41:ACDEFGHK 42:ACDEFG')], (30,), dom=0)
NH('B77W', 'Older cabin, 212 seats', [('F', 8, 'A DG K', '1-2'), ('J', 68, 'AC DEFG HK', '5-17o,18,20:ADFH 6-16e,19,21:CEGK'), ('W', 24, NJ, '25-27'), ('Y', 112, 'AC DEFG HJK', '30-40 41:ACDEFHJK 42:ACDEF')], (30,), dom=0)
NH('B763', '202 seats', [('J', 35, 'AC D HK', '1-7'), ('Y', 167, NW, '15-17 18:ACHK 19-38 39:AC')], (18,), dom=0)
NH('A20N', '', [('J', 8, 'AC HK', '1-2'), ('Y', 138, 'ABC HJK', '5-27')], (11, 12))
NHD = lambda t, v, page, c, ex=(): NH(t, v, c, ex, ND + page + '/', dom=1)
NHD('B78X', 'Domestic, 429 seats', '78k', [('P', 28, 'AC DG HK', '1:ACHK 2-5'), ('Y', 401, NY, f'6-12 13:DFGHJK 14:DFG 15-32 33:{SY} 34-49 50-51:ACDFGHK 52:DFG')], (15, 33))
NHD('B789', 'Domestic, 375 seats', 'b787_9', [('P', 28, 'AC DG HK', '1:ACHK 2-5'), ('Y', 347, NY, f'6-7 8:{SY} 9:HJK 10:{SY} 11-43 44-45:ACDFGHK 46:DFG')], (10, 30))
NHD('B788', 'Domestic, 335 seats', 'b787_8', [('P', 12, 'AC DG HK', '1-2'), ('Y', 323, NY, f'5-8 9:DFG 10-28 29:{SY} 30-39 40-41:ACDFGHK 42:DFG')], (10, 30))
NP = ('P', 21, NW, '1-3')
NHD('B772', 'Domestic, 405 seats', '772', [NP, ('Y', 384, E3, f'5-9 10:DEFG 11-12:ABC 13:ABCDEFG 14-30 31:ACDEFGHJK 32-40 41-45:ACDEFGHK 46-47:DEFG')], (11, 32))
NHD('B772', 'Domestic, 392 seats', '722', [('P', 28, NW, '1-4'), ('Y', 364, E3, f'5-7 8:DEFG 11-12:ABC 13:ABCDEFG 14-30 31:ACDEFGHJK 32-40 41-45:ACDEFGHK 46-47:DEFG')], (11, 32))
NHD('B773', '', '773', [NP, ('Y', 493, E3, f'5-9 10:DEFG 11-12:ABC 13:ABCDEFG 14-28 29:{SY} 30-42 43:{SY} 44-52 53-57:ACDEFGHK 58:DEFG')], (11, 29, 44))
NHD('B763', 'Domestic, 270 seats', 'b767_300', [('P', 10, 'AC D HK', '1-2'), ('Y', 260, NW, '5-18 19:ACDFG 20:AC 21-41 42:ACDFG 43:DFG')], (21,))
NHD('B738', '', '738', [('P', 8, 'AC HK', '1-2'), ('Y', 158, 'ABC HJK', '5-30 31:HK')], (14, 15))
NHD('A21N', '', 'a321_neo', [('P', 8, 'AC HK', '1-2'), ('Y', 186, 'ABC HJK', '5-9 10:BCHJ 11:HJK 12-22 23:ABCHJ 24:HJK 25-36 37:ABC')], (11, 24))
NHD('DH8D', '', 'q84', [('Y', 74, F4, '1:AB 2-19')], (1, 2))

OLDER = len(OUT)

# ---------- Air France ----------
AF = lambda t, v, page, c, ex=(), **k: add('AFR', t, v, c, page, ex, **k)
AJ, AW, AY = 'A DH L', 'AB DEGH KL', 'ABC DEGH JKL'
A8 = 'ABDEGHKL'
AF('B77W', 'With La Première, 296 seats', 'b777', [('F', 4, 'A EF L', '1'), ('J', 58, 'A EF L', '3-6 9:AL 10-12 14-20'), ('W', 28, 'AB EFGH KL', '23:ABKL 24-26'), ('Y', 206, 'ABC EFGH JKL', '28:ABEFGHKL 29-34 35:ABEFGHKL 36:KL 39:ABCJKL 40-48 49-52:ABEFGHKL')])
AF('B77W', 'With La Première, 312 seats', 'b777', [('F', 4, AJ, '1'), ('J', 60, AJ, '3-6 9-12 14-20'), ('W', 44, AW, '21:DEGH 22-26'), ('Y', 204, AY, f'35-41 43-53 54-56:{A8}')])
AF('B77W', '369 seats', 'b777', [('J', 48, AJ, '1-7 9-12 14'), ('W', 48, AW, '21-26'), ('Y', 273, AY, f'28-41 42:JKL 43:ABCJKL 44-53 54-56:{A8}')])
AF('B77W', '472 seats', 'b777', [('J', 14, 'AC DEGH JL', '1,3:AEGL 2:CDHJ 4:CJ'), ('W', 28, 'AC DEGH JL', '5-7 8:DEGH'), ('Y', 430, AY, '10:ACJL 11-12 14-26 28-41 42-43:ABCJKL 44-53 54-56:ACDEGHJL')])
AF('B772', '', 'b777', [('J', 28, 'A EF L', '1-7'), ('W', 32, 'AB EFGH KL', '10-12 14'), ('Y', 268, 'ABC EFGH JKL', '19-31 34:EFGH 35-45 46-48:ABEFGHKL')])
A9 = 'ABC DEH JKL'
AF('A359', '290 seats', 'a350', [('J', 48, AJ, '1-8 10-12 14'), ('W', 32, AW, '15-18'), ('Y', 210, A9, '22-28 29:ABDEHKL 30-44 45:ABDEH')], (29, 30))
AF('A359', '292 seats', 'a350', [('J', 48, AJ, '1-8 10-12 14'), ('W', 32, AW, '15-18'), ('Y', 212, A9, '21-28 30-44 45:ABDEH')], (30,))
AF('A359', '324 seats', 'a350', [('J', 34, 'AC DEGH JL', '1:CJ 2-8e:AEGL 3-9o:CDHJ'), ('W', 24, 'AC DEGH JL', '10-12'), ('Y', 266, A9, '16-29 30:ACDEHJL 31-44 45:ACDEHJL')], (30, 31))
AF('B789', '', 'b787', [('J', 30, 'A DG K', '1:AK 2-8'), ('W', 21, 'AB DEG JK', '10-12'), ('Y', 228, 'ABC DEG HJK', '15-24 25:ABCHJK 30-43 44-45:DEG')], (30,))
AF('A332', '', 'a330', [('J', 36, 'AC DH JL', '1-6'), ('W', 21, 'AC DEH JL', '19-21'), ('Y', 167, 'AC DEGH JL', '23-29 30:ACJL 31-39 40-44:ACDEHJL')], (31,))
AF('BCS3', '', 'a220', [('S', 148, 'AC DEF', '1:DEF 2-12 14-31')], (14,), note='Business is at the front of this cabin with some seats kept empty. The curtain moves with how many people book it, so the row it starts and stops at changes by flight.')

# ---------- KLM ----------
KL = lambda t, v, page, c, ex=(), **k: add('KLM', t, v, c, page, ex, **k)
KJ, KY, K9 = 'A DG K', 'ABC DEFG HJK', 'ABC DEG HJK'
KL('A332', '', 'airbus-a330-200', [('J', 18, 'AB DG HJ', '1-3'), ('P', 36, 'AB DEFG HJ', '6-9 10:ABHJ'), ('Y', 210, 'AB DEFG HJ', '10:DEFG 11-12 14-24 30-38 39-42:ABDEGHJ 43:HJ')], (30,))
KL('A333', '', 'airbus-a330-300', [('J', 30, 'AB DG HJ', '1-5'), ('P', 48, 'AB DEFG HJ', '10-12 14-16'), ('Y', 214, 'AB DEFG HJ', '17-28 30:DEFGHJ 31-41 42-44:ABDEGHJ 45:DEG')], (30,))
KL('A359', '', 'airbus-a350', [('J', 34, KJ, '1-8 9:AK'), ('W', 26, 'AC DEFG HK', '10:AC 11-12 14'), ('P', 33, K9, f'17-19 20:{SY}'), ('Y', 238, K9, '20:DEG 21-30 31:DEG 40:BCDEGHJ 41-55')], (40, 41))
KL('B77W', '', 'boeing-777-300er', [('J', 35, KJ, '1:ADG 2-9'), ('W', 24, 'AC DEFG HK', '11-12 14'), ('P', 56, KY, f'17-21 22:{SY}'), ('Y', 266, KY, f'30-43 50-51:{SY} 52-59 60-62:ABCDEGHJK 63:ACDEGHK')], (30, 50))
KL('B789', '', 'boeing-787-9', [('J', 30, KJ, '1:AK 2-8'), ('W', 21, 'AC DEG HK', '11-12 14'), ('P', 48, K9, '17-21 22:DEG'), ('Y', 176, K9, f'22:{SY} 23-26 30-43 44:DEGHK 45:DEG')], (30,))
KL('B78X', '', 'boeing-787-10', [('J', 38, KJ, '1-9 10:AK'), ('W', 28, 'AC DEG HK', '11-12 14-15'), ('P', 39, K9, '17-20 21:DEG'), ('Y', 213, K9, f'21:{SY} 22-26 27:{SY} 30-46 47:DEG')], (30,), pitch=dict(W='38', P='35', Y='31'))
KL('A21N', '', 'airbus-a321neo', [('S', 227, S3, '1-12 14-28 29:ABCEF 30-39')], (18, 19, 29), note=CURTAIN)
KL('B737', '', 'boeing-737-700', [('S', 142, S3, '1-10 11:BCDE 12 14-25')], (11, 12), note=CURTAIN)
KL('B738', '', 'boeing-737-800', [('S', 186, S3, '1-12 14-32')], (15, 16), note=CURTAIN)
KL('B739', '', 'boeing-737-900', [('S', 192, S3, '1-12 14-33')], (15, 16), counted=True, note=CURTAIN + ' KLM says this plane has up to 188 seats, but its map shows 192.')
FRONT = 'Business is at the front of this cabin. The curtain moves with how many people book it, so the row it stops at changes by flight.'
KL('E75L', '', 'embraer-175', [('S', 88, 'AC DF', '1-12 14-23')], note=FRONT)
KL('E190', '', 'embraer-190', [('S', 100, 'AC DF', '1-12 14-26')], (11,), note=FRONT)
KL('E295', '', 'embraer-195-e2', [('S', 136, 'AC DF', '1-12 14-35')], (15, 16), note=FRONT)

# ---------- airlines that publish how many seats each cabin has, but no map I could read seat by seat ----------
def counts(air, *lines):
    """'type version|3 cabins as 48/56/28/100|page', cabins in the airline's own order, 0 for one the plane doesn't have."""
    for line in lines:
        typ, ver, seats, page, *more = [x.strip() for x in line.split('|')]
        add(air, typ, ver, [(c, int(n)) for c, n in zip(AIR[air]['cab'], seats.split('/')) if int(n)], page, **(dict(note=more[0]) if more else {}))


counts('VIR', 'A339|# seats|48/56/28/100|', 'A339|# seats|32/46/28/156|', 'A35K|With the Loft, # seats|44/56/36/199|', 'A35K|With the Booth, # seats|16/56/33/292|',
       'B789||31/35/36/156|', 'A333||31/48/36/149|')
counts('ASA', 'B39M||16/42/120|737-9-max', 'B739||16/42/120|737-900-er', 'B38M||16/36/109|737-8-max', 'B738||16/36/109|', 'B737||12/22/90|', 'B789||34/72/194|')
add('ASA', 'E75L', '', [('F', 12, 'A CD', '1-4'), ('P', 16, F4, '6-9'), ('Y', 48, F4, '10-21')])
LR3 = 'The Core count includes EvenMore seats, because JetBlue doesn’t give them separately here.'
counts('JBU', 'A21N|With Mint, long range, # seats|24/24/90|a321-long-range', 'A21N|With Mint, # seats|16/42/102|a321-neo-with-mint', f'A21N|# seats|0/0/200|a321-neo|{LR3}',
       f'BCS3||0/0/140|a220|{LR3}', f'A320|Restyled, # seats|0/0/162|a320-restyled|{LR3}', f'A320|Classic, # seats|0/0/150|a320-classic|{LR3}',
       f'A321|# seats|0/0/200|a321-classic|{LR3}', f'A321|With Mint, # seats|16/0/143|a321-classic-with-mint|{LR3}')
counts('QFA', 'B789||0/42/28/166|', 'A388||14/70/60/341|', 'A333|# seats|0/28/0/263|', 'A333|# seats|0/28/21/230|', 'A332|# seats|0/28/0/239|', 'A332|# seats|0/27/0/220|', 'A332|# seats|0/26/0/204|',
       'B738|# seats|0/12/0/156|', 'B738|# seats|0/12/0/150|', 'B738|# seats|0/12/0/144|', 'A21N|# seats|0/20/0/180|', 'A21N|# seats|0/20/0/177|', 'BCS3||0/10/0/127|')
counts('ANZ', 'B789|# seats|0/18/21/263|seat-map-boeing-787-9', 'B789|# seats|0/27/33/215|seat-map-boeing-787-9', 'B789|With Luxe, # seats|8/34/52/125|seat-map-boeing-787-9', 'B789|With Luxe, # seats|8/34/52/120|seat-map-boeing-787-9',
       'B789|With Luxe, # seats|4/22/33/213|seat-map-boeing-787-9', 'B77W|# seats|0/44/54/244|seat-map-boeing-777-300er')
add('ANZ', 'B77W', '294 seats, bought from Cathay Pacific', [('J', 59), ('W', 34), ('Y', 201)], 'seat-map-boeing-777-300er', note='Six of the 59 were built as First.')
add('ANZ', 'B77W', '368 seats, bought from Cathay Pacific', [('J', 40), ('W', 32), ('Y', 296)], 'seat-map-boeing-777-300er')
CX3, CXB = 'airbus-a330/a330.html', 'boeing-777/300.html'
counts('CPA', 'A21N|# seats|0/12/0/183|airbus-a320/a321neo.html', 'A21N|# seats|0/12/0/190|airbus-a320/a321neo.html', *(f'A333|# seats|{c}|{CX3}' for c in ('0/39/21/191', '0/39/0/223', '0/28/0/265', '0/24/0/293', '0/42/0/265', '0/50/0/230')),
       'A359||0/38/28/214|airbus-a350/900.html', 'A35K||0/46/32/256|airbus-a350/1000.html', f'B77W|With First, # seats|6/53/34/201|{CXB}', f'B77W|With Aria Suites, # seats|0/45/48/268|{CXB}', f'B77W|# seats|0/40/32/296|{CXB}', f'B773||0/42/0/396|{CXB}')
counts('KAL', 'B77W|# seats|0/40/40/248|', 'B77W|# seats|8/56/0/227|', 'B77W|# seats|8/42/0/227|', 'B78X||0/36/0/289|', 'B789||0/24/0/254|', 'A388||12/94/0/301|', 'B748||6/48/0/314|', 'A359||0/28/0/283|', 'A21N||0/8/0/174|')
counts('ETH', 'B77L||28/287|', 'B77W||28/365|', 'B789||30/285|', 'B788||30/246|', 'A359|# seats|30/325|', 'A359|# seats|30/313|', 'A35K||46/395|', 'B738||16/138|', 'B38M||16/144|')

# I didn't read these pages themselves, because many refuse scripts. The numbers are what a search of the airline's own site showed on December 29.
# Each total is only kept because the government's records show the airline flying that many seats: abroad.py stops if one doesn't.
# Others these airlines list, but no US record has: JAL's 203-seat 787-9, EVA's 353-seat 777 and 304-seat 787-9, Philippine's 393-seat 777, Qatar's 395-seat A350.
LEFT_OUT = 'JAL-B789-1 JAL-B789-2 EVA-B77W-1 EVA-B77W-2 EVA-B789-1 PAL-B77W-1 QTR-A35K-1'.split()


def via(air, *lines):
    start = len(OUT)
    counts(air, *lines)
    for y in OUT[start:]:
        y['via'] = 1
        if y['id'] in LEFT_OUT:
            y['more'] = 1


via('ACA', 'BCS3||0/12/0/125|us/en/aco/home/fly/onboard/fleet/a220.html')
via('JAL', 'A35K||6/54/24/155|351.html', 'B77W||8/49/40/147|773.html', 'B789|# seats|0/44/35/116|789.html', 'B789|# seats|0/28/21/190|789.html')
via('EVA', *(f'B77W|# seats|{c}|our-fleets/passenger-airplanes/777-300ER/' for c in ('38/64/221', '39/56/238')), 'B789||26/28/224|our-fleets/passenger-airplanes/787-9/', 'B78X||34/0/308|our-fleets/passenger-airplanes/787-10/')
via('CAL', 'A359||32/31/243|about-china-airlines/media/news/20241209.html')
via('SJX', 'A359||4/26/36/240|', 'A35K||4/40/36/270|')
via('PAL', 'A35K||0/42/24/316|inflight-experience/a350-1000-in-the-philippines.html', 'A359||0/30/24/241|inflight-experience/airfleet.html', 'B77W||0/42/0/328|inflight-experience/airfleet.html')
via('QTR', 'A359||0/36/0/247|en/fleet/airbus-a350.html', 'A35K||0/46/0/281|en/fleet/airbus-a350.html', 'B77W||0/42/0/312|en-us/fleet/boeing-777.html', 'B789||0/30/0/281|en/fleet/boeing-787.html')
via('AIC', 'B77W|Older cabin, # seats|4/35/0/303|content/dam/air-india/newsroom/press-kits/pdfs/Air-India-Fact-Sheet.pdf', 'B77W|Newer cabin, # seats|8/40/0/280|in/en/newsroom/press-release/Air-India-begins-deploying-B777-300ER-with-upgraded-cabin-interiors-on-flights-to-Melbourne-from-1-July.html',
    'A359||0/28/24/264|in/en/experience/airindia-fleet/airbus-a350-900/features.html')
via('EIN', 'A21N||16/168|airbus-a321neoLR/')
via('ETD', 'B789||0/32/0/271|')
via('THY', 'B789||0/30/0/270|')
via('SWR', 'B77W||8/62/24/226|', 'A359||3/45/38/156|')
via('AUA', 'B772||0/32/40/258|', 'B763||0/24/30/157|', 'B789||0/26/21/247|')
via('SAS', 'A359||40/32/228|', 'A21N||22/12/123|')
via('LOT', 'B788||0/18/21/213|boeing-787-8-dreamliner', 'B789||0/24/21/249|boeing-787-9-dreamliner')
via('ITY', 'A339||0/30/24/237|', 'A359||0/33/24/262|')
via('IBE', 'A21N||0/14/0/168|', 'A332||0/19/0/269|', 'A333||0/29/21/242|', 'A359|# seats|0/31/24/293|', 'A359|# seats|0/31/28/293|')
via('ICE', 'A21N||22/165|airbus-a321lr/')
via('CMP', 'B39M|# seats|16/150|', 'B39M|# seats|12/162|', 'B38M||16/150|', 'B738|# seats|16/144|', 'B738|# seats|16/150|', 'B737||12/114|')
# checked against the government's list of US planes instead, by tail number
via('FFT', 'A20N||186|', 'A21N||240|', 'A321||230|')
via('AAY', 'A319||156|', 'A320|# seats|177|', 'A320|# seats|180|', 'A320|# seats|186|', 'B38M|737-8200|190|')

for y in OUT[OLDER:]:
    y['read'] = '2026-12-29'

# ---------- checks across the whole set ----------
assert len({y['id'] for y in OUT}) == len(OUT)
for air, typ in SEEN:
    same = [y['ver'] for y in OUT if (y['air'], y['type']) == (air, typ)]
    assert len(set(same)) == len(same) and (len(same) == 1 or all(same)), (air, typ, same)
AIRLINES = {k: dict(name=v['name'], cab=v['cab']) for k, v in AIR.items()}
(DATA / 'layouts.json').write_text(json.dumps(dict(read=READ, air=AIRLINES, all=OUT), separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
for a in AIR:
    mine = [y for y in OUT if y['air'] == a]
    print(f"{AIR[a]['name']:20}{sum(1 for y in mine if y['decks']):3} drawn {sum(1 for y in mine if not y['decks']):3} counts only")
print(sum(1 for y in OUT if y['decks'] and not y.get('counted')), 'maps match the published count for every cabin')
