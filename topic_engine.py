"""Topic Intelligence Engine 1.2.0: reproducible editorial shortlist, not Google ranking."""
import argparse, collections, datetime as dt, email.utils, hashlib, json, math, re, unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote,urlsplit
ROOT=Path(__file__).resolve().parent
KST=dt.timezone(dt.timedelta(hours=9))
VERSION='1.2.1'
BAD=re.compile(r'디시|나무위키|갤러리|추천인|쿠폰|무료\s*다운|다운로드|국채보상운동|국책과제|국책은행|로그인|채용|영어로|위키|pdf\s*무료|로봇\s*청소기|로봇\s*장난감|반도체\s*채용|조선업\s*취업',re.I)
HEALTH='건강'
INTENTS=[
 ('tax',r'세금|과세|세액|소득공제|원천징수|절세|비과세|신고'),
 ('calculate',r'계산기|계산|실수령|수익률|이자율'),
 ('eligibility',r'자격|조건|대상|기준|한도'),
 ('risk',r'단점|위험|리스크|손해|주의|불이익'),
 ('timing',r'일정|기간|언제|기준일|발표일|납부일|청약일'),
 ('method',r'방법|하는\s*법|사는\s*법|내는\s*법|개설|신청|가입|전환|매수|납부|해지|출금'),
 ('compare',r'차이|비교|순위|추천|높은|종류'),
 ('outlook',r'전망|상승|하락|수혜주|관련주|예측'),
 ('definition',r'뜻|의미|란|원리|개념')]
INTENTS=[(n,re.compile(p,re.I)) for n,p in INTENTS]
LABEL={'tax':'과세 및 신고 기준','calculate':'계산 기준과 예시','eligibility':'적용 조건과 기준','risk':'주의할 점과 위험','timing':'일정과 확인 방법','method':'이용 절차와 확인 사항','compare':'비교 기준과 차이','outlook':'변동 요인과 확인 지표','definition':'개념과 사례','overview':'핵심 개념과 확인 사항','event':'공식 발표 핵심 내용','calendar':'발표 일정과 주요 확인 지표'}
SYNONYMS={'계좌개설':'계좌 개설','사는법':'사는 법','하는법':'하는 법','내는법':'내는 법','실수령액':'세후 수령액'}
STOP={'관련','정보','정리','확인','방법','기준','대한','이유','핵심','쉽게','하는','어떤','무엇','총정리','알아보기','알아보자','가이드','추천','최신','2026','2025'}
def norm(s):
    s=unicodedata.normalize('NFKC',str(s or '')).lower()
    for a,b in SYNONYMS.items():s=s.replace(a,b)
    return re.sub(r'\s+',' ',s).strip()
def compact(s):return re.sub(r'[^가-힣a-z0-9]','',norm(s))
def intent(s):
    s=norm(s)
    # The task verb beats the subject noun (e.g. ETF tax calculation is a calculation).
    for n in ('calculate','risk','timing','method','compare','eligibility','outlook','definition','tax'):
        p=dict(INTENTS)[n]
        if p.search(s) or (n=='timing' and '시기' in s):return n
    return 'overview'
def parse_date(s):
    if not s:return None
    try:d=dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
    except ValueError:
        try:d=email.utils.parsedate_to_datetime(s)
        except (ValueError,TypeError,OverflowError):return None
    return d.astimezone(KST) if d.tzinfo else None
class Analyzer:
    def __init__(self,use_kiwi=True):
        self.kiwi=None;self.engine='char_ngram_word';self.version=None;self.fallback=None
        if use_kiwi:
            try:
                import kiwipiepy
                self.kiwi=kiwipiepy.Kiwi();self.kiwi.tokenize('경제 투자')
                self.engine='kiwi_plus_char_ngram';self.version=kiwipiepy.__version__
            except Exception as e:self.kiwi=None;self.fallback=type(e).__name__
    @lru_cache(maxsize=24000)
    def features(self,s):
        s=norm(s);words=re.findall(r'[가-힣a-z0-9]+',s)
        if self.kiwi:
            words += [t.form.lower() for t in self.kiwi.tokenize(s) if t.tag.startswith(('NN','SL','SN','VV','VA','XR'))]
        out=collections.Counter('w:'+w for w in words if len(w)>=2 and w not in STOP)
        c=compact(s)
        out.update('c:'+c[i:i+n] for n in (2,3) for i in range(len(c)-n+1))
        return out
