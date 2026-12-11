import datetime as dt, gzip, json, pathlib, urllib.request, xml.etree.ElementTree as ET, re
from zoneinfo import ZoneInfo
Z=ZoneInfo('Europe/Madrid'); now=dt.datetime.now(Z); today=now.date(); out=pathlib.Path('public'); out.mkdir(exist_ok=True)
sources={'EPGShare01':'https://epgshare01.online/epgshare01/epg_ripper_ES1.xml.gz','EPG Spain':'https://epg-spain.netlify.app/guide.xml','Open EPG':'https://www.open-epg.com/files/spain.xml.gz'}
def stamp(s):
 return int(dt.datetime.strptime(s.strip(),'%Y%m%d%H%M%S %z').timestamp()*1000)
channels={}; reports={}
for name,url in sources.items():
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'GuiaTV/4.0'}),timeout=45) as r: raw=r.read(50_000_001)
  if len(raw)>50_000_000: raise ValueError('Archivo demasiado grande')
  if raw[:2]==b'\x1f\x8b': raw=gzip.decompress(raw)
  root=ET.fromstring(raw); local={}
  for c in root.findall('channel'):
   title=c.findtext('display-name') or c.attrib['id']; icon=c.find('icon'); local[c.attrib['id']]={'name':title,'icon':icon.get('src','') if icon is not None else '', 'programs':[]}
  for p in root.findall('programme'):
   try: s,e=stamp(p.attrib['start']),stamp(p.attrib['stop']); c=local[p.attrib['channel']]
   except (ValueError,KeyError): continue
   if e<=s or e<=int(dt.datetime.combine(today,dt.time(),Z).timestamp()*1000): continue
   c['programs'].append({'start':s,'end':e,'title':p.findtext('title') or 'Sin título','desc':p.findtext('desc') or ''})
  count=sum(len(c['programs']) for c in local.values()); reports[name]={'programs':count,'channels':sum(bool(c['programs']) for c in local.values())}
  for c in local.values():
   if not c['programs']: continue
   k=re.sub(r'[^a-z0-9]','',c['name'].lower()); dest=channels.setdefault(k,{'name':c['name'],'icon':c['icon'],'programs':[]}); existing=dest['programs']; incoming=sorted(c['programs'],key=lambda p:p['start']); baseline=list(existing); existing.extend(p for p in incoming if not any(p['start']<q['end'] and p['end']>q['start'] for q in baseline)); dest['programs']=sorted(existing,key=lambda p:p['start'])
 except Exception as e: reports[name]={'error':str(e)}
(out/'diagnostics.json').write_text(json.dumps(reports,ensure_ascii=False))
if not channels or not any(p['end']>now.timestamp()*1000 for c in channels.values() for p in c['programs']): raise SystemExit('Sin datos vigentes: se conserva la publicación anterior')
dates=[]
for i in range(14):
 d=today+dt.timedelta(days=i); a=dt.datetime.combine(d,dt.time(),Z).timestamp()*1000; b=dt.datetime.combine(d+dt.timedelta(days=1),dt.time(),Z).timestamp()*1000; cs=[]
 for c in channels.values():
  ps=[p for p in c['programs'] if p['start']<b and p['end']>a]
  if ps: cs.append(dict(c,programs=ps))
 if cs:
  dates.append({'date':str(d),'channels':len(cs),'programs':sum(len(c['programs']) for c in cs)}); (out/(str(d)+'.json')).write_text(json.dumps({'updated':int(now.timestamp()*1000),'source':'EPG combinada','channels':cs},ensure_ascii=False))
(out/'index.json').write_text(json.dumps({'dates':dates,'updated':now.isoformat(),'diagnostics':reports},ensure_ascii=False)); (out/'.nojekyll').touch()
