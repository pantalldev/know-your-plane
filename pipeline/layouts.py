"""The seven layouts, transcribed from the seat maps on delta.com/us/en/aircraft (read December 27, 2026).

Every cabin has to add up to the seat count Delta publishes or this stops. Writes data/layouts.json.
"""
import json

from common import DATA


def rows(first,comfort,main,L,R,FL='AB',FR='CD',fix={}):
  # first and last row of each cabin, seat letters left and right of the aisle, then the odd rows
  o=[]
  for z,(a,b) in(('F',first),('C',comfort),('M',main)):
    for n in range(a,b+1):
      l,r=(FL,FR) if z=='F' else (L,R)
      l,r=fix.get(n,(l,r));o.append([n,z,l,r])
  return o
S3=('ABC','DEF');S2=('AB','CDE')
Y=[
 dict(id='739',type='B739',name='Boeing 737-900ER',ver='20 in First, 180 seats (739)',seats=[20,27,133],rows=rows((1,5),(10,14),(15,37),*S3,fix={10:('ABC',''),20:('BC','DE'),37:('','DEF')}),exits=[19,20],lav={'front':'L','back':'LR'},pitch=['37','33–34','30–31'],width=['20.9','17.3','17.3'],am=[['Wi-Fi','USB','outlet','screen','live TV']]*3,url='boeing/737-900er'),
 dict(id='73J',type='B739',name='Boeing 737-900ER',ver='12 in First, 180 seats (73J)',seats=[12,6,162],rows=rows((1,3),(10,10),(11,37),*S3),exits=[20,21],lav={'front':'L','back':'LR'},pitch=['45','34','31–32'],width=['21','17.3','17.3'],am=[['USB','outlet','screen'],['USB','screen'],['USB','screen']],url='boeing/737-900er'),
 dict(id='73R',type='B739',name='Boeing 737-900ER',ver='12 in First, 173 seats (73R)',seats=[12,24,137],rows=rows((1,3),(10,13),(14,36),*S3,fix={29:('ABC','DE')}),exits=[20,21,30],lav={'front':'L','back':'LR'},pitch=['37','34','31–32'],width=['20.9','17.3','17.3'],am=[['Wi-Fi']]*3,url='boeing/737-900er'),
 dict(id='223',type='BCS3',name='Airbus A220-300',ver='',seats=[12,43,75],rows=rows((1,3),(10,18),(19,33),*S2,fix={17:('B','CD')}),exits=[17],lav={'front':'L','back':'LR'},pitch=['37','33–34','31–32'],width=['20.5','18.6','18.6'],am=[['Wi-Fi','USB','outlet','screen','live TV']]*3,url='airbus/a220-300'),
 dict(id='320',type='A320',name='Airbus A320',ver='',seats=[16,18,123],rows=rows((1,4),(10,12),(13,33),*S3,fix={33:('','DEF')}),exits=[15,16],lav={'front':'L','back':'R'},pitch=['35–36','34','30–31'],width=['21','18','18'],am=[['Wi-Fi','USB','outlet','screen','live TV']]*3,url='airbus/a320'),
 dict(id='717',type='B712',name='Boeing 717',ver='',seats=[12,25,73],rows=rows((1,3),(10,14),(15,29),*S2,fix={20:('B','CD')}),exits=[19,20],lav={'front':'L','back':'LR'},pitch=['37','33','30–31'],width=['19.6','18.1','18.1'],am=[['Wi-Fi','USB','outlet']]*3,url='boeing/717'),
 dict(id='738',type='B738',name='Boeing 737-800',ver='',seats=[16,54,90],rows=rows((1,4),(10,18),(19,33),*S3),exits=[17,18],lav={'front':'L','back':'LR'},pitch=['38–39','33–34','31'],width=['20.9','17.3','17.3'],am=[['Wi-Fi','USB','outlet','screen','live TV']]*3,url='boeing/737-800'),
]
for y in Y:
  got=[sum(len(l)+len(r) for _,z,l,r in y['rows'] if z==c) for c in 'FCM']
  assert got==y['seats'],(y['id'],got,y['seats']);print(y['id'],got,sum(got),'matches Delta')
(DATA / 'layouts.json').write_text(json.dumps(Y, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
