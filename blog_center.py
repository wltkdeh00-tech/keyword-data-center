"""Blog Data Center v1.1: public evidence and bounded read-only site checks."""
import json,re,time,hashlib,urllib.request as rq,urllib.parse as up,urllib.error as ue,urllib.robotparser as rp,xml.etree.ElementTree as ET
from html.parser import HTMLParser
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from collections import Counter
from collect import atomic,read,key,clean,suggestions,SEEDS,KST

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
SITES={'roadmap':'https://gossinesan.tistory.com','numberlife':'https://numberlife.pages.dev','filelife':'https://filelife.pages.dev'}
FEEDS={'bok_press':'https://www.bok.or.kr/portal/bbs/B0000552/news.rss?menuNo=200690','bok_weekly':'https://www.bok.or.kr/portal/bbs/P0001726/news.rss?menuNo=200039','fed_monetary':'https://www.federalreserve.gov/feeds/press_monetary.xml'}
CALENDARS={'bls':'https://www.bls.gov/schedule/news_release/bls.ics','bea':'https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics'}
AGENT='KeywordDataCenter/1.1'
ALLOWED={up.urlsplit(x).hostname for x in [*SITES.values(),*FEEDS.values(),*CALENDARS.values(),'https://suggestqueries.google.com']}
def safe(u):
    p=up.urlsplit(u)
    return p.scheme=='https' and p.hostname in ALLOWED and not p.username and not p.password and p.port in (None,443)
