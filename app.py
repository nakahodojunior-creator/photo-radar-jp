import json, re, time, threading, hashlib, unicodedata, os
from datetime import timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup

ROOT=Path(__file__).parent
DATA=Path(os.getenv('RADAR_DATA_DIR',str(ROOT/'site'))); DATA.mkdir(parents=True,exist_ok=True); DB=DATA/'data.json'
INTERVAL=max(3600,int(os.getenv('RADAR_INTERVAL_SECONDS','21600')))
SOURCES=[
 ('Cameraman NET','https://camera.web-channel.net/job/job.html','camera'),
 ('FiNDER','https://cameraman-recruit.com/offer/search.html','finder'),
 ('PhotoJob','https://photojob.jp/shutoken/','photojob'),
 ('Harowaka','https://www.harowaka.com/photograph/shashin/','directory'),
 ('TOTTA','https://www.totta.in/service/wanted','registration'),
 ('PIXTA On Demand','https://od.pixta.jp/photographers/entry/','registration'),
 ('pro.foto','https://pro.foto.ne.jp/entry.html','registration'),
 ('PhotoReco JOB','https://job.photoreco.com/','registration'),
 ('Shootmatch','https://shootmatch.jp/','registration'),
 ('AMI','https://ami.works/','registration'),
 ('DeltaPhoto','https://www.delta.photo/creator/wanted','registration'),
 ('OurPhoto','https://our-photo.co/photographer-entry','registration'),
 ('Seeray Photo','https://seerayphoto.com/Recruit-photographer','registration')]
REGION=re.compile(r'東京|神奈川|横浜|川崎|平塚|湘南|茅ヶ崎|藤沢|全国|関東')
ROLE=re.compile(r'カメラマン|フォトグラファー|写真撮影|写真家|撮影スタッフ')
EMP=re.compile(r'正社員|正職員'); FREE=re.compile(r'業務委託|フリーランス|フリーカメラマン|外部パートナー|個人事業主|フリー\b')
CLOSED=re.compile(r'掲載終了|募集終了|受付終了しました|募集を終了|掲載を終了')
USER='PhotoRadarPersonal/3.0'; session=requests.Session(); session.headers['User-Agent']=USER
lock=threading.Lock(); scan_lock=threading.Lock(); robot_cache={}
state={'jobs':[], 'sources':[], 'last_scan':None, 'running':False, 'history':[], 'new_count':0, 'next_scan':None}
if DB.exists():
 try: state.update(json.loads(DB.read_text())); state['running']=False
 except (ValueError,OSError): pass

def norm(s): return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s)).strip()
def now(): return datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')
def next_scheduled_scan(current=None):
 current=current or datetime.now(ZoneInfo("Asia/Tokyo"))
 current=current.astimezone(ZoneInfo("Asia/Tokyo"))
 for day in range(2):
  for hour in (2,8,14,20):
   scheduled=(current+timedelta(days=day)).replace(hour=hour,minute=17,second=0,microsecond=0)
   if scheduled>current: return scheduled.isoformat(timespec="seconds")

def save():
 tmp=DB.with_suffix('.tmp'); tmp.write_text(json.dumps(state,ensure_ascii=False,indent=2)); tmp.replace(DB)
class SourceAccessError(RuntimeError):
 def __init__(self,message,status=None):
  super().__init__(message); self.status=status

def request_page(url,timeout):
 # Retry transient refusals without changing identity, network or access rules.
 for attempt in range(3):
  response=None
  try:
   response=session.get(url,timeout=timeout,allow_redirects=True)
  except (requests.Timeout,requests.ConnectionError):
   if attempt==2: raise
  else:
   if response.status_code not in (403,408,429,500,502,503,504) or attempt==2: return response
   retry_after=response.headers.get('Retry-After','')
   if retry_after.isdigit() and int(retry_after)>60: return response
  delay=(2,5)[attempt]
  if response is not None and response.headers.get('Retry-After','').isdigit():
   delay=max(delay,int(response.headers['Retry-After']))
  time.sleep(delay)

