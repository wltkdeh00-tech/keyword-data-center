"""Public Korean keyword signals. Not search volume, CPC or rankings."""
import csv, json, re, time, unicodedata
import urllib.request as req
import urllib.parse as url
import urllib.error as err
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import defaultdict

ROOT=Path(__file__).resolve().parent
KST=timezone(timedelta(hours=9))
SEEDS={
'주식':['배당금','유상증자','자사주','공모주'],
'ETF':['ETF 세금','월배당 ETF','커버드콜'],
'경제':['금리','환율','물가','국채'],
'재테크':['예금 이자','ISA','연금저축','적금'],
'부동산':['주택담보대출','전세','청약'],
'세금':['연말정산','양도소득세','소득공제'],
'산업':['반도체','조선업','로봇','전력기기'],
'원자재':['금 투자','은 투자','구리','원유'],
'생활경제':['건강보험료','자동차세','신용점수'],
'건강':['수면 습관','걷기 운동','영양성분표','건강검진']}
TREND='https://trends.google.com/trending/rss?geo=KR'
def clean(s):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s)).strip()
def key(s):
    return re.sub(r'[^\w]','',clean(s).casefold())
def fetch(u):
    request=req.Request(u,headers={'User-Agent':'KeywordDataCenter/1.0 (public feed reader)','Accept':'application/json, application/rss+xml, application/xml, text/xml, */*'})
    with req.urlopen(request,timeout=10) as r:
        data=r.read(2_000_001)
        if len(data)>2_000_000:raise ValueError('response too large')
        return data
def rss(data):
    root=ET.fromstring(data)
    if root.tag.rsplit('}',1)[-1]!='rss':raise ValueError('unexpected RSS format')
    return [(clean(i.findtext('title','')),i.findtext('link','').strip(),i.findtext('pubDate','')) for i in root.findall('./channel/item')[:35] if clean(i.findtext('title',''))]
def suggestions(data):
    a=json.loads(data.decode('utf-8-sig'))
    if not isinstance(a,list) or len(a)<2 or not isinstance(a[1],list):raise ValueError('unexpected autocomplete format')
    return [clean(v) for v in a[1][:15] if isinstance(v,str) and 1<=len(clean(v))<=120]
def atomic(p,obj):
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(p)
def read(p,default):
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default
def collect(get=fetch,now=None,pause=time.sleep,directory=ROOT/'data'):
    now=(now or datetime.now(KST)).astimezone(KST)
    stamp=now.isoformat();day=now.date().isoformat()
    directory.mkdir(parents=True,exist_ok=True)
    signals=[];status=[]
    def run(source,u,parse,category=None,seed=None):
        try:
            rows=parse(get(u))
            status.append({'source':source,'seed':seed,'category':category,'status':'observed' if rows else 'empty','count':len(rows),'checked_at':stamp,'url':u})
            for row in rows:
                term,link,published=row if isinstance(row,tuple) else (row,u,'')
                if key(term):
                    signals.append({'term':term,'source':source,'category':category,'seed':seed,'url':link if link.startswith('https://') else u,'observed_at':stamp,'published_at':published or None})
            return False
        except Exception as e:
            status.append({'source':source,'seed':seed,'category':category,'status':'unavailable','error':type(e).__name__+': '+str(e)[:160],'checked_at':stamp,'url':u})
            return (isinstance(e,err.HTTPError) and e.code in (401,403,429)) or isinstance(e,(TimeoutError,err.URLError))
    run('google_trends_rss',TREND,rss)
    # Limited unofficial suggestion endpoint. No proxies, CAPTCHA bypass or retries.
    blocked=False
    for cat,seeds in SEEDS.items():
        for seed in seeds:
            u='https://suggestqueries.google.com/complete/search?'+url.urlencode({'client':'firefox','hl':'ko','gl':'KR','q':seed})
            blocked=run('google_autocomplete',u,suggestions,cat,seed)
            pause(1)
            if blocked:break
        if blocked:break
    for cat,seeds in SEEDS.items():
        q=' OR '.join(seeds[:2])
        u='https://news.google.com/rss/search?'+url.urlencode({'q':q+' when:3d','hl':'ko','gl':'KR','ceid':'KR:ko'})
        stop=run('google_news_rss',u,rss,cat)
        pause(1)
        if stop:break
    groups=defaultdict(list)
    for s in signals:
        if s['source']!='google_news_rss':groups[key(s['term'])].append(s)
    history=read(directory/'history.json',{})
    if groups:
        history[day]=sorted(set(history.get(day,[]))|set(groups))
        cutoff=(now.date()-timedelta(days=89)).isoformat()
        history={k:v for k,v in history.items() if cutoff<=k<=day}
        atomic(directory/'history.json',history)
    keywords=[]
    for k,rows in groups.items():
        keywords.append({'keyword':rows[0]['term'],'categories':sorted({r['category'] for r in rows if r['category']}),'sources':sorted({r['source'] for r in rows}),'days_observed_90d':sum(k in v for v in history.values()),'evidence':rows})
    keywords.sort(key=lambda x:(-len(x['sources']),-x['days_observed_90d'],x['keyword']))
    news=[s for s in signals if s['source']=='google_news_rss']
    result={'schema':1,'generated_at':stamp,'region':'KR','language':'ko','status':'observed' if keywords else ('news_only' if news else 'unavailable'),'keyword_count':len(keywords),'keywords':keywords,'news':news,'source_status':status,'limitations':['자동완성 출현은 검색량이 아님','뉴스 제목은 검색어가 아님','정확한 검색량·CPC·검색 순위 미제공','last-attempt.json과 최신 정상 자료 날짜 확인']}
    atomic(directory/'last-attempt.json',result)
    if keywords:
        atomic(directory/'latest.json',result)
        p=directory/'keywords.csv';tmp=p.with_suffix('.tmp')
        with tmp.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['keyword','categories','sources','days_observed_90d','generated_at'])
            w.writerows((x['keyword'],'|'.join(x['categories']),'|'.join(x['sources']),x['days_observed_90d'],stamp) for x in keywords)
        tmp.replace(p)
    return result
if __name__=='__main__':
    r=collect();print(json.dumps({'status':r['status'],'keyword_count':r['keyword_count'],'sources':len(r['source_status'])},ensure_ascii=False))