class Redirect(rq.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not safe(newurl):raise ValueError('redirect outside allowed public hosts')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
class Reader:
    def __init__(self):
        self.opener=rq.build_opener(Redirect());self.robots={};self.last={};self.cache={};self.blocked=set()
    def raw(self,u):
        if not safe(u):raise ValueError('outside allowed hosts')
        host=up.urlsplit(u).hostname
        if host in self.blocked:raise ValueError('host rate limited; stopped for this run')
        time.sleep(max(0,1.1-(time.monotonic()-self.last.get(host,0))))
        self.last[host]=time.monotonic()
        try:
            with self.opener.open(rq.Request(u,headers={'User-Agent':AGENT}),timeout=8) as r:
                b=r.read(3_000_001)
                if len(b)>3_000_000:raise ValueError('size limit')
                return {'url':r.geturl(),'status':r.status,'body':b,'headers':dict(r.headers)}
        except ue.HTTPError as e:
            if e.code==429:self.blocked.add(host)
            return {'url':u,'status':e.code,'body':b'','headers':dict(e.headers)}
    def get(self,u,obey=True):
        if u in self.cache:return self.cache[u]
        if not safe(u):raise ValueError('outside allowed hosts')
        origin=up.urlsplit(u).scheme+'://'+up.urlsplit(u).netloc
        if obey and up.urlsplit(u).path!='/robots.txt':
            if origin not in self.robots:
                robot=rp.RobotFileParser();r=self.get(origin+'/robots.txt',False)
                if r['status']==200:robot.parse(r['body'].decode('utf-8','replace').splitlines())
                elif r['status'] in (404,410):robot.allow_all=True
                else:robot.disallow_all=True
                self.robots[origin]=robot
            if not self.robots[origin].can_fetch(AGENT,u):raise ValueError('robots access disallowed or unavailable')
        r=self.raw(u);self.cache[u]=r;return r
def body(reader,u,obey=True):
    r=reader.get(u,obey)
    if r['status']!=200:raise ValueError('HTTP '+str(r['status']))
    return r['body']
def local(el):return el.tag.rsplit('}',1)[-1]
def child(el,n):return next((x for x in el if local(x)==n),None)
def val(el,n):
    a=child(el,n);return clean(''.join(a.itertext())) if a is not None else ''
def feed(b):
    root=ET.fromstring(b)
    if local(root) not in ('rss','feed','RDF'):raise ValueError('not a feed')
    out=[]
    for el in root.iter():
        if local(el) not in ('item','entry'):continue
        title=val(el,'title');link=child(el,'link')
        u=(link.get('href') or val(el,'link')) if link is not None else ''
        if title and u.startswith(('https://','http://')):
            out.append({'title':title,'url':u,'published_at':val(el,'pubDate') or val(el,'published') or val(el,'updated') or val(el,'date') or None})
    return out[:100]
def sitemap(b):
    root=ET.fromstring(b);typ=local(root)
    if typ not in ('urlset','sitemapindex'):raise ValueError('not sitemap')
    return typ,[{'url':val(x,'loc'),'lastmod':val(x,'lastmod') or None} for x in root if local(x) in ('url','sitemap') and val(x,'loc')]
def normalized(u):
    p=up.urlsplit(u);return up.urlunsplit((p.scheme,p.netloc,p.path.rstrip('/') or '/', '', ''))
def same(u,site):return safe(u) and up.urlsplit(u).hostname==up.urlsplit(site).hostname
def article(u,site):
    return same(u,site) and bool(re.match(r'^/(entry/[^/]+|[0-9]+)(/)?$',up.urlsplit(u).path))
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.meta={};self.links=[];self.canonical=None;self.headings=[];self.capture=None;self.title='';self.parts=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='meta':
            k=(a.get('property') or a.get('name') or '').lower()
            if k:self.meta[k]=a.get('content') or ''
        if tag=='link' and 'canonical' in (a.get('rel') or '').lower().split():self.canonical=a.get('href')
        if tag=='a' and a.get('href'):self.links.append(a['href'])
        if tag in ('title','h2','h3') and not self.capture:self.capture=tag;self.parts=[]
    def handle_data(self,s):
        if self.capture:self.parts.append(s)
    def handle_endtag(self,tag):
        if self.capture==tag:
            s=clean(' '.join(self.parts))
            if tag=='title':self.title=s
            elif s and len(self.headings)<12:self.headings.append(s[:180])
            self.capture=None
def page(b):
    p=Page();p.feed(b.decode('utf-8','replace'));return p
def post_db(reader,site,old,stamp,limit=18):
    known={r['url']:r.copy() for r in old.get('posts',[])}; discovered={};checks=[]
    pending=[site+'/sitemap.xml'];seen=set();complete=True
    while pending and len(seen)<8:
        u=pending.pop(0)
        if u in seen:continue
        seen.add(u)
        try:
            typ,rows=sitemap(body(reader,u))
            checks.append({'url':u,'status':'observed','count':len(rows)})
            if typ=='sitemapindex':pending.extend(x['url'] for x in rows if same(x['url'],site) and x['url'] not in seen)
            else:
                for x in rows:
                    if article(x['url'],site):discovered[normalized(x['url'])]=x
        except Exception as e:complete=False;checks.append({'url':u,'status':'unavailable','reason':str(e)[:150]})
    if pending:complete=False
    try:
        rows=feed(body(reader,site+'/rss'))
        checks.append({'url':site+'/rss','status':'observed','count':len(rows)})
        for r in rows:
            if article(r['url'],site):
                u=normalized(r['url']);discovered.setdefault(u,{'url':u,'lastmod':None})
                known.setdefault(u,{'url':u}).update(title=r['title'],published_at=r['published_at'],rss_checked_at=stamp)
    except Exception as e:checks.append({'url':site+'/rss','status':'unavailable','reason':str(e)[:150]})
    for u,r in discovered.items():
        k=known.setdefault(u,{'url':u});k['discovered_at']=stamp;k['lastmod']=r.get('lastmod')
    # Never treat an absent URL as deleted; publication status requires direct check.
    for u,k in known.items():k['in_current_discovery']=u in discovered
    ordered=sorted(discovered,key=lambda u:(bool(known[u].get('checked_at')),known[u].get('checked_at',''),u))
    inspected=0
    for u in ordered[:limit]:
        k=known[u]
        try:
            p=page(body(reader,u));m=p.meta
            title=m.get('og:title') or p.title
            if not title:raise ValueError('title missing')
            k.update(title=title,published_at=m.get('article:published_time') or k.get('published_at'),modified_at=m.get('article:modified_time'),category=m.get('article:section'),headings=p.headings,image=m.get('og:image'),canonical=p.canonical,internal_links=sorted({normalized(up.urljoin(u,v)) for v in p.links if article(up.urljoin(u,v),site)})[:50],checked_at=stamp,status='observed')
            inspected+=1
        except Exception as e:k.update(checked_at=stamp,status='unavailable',error=str(e)[:150])
    posts=sorted(known.values(),key=lambda x:(x.get('published_at') or '',x['url']),reverse=True)
    return {'status':'observed' if discovered else 'unavailable','generated_at':stamp,'site':site,'discovered_count':len(discovered),'known_count':len(posts),'titles_count':sum(bool(p.get('title')) for p in posts),'inspected_this_run':inspected,'sitemap_discovery_complete':complete and bool(discovered),'sources':checks,'posts':posts,'limitations':['public URLs only; no drafts/scheduled/private posts','sitemap coverage is not proof of all posts','metadata is refreshed in batches; dates may be missing']}
def tokens(s):
    s=re.sub(r'\s+-\s+[^-]+$','',clean(s))
    return set(re.findall(r'[가-힣a-zA-Z0-9]{2,}',s.lower()))-{'관련','기자','발표','뉴스','오늘','최근','대한','에서','으로'}
def similarity(a,b):
    return len(a&b)/max(1,len(a|b))
def group_news(rows):
    groups=[]
    for r in rows:
        t=tokens(r['term'])
        match=next((g for g in groups if len(t&g['_tokens'])>=3 and similarity(t,g['_tokens'])>=.57),None)
        if match:
            if r['url'] not in {x['url'] for x in match['articles']}:match['articles'].append(r)
        else:groups.append({'title':r['term'],'_tokens':t,'articles':[r]})
    for g in groups:
        g.pop('_tokens');g['article_count']=len(g['articles'])
    return sorted(groups,key=lambda g:-g['article_count'])
def ical(b,now,source,u):
    s=b.decode('utf-8-sig','replace');s=re.sub(r'\r?\n[ \t]','',s)
    if 'BEGIN:VCALENDAR' not in s:raise ValueError('not calendar')
    out=[]
    for block in re.findall(r'BEGIN:VEVENT\r?\n(.*?)\r?\nEND:VEVENT',s,re.S):
        fields={}
        for l in block.splitlines():
            if ':' in l:
                k,v=l.split(':',1);fields[k.split(';')[0]]=(k,v)
        if 'DTSTART' not in fields or 'SUMMARY' not in fields or fields.get('STATUS',('',''))[1]=='CANCELLED':continue
        prop,v=fields['DTSTART']
        try:
            if re.fullmatch(r'\d{8}',v):
                day=datetime.strptime(v,'%Y%m%d').date()
                if not now.date()<=day<=(now+timedelta(days=60)).date():continue
                iso=day.isoformat();precision='date_source_local'
            else:
                if v.endswith('Z'):d=datetime.strptime(v,'%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
                elif 'TZID=' in prop:d=datetime.strptime(v,'%Y%m%dT%H%M%S').replace(tzinfo=ZoneInfo(prop.split('TZID=',1)[1].split(';')[0].strip('"')))
                else:continue
                d=d.astimezone(KST)
                if not now<=d<=now+timedelta(days=60):continue
                iso=d.isoformat();precision='KST'
        except (ValueError,KeyError):continue
        out.append({'title':fields['SUMMARY'][1].replace('\\,',',').replace('\\;',';'),'date':iso,'precision':precision,'source':source,'url':u})
    return sorted(out,key=lambda r:r['date'])
def expand(reader,latest,now):
    candidates=[]
    blocked_terms=('디시','나무위키','갤러리','추천인','쿠폰','다운로드')
    for cat in SEEDS:
        rows=[r for r in latest.get('keywords',[]) if cat in r.get('categories',[]) and 4<=len(r['keyword'])<=45 and not any(x in r['keyword'] for x in blocked_terms) and ' ' in r['keyword']]
        if rows:
            rows.sort(key=lambda r:r['keyword'])
            candidates.append((cat,rows[now.date().toordinal()%len(rows)]['keyword']))
    rows=[];status=[]
    for cat,q in candidates[:10]:
        u='https://suggestqueries.google.com/complete/search?'+up.urlencode({'client':'firefox','hl':'ko','gl':'KR','q':q})
        try:
            vals=suggestions(body(reader,u,False))
            status.append({'seed':q,'category':cat,'url':u,'status':'observed' if vals else 'empty','count':len(vals)})
            rows.extend({'keyword':v,'seed':q,'category':cat,'source':'google_autocomplete','url':u,'observed_at':now.isoformat()} for v in vals if key(v)!=key(q))
        except Exception as e:
            status.append({'seed':q,'category':cat,'status':'unavailable','url':u,'reason':str(e)[:150]})
            if 'HTTP 403' in str(e) or 'HTTP 429' in str(e):break
    dedup={}
    for r in rows:dedup.setdefault(key(r['keyword']),r)
    return {'status':'observed' if dedup else 'unavailable','rows':list(dedup.values()),'sources':status,'note':'seed expansion suggestions; not search volume or ranking'}
def audit_site(reader,site,stamp):
    checks=[]
    for path in ('/robots.txt','/sitemap.xml','/ads.txt','/'):
        u=site+path
        try:
            r=reader.get(u,obey=path not in ('/robots.txt','/ads.txt'))
            x={'url':u,'final_url':r['url'],'http':r['status'],'status':'observed','bytes':len(r['body'])}
            if r['status']==200 and path=='/':
                p=page(r['body']);x.update(title=p.meta.get('og:title') or p.title,description_present=bool(p.meta.get('description')),canonical=p.canonical,robots=p.meta.get('robots'),image=p.meta.get('og:image'),internal_links=len({v for v in p.links if same(up.urljoin(u,v),site)}))
                links=sorted({normalized(up.urljoin(u,v)) for v in p.links if same(up.urljoin(u,v),site) and up.urlsplit(up.urljoin(u,v)).path not in ('','/') and not up.urlsplit(up.urljoin(u,v)).query})[:5]
                x['sample_internal_links']=[]
                for v in links:
                    try:x['sample_internal_links'].append({'url':v,'http':reader.get(v)['status']})
                    except Exception as e:x['sample_internal_links'].append({'url':v,'status':'unavailable','reason':str(e)[:100]})
            if r['status']==200 and path=='/sitemap.xml':
                typ,rows=sitemap(r['body']);x.update(sitemap_type=typ,entries=len(rows))
            if r['status']==200 and path=='/ads.txt':
                x['google_publisher_present']=bool(re.search(r'(?im)^\s*google\.com,\s*pub-\d+',r['body'].decode('utf-8','replace')))
            if r['status']==200 and path=='/robots.txt':
                x['robots_rules_present']=bool(re.search(rb'(?im)^\s*user-agent:',r['body']))
            checks.append(x)
        except Exception as e:checks.append({'url':u,'status':'unavailable','reason':str(e)[:150]})
    return {'site':site,'generated_at':stamp,'checks':checks}
def main():
    now=datetime.now(KST);stamp=now.isoformat();reader=Reader();dest=DATA/'blog';dest.mkdir(parents=True,exist_ok=True)
    latest=read(DATA/'latest.json',{});report={}
    def save(name,d,good):
        d={'schema':1,'generated_at':stamp,**d};atomic(dest/(name+'-attempt.json'),d)
        if good:atomic(dest/(name+'.json'),d)
        report[name]={'status':d.get('status'),'count':d.get('count',0),'path':'data/blog/'+name+'-attempt.json','latest_path':'data/blog/'+name+'.json' if (dest/(name+'.json')).exists() else None}
    def execute(name,fn):
        try:
            d,good=fn();save(name,d,good)
        except Exception as e:save(name,{'status':'unavailable','reason':type(e).__name__+': '+str(e)[:180]},False)
    def posts():
        d=post_db(reader,SITES['roadmap'],read(dest/'posts.json',{}),stamp);d['count']=d['known_count'];return d,d['status']=='observed'
    def expansions():
        d=expand(reader,latest,now);d['count']=len(d['rows']);return d,d['status']=='observed'
    def sources(mapping,calendar=False):
        rows=[];states=[]
        for name,u in mapping.items():
            try:
                # Explicitly published RSS/ICS endpoints; no scraping around access restrictions.
                rr=ical(body(reader,u,False),now,name,u) if calendar else [{**r,'source':name} for r in feed(body(reader,u,False))]
                rows.extend(rr);states.append({'source':name,'url':u,'status':'observed' if rr else 'empty','count':len(rr)})
            except Exception as e:states.append({'source':name,'url':u,'status':'unavailable','reason':str(e)[:150]})
        d={'status':'observed' if rows else 'unavailable','count':len(rows),'rows':rows,'sources':states}
        return d,bool(rows)
    def news():
        age=(now-datetime.fromisoformat(latest['generated_at'])).total_seconds()/3600
        if age<-.1 or age>48:raise ValueError('stale keyword snapshot')
        g=group_news(latest.get('news',[]));return {'status':'observed' if g else 'unavailable','count':len(g),'groups':g,'input_count':len(latest.get('news',[])),'source_generated_at':latest['generated_at'],'note':'headline similarity only; verify event identity and official sources'},bool(g)
    def audit():
        ss=[audit_site(reader,s,stamp) for s in SITES.values()]
        count=sum(len(x['checks']) for x in ss);observed=sum(c['status']=='observed' for x in ss for c in x['checks'])
        return {'status':'observed' if observed else 'unavailable','count':count,'observed_checks':observed,'sites':ss,'note':'HTTP/metadata samples; not search-engine indexing, approval or ranking'},bool(observed)
    for name,fn in [('posts',posts),('expanded-keywords',expansions),('official',lambda:sources(FEEDS)),('calendar',lambda:sources(CALENDARS,True)),('news-groups',news),('site-audit',audit)]:execute(name,fn)
    atomic(dest/'manifest.json',{'schema':1,'version':'1.1.0','generated_at':stamp,'modules':report,'note':'check attempt status and timestamps before using latest snapshots; no private data or paid APIs'})
    print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
