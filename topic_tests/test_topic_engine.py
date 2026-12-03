import unittest,tempfile,json
from pathlib import Path
from datetime import datetime
from topic_engine import Analyzer,TFIDF,rows_from,make_groups,rank,verify,KST,post_label,title_candidates,compact
NOW=datetime(2026,12,3,15,tzinfo=KST)
def ev(q,cat='ETF',seed='ETF 세금'):
    return {'keyword':q,'categories':[cat],'days_observed_90d':1,'evidence':[{'term':q,'category':cat,'seed':seed,'source':'google_autocomplete','url':'https://example.com/evidence','observed_at':NOW.isoformat()}]}
def save(root,path,obj):
    p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8')
class Tests(unittest.TestCase):
    def test_noise(self):
        r,x=rows_from({'keywords':[ev('ETF 세금 계산'),ev('국책과제','경제','국채'),ev('걷기 운동','건강','걷기')]},{},NOW)
        self.assertEqual(len(r),1);self.assertEqual(sum(x.values()),2)
    def test_similarity(self):
        a=Analyzer(False);m=TFIDF(a,['ETF 세금 계산','ETF 세금 계산기','원유 가격 전망'])
        self.assertGreater(m.sim('ETF 세금 계산','ETF 세금 계산기'),m.sim('ETF 세금 계산','원유 가격 전망'))
    def test_slug(self):
        self.assertEqual(post_label({'url':'https://x/entry/ETF-세금'})[1],'url_slug_only')
    def test_titles(self):
        a=Analyzer(False);m=TFIDF(a,['ETF 세금'])
        self.assertEqual(len(title_candidates('ETF 세금','tax',m,[])),3)
    def test_rank(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);data={'status':'observed','generated_at':NOW.isoformat(),'keywords':[ev('ETF 세금 계산'),ev('ETF 세금 신고'),ev('ETF 세금 원천징수')]}
            for x in ['latest.json','last-attempt.json']:save(p,x,data)
            r=rank(p,NOW,False);self.assertTrue(verify(r));self.assertGreater(r['shortlist_count'],0)
            self.assertEqual(r,rank(p,NOW,False))
    def test_stale_attempt(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);data={'status':'observed','generated_at':NOW.isoformat(),'keywords':[ev('ETF 세금 계산')]}
            save(p,'latest.json',data);save(p,'last-attempt.json',{'status':'unavailable','generated_at':NOW.isoformat()})
            self.assertEqual(rank(p,NOW,False)['status'],'unavailable')
    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);data={'status':'observed','generated_at':NOW.isoformat(),'keywords':[ev('ETF 세금 계산')]}
            for x in ['latest.json','last-attempt.json']:save(p,x,data)
            post={'status':'observed','generated_at':NOW.isoformat(),'known_count':1,'posts':[{'title':'ETF 세금 계산','url':'https://x/entry/1'}]}
            for x in ['blog/posts.json','blog/posts-attempt.json']:save(p,x,post)
            r=rank(p,NOW,False);self.assertEqual(r['shortlist_count'],0);self.assertEqual(len(r['duplicate_review']),1)