def fetch(url):
 p=urlsplit(url); host=p.scheme+'://'+p.netloc
 if host not in robot_cache:
  r=request_page(host+'/robots.txt',12)
  if r.status_code==404: robot_cache[host]=None
  elif r.ok:
   if 'html' in r.headers.get('Content-Type','').lower() or r.text.lstrip().lower().startswith(('<!doctype html','<html')):
    raise SourceAccessError('O site devolveu uma página HTML em vez de robots.txt; consulta suspensa.')
   rp=RobotFileParser(); rp.parse(r.text.splitlines()); robot_cache[host]=rp
  else: raise SourceAccessError('robots.txt indisponível após novas tentativas: HTTP '+str(r.status_code),r.status_code)
 rp=robot_cache[host]
 if rp and not rp.can_fetch(USER,url): raise SourceAccessError('Consulta não permitida pelo robots.txt',403)
 time.sleep(1.0)
 r=request_page(url,18)
 if not r.ok: raise SourceAccessError('Página indisponível após novas tentativas: HTTP '+str(r.status_code),r.status_code)
 if len(r.content)>5_000_000: raise RuntimeError('Página grande demais')
 return BeautifulSoup(r.content,'html.parser')

# Only explicit compensation with a unit. Ranges use the lower bound.
NUM=r'(\d[\d,]*(?:\.\d+)?)'; RANGE=r'(?:\s*万円?\s*)?\s*[~〜～−–-]\s*'+NUM
PAT=re.compile(r'(月給|月額|日給|日当|1件あたり|1件|1日あたり|1日|1回|撮影1件|案件単価)\s*[:：]?\s*(?:¥|￥)?\s*'+NUM+r'(?:\s*(万?円?)\s*[~〜～−–-]\s*(?:¥|￥)?\s*'+NUM+r')?\s*(万円|万|円)')
def amounts(text):
 t=norm(text); out=[]
 for m in PAT.finditer(t):
  unit,lo,lo_unit,hi,final_unit=m.groups(); a=float(lo.replace(',','')); a=int(a*(10000 if (lo_unit or final_unit).startswith('万') else 1)); b=None if hi is None else int(float(hi.replace(',',''))*(10000 if final_unit.startswith('万') else 1)); out.append(('fixed' if unit in ('月給','月額') else 'freelance',a,b,m.group()))
 # Suffix forms such as 20,000円/日 and 20,000円/件.
 for m in re.finditer(NUM+r'\s*(万円|円)\s*[/／]\s*(月|日|件|回)',t):
  n,u,unit=m.groups(); out.append(('fixed' if unit=='月' else 'freelance',int(float(n.replace(',',''))*(10000 if u=='万円' else 1)),None,m.group()))
 return out

def candidate(name,url,title,txt,require_region=True):
 t=norm(txt); title=norm(title)
 if CLOSED.search(t) or not ROLE.search(title) or (require_region and not REGION.search(t)): return []
 if re.search(r'アシスタント募集|アシスタントのお仕事|ヘアメイク募集',title): return []
 matches=[]
 for typ,lo,hi,ev in amounts(t):
  if typ=='fixed' and not EMP.search(t): continue
  if typ=='freelance' and not FREE.search(t): continue
  # ambiguous mixed job types are reviewed at the source, not automatically approved
  if EMP.search(t) and FREE.search(t): continue
  if lo<(350000 if typ=='fixed' else 16000): continue
  key=hashlib.sha256((url+typ).encode()).hexdigest()[:20]
  matches.append(dict(id=key,source=name,url=url,title=title[:250],kind=typ,minimum=lo,maximum=hi,evidence=ev,region=' / '.join(dict.fromkeys(REGION.findall(t)))[:100],seen=now()))
 return matches

def clean(soup):
 for x in soup.select('script,style,noscript,nav,footer,header'): x.decompose()
 return soup

def nearby(a,kind):
 for p in list(a.parents)[:9]:
  if p.name in ('html','body','main'): break
  t=norm(p.get_text(' ',strip=True))
  if len(t)<3500 and ('給与' in t or '報酬' in t) and amounts(t): return t
 return norm(a.get_text(' ',strip=True))

