"""One day of every reported US flight, for the replay. Writes data/sept17.json."""
import json,csv,math,collections as C

from common import DATA,DOWNLOADS,aircraft,flights,inventory,tail

DAY='2026-09-17'
W=[r for r in flights(9) if r['FlightDate'][:10]==DAY];f=lambda v:float(v) if v else 0.0
hm=lambda s:int(s.zfill(4)[:2])*60+int(s.zfill(4)[2:])
# time zones solved from scheduled local times + elapsed time
E=C.defaultdict(C.Counter)
for x in W:
  if x['CRSElapsedTime']:
    d=(hm(x['CRSArrTime'])-hm(x['CRSDepTime'])-int(f(x['CRSElapsedTime'])))%1440
    d=d-1440 if d>720 else d
    E[(x['Origin'],x['Dest'])][d]+=1
G=C.defaultdict(list)
for (o,d),c in E.items(): v=c.most_common(1)[0][0];G[o].append((d,v));G[d].append((o,-v))
off={'ATL':0};q=['ATL'];bad=0
while q:
  a=q.pop(0)
  for b,v in G[a]:
    if b not in off: off[b]=off[a]+v;q.append(b)
    elif off[b]!=off[a]+v: bad+=1
print('airports',len(off),'tz conflicts',bad,{k:off[k] for k in('CHS','ORD','DEN','PHX','LAX','ANC','HNL','SJU') if k in off})
# projection
p1,p2,p0,l0=map(math.radians,(29.5,45.5,37.5,-96));n=(math.sin(p1)+math.sin(p2))/2;c=math.cos(p1)**2+2*n*math.sin(p1);r0=math.sqrt(c-2*n*math.sin(p0))/n
def pj(lon,lat):
  a=n*(math.radians(lon)-l0);r=math.sqrt(max(0,c-2*n*math.sin(math.radians(lat))))/n
  return round(1000*r*math.sin(a),1),round(-1000*(r0-r*math.cos(a)),1)
geo={r['iata_code']:(float(r['longitude_deg']),float(r['latitude_deg'])) for r in csv.DictReader(open(DOWNLOADS/'airports.csv')) if r['iata_code'] and r['type']!='closed'}
city={}
for x in W: city[x['Origin']]=x['OriginCityName'];city[x['Dest']]=x['DestCityName']
A=sorted(off);print('no coords',[a for a in A if a not in geo]);A=[a for a in A if a in geo];ai={a:i for i,a in enumerate(A)}
ap=[[a,city[a],*pj(*geo[a]),off[a]] for a in A]
# states
t=json.load(open(DOWNLOADS/'states-10m.json'));sx,sy=t['transform']['scale'];tx,ty=t['transform']['translate'];arcs=[]
for a in t['arcs']:
  x=y=0;o=[]
  for dx,dy in a: x+=dx;y+=dy;o.append(pj(x*sx+tx,y*sy+ty))
  arcs.append(o)
skip={'02','15','72','78','60','66','69'}
def thin(o,tol=1.1):
  k=[o[0]]
  for p in o[1:-1]:
    if math.dist(p,k[-1])>=tol: k.append(p)
  k.append(o[-1]);return k
polys=[]
for g in t['objects']['states']['geometries']:
  if g['id'] in skip: continue
  for P in ([g['arcs']] if g['type']=='Polygon' else g['arcs']):
    ring=[]
    for i in P[0]:
      s=thin(arcs[i] if i>=0 else arcs[~i]);s=s if i>=0 else s[::-1];ring+=s[1:] if ring else s
    if len(ring)>5: polys.append([round(v,1) for p in ring for v in p])
# planes
T=aircraft();S={}
for r in inventory(2025):
  try: S[tail(r['TAIL_NUMBER'])]=(int(float(r['NUMBER_OF_SEATS'] or 0)),r['MANUFACTURE_YEAR'])
  except ValueError: pass
NM={'B738':'Boeing 737-800','B739':'Boeing 737-900','B737':'Boeing 737-700','B38M':'Boeing 737 MAX 8','B39M':'Boeing 737 MAX 9','B752':'Boeing 757-200','B753':'Boeing 757-300','B763':'Boeing 767-300','B764':'Boeing 767-400','B772':'Boeing 777-200','B77W':'Boeing 777-300','B788':'Boeing 787-8','B789':'Boeing 787-9','B78X':'Boeing 787-10','B712':'Boeing 717','A319':'Airbus A319','A320':'Airbus A320','A321':'Airbus A321','A20N':'Airbus A320neo','A21N':'Airbus A321neo','A332':'Airbus A330-200','A333':'Airbus A330-300','A339':'Airbus A330-900','A359':'Airbus A350-900','BCS1':'Airbus A220-100','BCS3':'Airbus A220-300','E170':'Embraer 170','E75L':'Embraer 175','E75S':'Embraer 175','E145':'Embraer 145','E45X':'Embraer 145','CRJ2':'Bombardier CRJ-200','CRJ7':'Bombardier CRJ-700','CRJ9':'Bombardier CRJ-900'}
tl=[];ti={};cl=[];ci={};F=[];mis=0;skipn=0
for x in W:
  if x['Origin'] not in ai or x['Dest'] not in ai: skipn+=1;continue
  tn=x['Tail_Number'];tn=tn if not tn or tn[0]=='N' else 'N'+tn
  if tn and tn not in ti: ti[tn]=len(tl);s=S.get(tn,(0,''));ty=T.get(tn,('',''));tl.append([tn,NM.get(ty[0],ty[1].title()),s[0],s[1],ty[0]])
  a=x['Reporting_Airline']
  if a not in ci: ci[a]=len(cl);cl.append(a)
  sd=hm(x['CRSDepTime'])-off[x['Origin']];sa=sd+int(f(x['CRSElapsedTime']))
  can=f(x['Cancelled'])==1;div=f(x['Diverted'])==1;st=2 if div else 1 if can else 0
  dd=int(f(x['DepDelay']));dep=sd+dd;wo=dep+int(f(x['TaxiOut']));wn=wo+int(f(x['AirTime']));ar=wn+int(f(x['TaxiIn']))
  ad=int(f(x['ArrDelay']))
  if st==0 and ar-sa!=ad: mis+=1
  F.append([ti.get(tn,-1),ci[a],int(x['Flight_Number_Reporting_Airline']),ai[x['Origin']],ai[x['Dest']],sd,sa,st,dd,ad,wo-dep,wn-wo,ar-wn]+[int(f(x[k])) for k in('CarrierDelay','WeatherDelay','NASDelay','SecurityDelay','LateAircraftDelay')])
F.sort(key=lambda r:r[5]+r[8])
print('flights',len(F),'skipped',skipn,'planes',len(tl),'arrival mismatch',mis,'seats known',sum(t[2]>0 for t in tl),'cancelled',sum(r[7]==1 for r in F),'diverted',sum(r[7]==2 for r in F))
print('time range',min(r[5] for r in F),max(r[6]+r[9] for r in F),'polys',len(polys),'pts',sum(map(len,polys))//2)
xs=[v for p in polys for v in p[::2]];ys=[v for p in polys for v in p[1::2]];print('bounds',min(xs),max(xs),min(ys),max(ys))
s=json.dumps({'a':ap,'t':tl,'c':cl,'f':F,'p':polys},separators=(',',':'));(DATA/'sept17.json').write_text(s);print('KB',len(s)//1024,cl)