class TFIDF:
    def __init__(self,a,texts):
        self.a=a;df=collections.Counter()
        for s in texts:df.update(a.features(s).keys())
        self.idf={k:math.log((len(texts)+1)/(v+1))+1 for k,v in df.items()}
    @lru_cache(maxsize=24000)
    def vector(self,s):
        v={k:(1+math.log(n))*self.idf.get(k,1)*(1.25 if k.startswith('w:') else .65) for k,n in self.a.features(s).items()}
        l=math.sqrt(sum(x*x for x in v.values())) or 1
        return {k:x/l for k,x in v.items()}
    def sim(self,a,b):
        x,y=self.vector(a),self.vector(b)
        if len(x)>len(y):x,y=y,x
        return sum(v*y.get(k,0) for k,v in x.items())
def fetch_local(root,path,attempt,now,max_age,status):
    p=root/path
    try:
        raw=p.read_bytes();d=json.loads(raw)
        stamp=parse_date(d.get('generated_at'))
        if not stamp or not -.1<=(now-stamp).total_seconds()/3600<=max_age:raise ValueError('stale/future timestamp')
        if d.get('status')!='observed':raise ValueError('snapshot not observed')
        a=json.loads((root/attempt).read_bytes()) if attempt else d
        if a.get('status')!='observed' or a.get('generated_at')!=d.get('generated_at'):raise ValueError('latest attempt differs or failed')
        status[path]={'status':'observed','generated_at':d['generated_at'],'sha256':hashlib.sha256(raw).hexdigest(),'count':d.get('count',d.get('keyword_count'))}
        return d
    except (ValueError,TypeError,OSError,KeyError) as e:
        status[path]={'status':'unavailable','reason':str(e)[:180]};return {}
def post_label(p):
    if p.get('title'):return p['title'],'actual_title'
    slug=unquote(urlsplit(p.get('url','')).path).split('/')[-1]
    if re.search('[가-힣a-zA-Z]',slug):return slug.replace('-',' ').replace('_',' '),'url_slug_only'
    return '', 'unknown'
def rows_from(base,expanded,now):
    rows=[];rejected=collections.Counter()
    def add(term,cat,seed,source,url,observed,days=1):
        term=norm(term);seed=norm(seed);stamp=parse_date(observed)
        if not term or not stamp or not url or not str(url).startswith('https://'):rejected['missing_evidence']+=1;return
        if cat==HEALTH:rejected['health_separate']+=1;return
        if BAD.search(term):rejected['irrelevant_or_noise']+=1;return
        # Autocomplete sometimes returns a similar-sounding but unrelated word.
        anchor=compact(seed)
        if source!='google_trends_rss' and anchor and anchor not in compact(term) and compact(seed.split()[0]) not in compact(term):
            rejected['seed_mismatch']+=1;return
        if source=='google_trends_rss':
            if not re.search(r'은행|증권|금리|환율|주가|투자|기업|전선|반도체|보험|금융|애플페이|경제|세금|배당|코스피|코스닥',term):
                rejected['trend_relevance_unconfirmed']+=1;return
            cat=cat or '경제이슈';seed=term
        rows.append({'keyword':term,'category':cat,'seed':seed or term,'source':source,'url':url,'observed_at':observed,'days':max(1,min(90,int(days)))})
    for r in base.get('keywords',[]):
        for e in r.get('evidence',[]):
            add(r['keyword'],e.get('category'),e.get('seed'),e.get('source'),e.get('url'),e.get('observed_at'),r.get('days_observed_90d',1))
    for r in expanded.get('rows',[]):
        add(r['keyword'],r.get('category'),r.get('seed'),r.get('source'),r.get('url'),r.get('observed_at'))
    return rows,dict(rejected)
