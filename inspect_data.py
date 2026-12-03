"""Reject stale, malformed or unavailable current keyword data."""
import argparse,json,datetime as dt
from pathlib import Path
from collect import fetch,key
def validate(d,now=None,max_hours=48):
    now=now or dt.datetime.now(dt.timezone.utc)
    if d.get('schema')!=1 or d.get('region')!='KR' or d.get('language')!='ko':raise ValueError('schema/locale mismatch')
    age=(now-dt.datetime.fromisoformat(d['generated_at'])).total_seconds()/3600
    if not -.1<=age<=max_hours:raise ValueError('stale or future data')
    rows=d.get('keywords',[])
    if d.get('status')!='observed' or not rows or d.get('keyword_count')!=len(rows):raise ValueError('no current keyword observations')
    seen=set()
    for r in rows:
        k=key(r['keyword'])
        if not k or k in seen or not r.get('evidence'):raise ValueError('invalid/duplicate keyword')
        seen.add(k)
        for e in r['evidence']:
            if key(e['term'])!=k or e['source'] not in ('google_trends_rss','google_autocomplete') or e['observed_at']!=d['generated_at'] or not e['url'].startswith('https://'):raise ValueError('invalid evidence')
    return {'passed':True,'keyword_count':len(rows),'age_hours':round(age,2),'generated_at':d['generated_at'],'note':'Freshness and structure only; not search volume.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--file',type=Path);g.add_argument('--url');a=p.parse_args()
    print(json.dumps(validate(json.loads(a.file.read_bytes() if a.file else fetch(a.url))),ensure_ascii=False))
