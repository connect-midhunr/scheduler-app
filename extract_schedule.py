import fitz, re, csv, sys, unicodedata
from datetime import datetime,timedelta
from pathlib import Path
from planner import festival_date, festival_day
from difflib import SequenceMatcher
VENUES=['Kairali','Sree','Nila','Kalabhavan','Tagore','Nishagandhi','Ariesplex 1','Ariesplex 4','Ariesplex 6','New Theatre 1','New Theatre 2','New Theatre 3','Ajantha','Sree Padmanabha','Kripa 1']
def clean(s): return ' '.join(s.split())
def norm(s): return re.sub(r'[^\w]','',unicodedata.normalize('NFKC',s).casefold())
def extract(path):
 rows=[]; issues=[]
 for day,page in enumerate(fitz.open(path),1):
  cells=[d['rect'] for d in page.get_drawings() if 69.9<d['rect'].width<70.3 and 70.5<d['rect'].height<71.5]
  cells.sort(key=lambda r:(round(r.y0),r.x0))
  assert len(cells)==(30 if day in (1,8) else 75),(day,len(cells))
  for i,r in enumerate(cells):
   lines=[]; codes=[]
   for b in page.get_text('dict',clip=r)['blocks']:
    for l in b.get('lines',[]):
     for s in l['spans']:
      t=clean(s['text']); x,y=s['bbox'][:2]
      if not t: continue
      if 'Chakra' in s['font'] or (x>r.x1-9 and len(t)<=2): codes.append((y,t)); continue
      lines.append((y,x,t,s['font']))
   lines.sort(); raw=' '.join(t for y,x,t,f in lines)
   if 'No Screening' in raw or not raw: continue
   times=[(y,t) for y,x,t,f in lines if re.search(r'\d{1,2}:\d{2}\s*(?:AM|PM|Noon|M)\b',t,re.I)]
   event=re.search(r'(\d{1,2}:\d{2}\s*(?:AM|PM))\s*-\s*(\d{1,2}:\d{2}\s*(?:AM|PM))',raw,re.I)
   if event and not re.search(r'Dir\s*:',raw,re.I):
    date=f'2025-12-{day+11:02}'
    start,end=[datetime.strptime(date+' '+t.upper(),'%Y-%m-%d %I:%M %p') for t in event.groups()]
    rows.append(dict(id=f'd{day:02}-{i:02}',day=day,date=date,title=raw[:event.start()].strip(),venue=VENUES[i//5],start=start.isoformat(),end=end.isoformat(),runtime=int((end-start).total_seconds()/60),year='',director='',category='Talk',note='',source_text=raw))
    continue
   if not times or not re.search(r'Dir\s*:',raw,re.I):
    issues.append([day,VENUES[i//5],i%5+1,raw,'Non-film/TBA or missing time/director']);continue
   ts=re.search(r'(\d{1,2}:\d{2})\s*(AM|PM|Noon|M)\b',times[-1][1],re.I)
   suffix=ts[2].upper(); flag=''
   if suffix=='M':suffix='PM';flag='Source prints M; PM confirmed by user'
   if suffix=='NOON':suffix='PM'
   start=datetime.strptime(f'2025-12-{day+11} {ts[1]} {suffix}','%Y-%m-%d %I:%M %p')
   if start.hour<5: flag+=' Midnight/early morning retained on printed date.'
   rt=re.search(r'\b(\d{1,3})\s*/\s*(\d{4})\b',raw)
   if rt: runtime=int(rt[1]);year=rt[2]
   elif raw.startswith('Janani '): runtime=92;year='1999';flag+=' Runtime supplied by user.'
   else:
    m=re.search(r'\b(\d{2,3})\s+Dir\s*:',raw,re.I)
    if not m:issues.append([day,VENUES[i//5],i%5+1,raw,'Missing runtime']);continue
    runtime=int(m[1]);year='';flag+=' Year not printed.'
   title=clean(' '.join(t for y,x,t,f in lines if 'SemiBold' in f and y<times[-1][0]-3 and len(t)>1))
   title=re.sub(r'^Opening Film\s*','',title,flags=re.I)
   if not title:issues.append([day,VENUES[i//5],i%5+1,raw,'Missing title']);continue
   director=re.split(r'Dir\s*:',raw,flags=re.I)[-1].split(times[-1][1])[0].strip()
   rows.append(dict(id=f'd{day:02}-{i:02}',day=day,date=f'2025-12-{day+11:02}',title=title,venue=VENUES[i//5],start=start.isoformat(),end=(start+timedelta(minutes=runtime)).isoformat(),runtime=runtime,year=year,director=director,category=''.join(t for y,t in sorted(codes)),note=flag.strip(),source_text=raw))
  if 2<=day<=7:
   for j,(title,clock) in enumerate([('Meet the Director','11:00 AM'),('Open Forum','5:00 PM')]):
    date=f'2025-12-{day+11:02}';start=datetime.strptime(date+' '+clock,'%Y-%m-%d %I:%M %p')
    rows.append(dict(id=f'd{day:02}-talk{j}',day=day,date=date,title=title,venue='Tagore Premises',start=start.isoformat(),end=(start+timedelta(hours=1)).isoformat(),runtime=60,year='',director='',category='Talk',note='',source_text=title+' @ Tagore Premises'))
 # Verified fallback metadata for films with missing years; preserve official runtimes.
 # Source: https://letterboxd.com/film/the-mysterious-gaze-of-the-flamingo/
 for row in rows:
  if not row['year'] and norm(row['title'].split('/')[0])==norm('The Mysterious Gaze of the Flamingo'):
   row['year']='2025'; row['note']='Release year verified from Letterboxd.'
 for row in rows:
  if norm(row['title'])==norm('Nino') and 'Loquès' in row['director']:
   row['year']='2025'; row['note']='Release year corrected using official IFFK film page and Letterboxd.'
 # Apply confirmed screening corrections before deriving festival dates.
 corrections={'d03-29':'2025-12-15T00:00:00','d07-41':'2025-12-18T12:15:00','d05-29':'2025-12-18T00:00:00'}
 for row in rows:
  if row['id'] in corrections:
   row['start']=corrections[row['id']]
   row['end']=(datetime.fromisoformat(row['start'])+timedelta(minutes=row['runtime'])).isoformat()
   row['note']='User-corrected screening date/time.'
  row['date']=festival_date(row['start'])
  row['day']=festival_day(row['start'])
 # group by normalized primary title; near matches only when same runtime and year
 groups=[]
 old_path=Path(__file__).parent/'data/screenings.csv'
 old={r['id']:r['film_id'] for r in csv.DictReader(old_path.open(encoding='utf-8'))} if old_path.exists() else {}
 next_id=max([int(v[1:]) for v in old.values() if re.fullmatch(r'f\d+',v)]+[0])+1
 for row in rows:
  if row['category']=='Talk': row['film_id']='event-'+row['id']; continue
  key=norm(row['title'].split('/')[0]); match=None
  for k,g in groups:
   if key==k or (row['runtime']==g['runtime'] and row['year']==g['year'] and SequenceMatcher(None,key,k).ratio()>=.90):match=g;break
  if match:row['film_id']=match['film_id']
  else:
   row['film_id']=old.get(row['id'],f'f{next_id:03}');next_id+=1;groups.append((key,row))
 return rows,issues
if __name__=='__main__':
 rows,issues=extract(sys.argv[1]); out=Path(__file__).parent/'data';out.mkdir(exist_ok=True)
 with (out/'screenings.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
 with (out/'review.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.writer(f);w.writerow(['day','venue','slot','source_text','reason']);w.writerows(issues)
 print(len(rows),'screenings',len(set(r['film_id'] for r in rows)),'films',len(issues),'review entries')
 for x in issues:print(x)