def make_groups(rows,model):
    # Complete-link-ish anchor rule: never merge just because a shared finance word appears.
    by=collections.defaultdict(list)
    for r in rows:
        n=compact(r['keyword'])
        if n:by[n].append(r)
    buckets=collections.defaultdict(list)
    for group in by.values():
        r=group[0]
        buckets[(r['category'],intent(r['keyword']))].append(group)
    out=[]
    for (cat,i),groups in sorted(buckets.items(),key=lambda x:str(x[0])):
        local=[]
        for g in sorted(groups,key=lambda x:(-len(x[0]['keyword']),x[0]['keyword'])):
            r=g[0];q=r['keyword'];seed=compact(r['seed'])
            target=next((x for x in local if seed in x['seeds'] and min(model.sim(q,t) for t in x['keywords'])>=.72),None)
            if not target:
                target={'category':cat,'intent':i,'keywords':[],'seeds':set(),'evidence':[]};local.append(target)
            target['keywords'].append(q);target['seeds'].update(compact(z['seed']) for z in g);target['evidence'].extend(g)
        out+=local
    return out
def matches(model,q,docs,threshold=.20,limit=3):
    scored=[]
    for d in docs:
        t=d['text'];s=model.sim(q,t)
        if compact(q) and compact(q) in compact(t):s=max(s,.80)
        if s>=threshold:scored.append({**d,'similarity':round(min(s,1),3)})
    return sorted(scored,key=lambda x:(-x['similarity'],x.get('url','')))[:limit]
def title_candidates(q,i,model,posts):
    suffix=LABEL[i]
    q=q.replace('etf','ETF').replace('isa','ISA').replace('cpi','CPI').replace('gdp','GDP')
    # Drafts deliberately do not assert price, return, dates or investment outcomes.
    raw=[(q,'keyword_exact'),(q+', '+suffix,'descriptive'),(q+', 무엇을 확인해야 할까?','question')]
    out=[]
    for t,kind in raw:
        nearest=matches(model,t,posts,.3,1)
        similarity=nearest[0]['similarity'] if nearest else 0
        score=35+20+15
        reasons=['observed keyword preserved','no unsupported result or date']
        if kind=='descriptive':score+=12;reasons.append('explicit reader benefit')
        if kind=='question':score+=7;reasons.append('question format')
        if len(t)>65:score-=12;reasons.append('long title; editorial review')
        if similarity>=.82:score-=20;reasons.append('possible overlap with existing post')
        if kind=='descriptive' and any(w in q for w in suffix.split() if len(w)>=2):score-=5;reasons.append('possible redundant wording')
        out.append({'title':t,'type':kind,'rule_score':score,'reasons':reasons,'nearest_post_similarity':similarity,'status':'draft_requires_editorial_and_serp_review'})
    return sorted(out,key=lambda x:(-x['rule_score'],x['title']))