def scan_source(name,url,mode):
 soup=clean(fetch(url)); jobs=[]; count=0
 digest=hashlib.sha256(norm(soup.get_text(' ',strip=True)).encode()).hexdigest()
 if mode in ('registration','directory'): return jobs,digest,0
 pages=[(url,soup)]
 if mode=='camera':
  for path in ['jobcate_1_105_110.html','jobcate_1_105_111.html']:
   u=urljoin(url,path); pages.append((u,clean(fetch(u))))
 if mode=='photojob':
  for path in ['tokyo/','kanagawa/']:
   u=urljoin(url,path); pages.append((u,clean(fetch(u))))
 seen=set()
 for base,doc in pages:
  for a in doc.select('a[href]'):
   u=urljoin(base,a['href']); text=norm(a.get_text(' ',strip=True))
   if urlsplit(u).scheme not in ('http','https') or urlsplit(u).netloc!=urlsplit(base).netloc or u in seen: continue
   if mode=='finder' and not re.search(r'/offer/view\.html\?no=',u): continue
   if mode=='photojob' and not re.search(r'/jobs/[^/]+/?$',u): continue
   if mode=='camera' and not re.search(r'/job/job_(?:detail|mail|view)[^/]*\?',u): continue
   if not ROLE.search(text):
    if mode=='finder': continue
    if mode=='camera': continue
    if mode=='photojob' and not ROLE.search(nearby(a,mode)): continue
   seen.add(u); count+=1
   # Candidate extracted from one listing card; do not aggregate all salaries on page.
   txt=nearby(a,mode); title=text
   head=a.find(['h2','h3','h4']); title=norm(head.get_text(' ',strip=True)) if head else text
   if mode=='photojob' and not head: title=text.split('給与・報酬')[0][:200]
   jobs.extend(candidate(name,u,title,txt))
 return jobs,digest,count

def scan():
 if not scan_lock.acquire(False): return
 try:
  with lock: state['running']=True; old={s['name']:s for s in state['sources']}; previous={j['id']:j for j in state['jobs']}
  results=[]; statuses=[]; robot_cache.clear()
  for name,url,mode in SOURCES:
   s={'name':name,'url':url,'mode':mode,'checked':now(),'last_success':old.get(name,{}).get('last_success') or (old.get(name,{}).get('checked') if old.get(name,{}).get('status')=='ok' else None)}
   try:
    found,digest,n=scan_source(name,url,mode); s.update(status='ok',last_success=now(),hash=digest,changed=bool(old.get(name,{}).get('hash') and old[name]['hash']!=digest),count=n,matches=len(found));
    if mode in ('camera','finder','photojob') and n==0: s['status']='review'; s['error']='Nenhum link de vaga reconhecido; confira a estrutura da página.'
    for j in found: j['first_seen']=previous.get(j['id'],{}).get('first_seen',j['seen']); results.append(j)
   except SourceAccessError as e:
    s.update(status='blocked' if e.status in (401,403) or e.status is None else 'error',error=str(e)[:250],http_status=e.status,hash=old.get(name,{}).get('hash'))
   except Exception as e: s.update(status='error',error=str(e)[:250],hash=old.get(name,{}).get('hash')) 
   # Keep earlier matches if the source cannot be checked; flag them as stale.
   if s['status']!='ok':
    for j in previous.values():
     if j['source']==name: results.append(dict(j,stale=True))
   statuses.append(s)
  with lock:
   jobs=list({j['id']:j for j in results}.values())
   history={j['id']:j for j in state['history']}
   for j in jobs:
    if not j.get('stale'): history[j['id']]=j
   new_count=sum(j['id'] not in previous and not j.get('stale') for j in jobs)
   state.update(jobs=jobs,sources=statuses,last_scan=now(),running=False,new_count=new_count,history=sorted(history.values(),key=lambda j:j['seen'],reverse=True)[:1000],next_scan=next_scheduled_scan())
   save()
 finally:
  with lock: state['running']=False
  scan_lock.release()

if __name__=="__main__":
 scan()
 print(f"Consulta concluída: {len(state['jobs'])} resultados, {state['new_count']} novos.")

 if os.getenv('GITHUB_STEP_SUMMARY'):
  import html
  sources=state['sources']; ok=sum(s['status']=='ok' for s in sources)
  report=[f"## Coleta: {ok}/{len(sources)} fontes acessíveis",f"{len(state['jobs'])} resultados (incluindo eventuais registros desatualizados).","","| Fonte | Situação | Detalhe |","|---|---|---|"]
  for source in sources:
   detail=html.escape(source.get('error','')).replace('|','&#124;').replace('\n',' ')
   report.append(f"| {source['name']} | {source['status']} | {detail} |")
  with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as summary: summary.write('\n'.join(report)+'\n')