def rank(root,now=None,use_kiwi=True,limit=20):
    now=now or dt.datetime.now(KST);status={}
    base=fetch_local(root,'latest.json','last-attempt.json',now,48,status)
    exp=fetch_local(root,'blog/expanded-keywords.json','blog/expanded-keywords-attempt.json',now,48,status)
    posts=fetch_local(root,'blog/posts.json','blog/posts-attempt.json',now,72,status)
    off=fetch_local(root,'blog/official.json','blog/official-attempt.json',now,48,status)
    cal=fetch_local(root,'blog/calendar.json','blog/calendar-attempt.json',now,48,status)
    ng=fetch_local(root,'blog/news-groups.json','blog/news-groups-attempt.json',now,48,status)
    rows,rejected=rows_from(base,exp,now)
    pd=[]
    for p in posts.get('posts',[]):
        if p.get('in_current_discovery') is False:continue
        label,kind=post_label(p)
        if label:pd.append({'text':label,'kind':kind,'url':p['url']})
    od=[];nd=[];cd=[]
    for r in off.get('rows',[]):
        d=parse_date(r.get('published_at'))
        if d and 0<=(now-d).total_seconds()<=30*86400:od.append({'text':r['title'],'url':r['url'],'source':r['source'],'published_at':r['published_at']})
    for g in ng.get('groups',[]):
        a=g.get('articles',[])
        if not a:continue
        nd.append({'text':g['title'],'url':a[0]['url'],'article_count':g['article_count']})
    for r in cal.get('rows',[]):
        d=parse_date(r.get('date'))
        if d and now<=d<=now+dt.timedelta(days=30):cd.append({'text':r['title'],'url':r['url'],'date':r['date'],'source':r['source']})
    a=Analyzer(use_kiwi);model=TFIDF(a,[r['keyword'] for r in rows]+[d['text'] for d in pd+od+nd+cd])
    groups=make_groups(rows,model);candidates=[];review=[]
    actual_coverage=sum(d['kind']=='actual_title' for d in pd)/max(1,posts.get('known_count',0)) if posts else 0
    coverage=sum(1 if d['kind']=='actual_title' else .55 for d in pd)/max(1,posts.get('known_count',0)) if posts else 0
    for g in groups:
        # Select actual query, never manufacture a keyword; prefer specific useful search intent.
        q=sorted(g['keywords'],key=lambda q:(intent(q)=='overview',-len(q.split()),-min(len(q),35),q))[0]
        near=matches(model,q,pd,.24,3);official=matches(model,q,od,.30,2);news=matches(model,q,nd,.30,2);calendar=matches(model,q,cd,.30,2)
        i=g['intent'];best=near[0]['similarity'] if near else 0
        actual=any(x['kind']=='actual_title' and (compact(q)==compact(x['text']) or (x['similarity']>=.80 and intent(x['text'])==i and compact(q) in compact(x['text'])) or (x['similarity']>=.90 and intent(x['text'])==i)) for x in near)
        risk='likely_duplicate' if actual else 'manual_overlap_review' if best>=.46 else 'no_close_match_in_available_data' if pd else 'unknown'
        if actual:
            review.append({'keyword':q,'reason':'likely duplicate; editorial review/update rather than new post','matches':near});continue
        observed_sources=sorted({x['source'] for x in g['evidence']})
        days=max(r['days'] for r in g['evidence'])
        # Explicit points are editorial heuristics. Unobserved inputs are neutral or omitted.
        score={
            'observed_query_signal':min(25,10+4*min(3,len(g['keywords'])-1)+min(3,days-1)+ (4 if 'google_trends_rss' in observed_sources else 0)),
            'intent_specificity':15 if i!='overview' else 5,
            'site_content_gap':round(25*(1-best)*coverage+10*(1-coverage),1) if pd else 10,
            'recent_context':min(15,6*bool(official)+4*bool(news)+4*bool(calendar)+3*('google_trends_rss' in observed_sources)),
            'evidence_quality':10 if official else 5,
            'reader_utility':10 if i in ('calculate','tax','eligibility','method','compare','risk') else 6}
        score['site_content_gap']=min(25,score['site_content_gap'])
        # Broad rankings need current comparable figures and are likely hard to differentiate.
        if re.search(r'추천|순위|높은\s*(은행|주식)|전망',q):score['reader_utility']=min(score['reader_utility'],5)
        if risk=='manual_overlap_review':score['site_content_gap']=min(score['site_content_gap'],10)
        c={'candidate_id':hashlib.sha256((q+'|'+i).encode()).hexdigest()[:16],'primary_keyword':q,'related_keywords':g['keywords'],'category':g['category'],'intent':i,'preliminary_score':round(sum(score.values()),1),'components':score,'duplicate_risk':risk,'existing_post_matches':near,'official_matches':official,'news_matches':news,'calendar_matches':calendar,'observed_evidence':sorted(g['evidence'],key=lambda e:compact(e['keyword'])!=compact(q))[:8],'observed_days':days,'title_drafts':title_candidates(q,i,model,pd),'competition':'unverified_live_serp_required','search_volume':None,'cpc':None}
        candidates.append(c)
    # Official releases and dates create independent editorial leads, not observed search queries.
    event_leads=[]
    for d in sorted(od,key=lambda x:parse_date(x['published_at']),reverse=True)[:8]+cd[:8]:
        q=d['text'];event_leads.append({'topic':q,'source':d['source'],'url':d['url'],'published_at':d.get('published_at'),'date':d.get('date'),'related_existing_posts':matches(model,q,pd,.24,2),'keyword_status':'needs_search_validation','competition':'unverified_live_serp_required'})
    ordered=sorted(candidates,key=lambda c:(-c['preliminary_score'],c['primary_keyword']))
    chosen=[];counts=collections.Counter()
    while ordered and len(chosen)<limit:
        pool=[c for c in ordered if counts[c['category']]<3] or ordered
        def utility(c):
            overlap=max((model.sim(c['primary_keyword'],x['primary_keyword']) for x in chosen),default=0)
            return c['preliminary_score']-18*overlap-5*counts[c['category']]
        c=max(pool,key=lambda x:(utility(x),x['preliminary_score'],x['primary_keyword']))
        c['selection_utility']=round(utility(c),2);c['rank']=len(chosen)+1
        chosen.append(c);counts[c['category']]+=1;ordered.remove(c)
    return {'schema':1,'version':VERSION,'generated_at':now.isoformat(),'status':'observed' if chosen else 'unavailable','analysis_engine':a.engine,'kiwi_version':a.version,'fallback':a.fallback,'source_status':status,'input_evidence_count':len(rows),'filtered_counts':rejected,'groups_count':len(groups),'eligible_count':len(candidates),'shortlist_count':len(chosen),'post_coverage':{'known_urls':posts.get('known_count',0),'actual_titles':sum(d['kind']=='actual_title' for d in pd),'url_slug_only':sum(d['kind']=='url_slug_only' for d in pd),'coverage_fraction':round(coverage,3),'verified_title_fraction':round(actual_coverage,3),'private_and_scheduled':'not_available'},'candidates':chosen,'duplicate_review':review[:40],'official_calendar_leads':event_leads,'limitations':['preliminary editorial heuristic, not search rank/volume/CPC/CTR','title drafts require human-language and live SERP review','no semantic identity guarantee; URL slugs are not verified titles','no automatically published article','score not calibrated against traffic yet']}
def verify(d):
    if d['status']!='observed' or not d['candidates']:raise ValueError('no eligible candidates')
    ids=set()
    for c in d['candidates']:
        assert c['candidate_id'] not in ids;ids.add(c['candidate_id'])
        assert 0<=c['preliminary_score']<=100 and c['preliminary_score']==round(sum(c['components'].values()),1)
        assert c['search_volume'] is None and c['cpc'] is None and c['competition']=='unverified_live_serp_required'
        assert c['observed_evidence'] and c['title_drafts'] and c['duplicate_risk']!='likely_duplicate'
        assert any(compact(e['keyword'])==compact(c['primary_keyword']) for e in c['observed_evidence'])
    return True
def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=ROOT/'data');p.add_argument('--no-kiwi',action='store_true');a=p.parse_args()
    from collect import atomic
    d=rank(a.data,use_kiwi=not a.no_kiwi);dest=a.data/'blog';dest.mkdir(parents=True,exist_ok=True)
    atomic(dest/'topic-opportunities-attempt.json',d)
    if d['status']=='observed':
        verify(d);atomic(dest/'topic-opportunities.json',d)
    print(json.dumps({k:d[k] for k in ('status','analysis_engine','input_evidence_count','groups_count','eligible_count','shortlist_count','post_coverage')},ensure_ascii=False))
if __name__=='__main__':main()
