import unittest,tempfile,json
from pathlib import Path
from datetime import datetime,timedelta,timezone
from collect import collect,rss,suggestions
from inspect_data import validate
FEED=b'<rss><channel><item><title>ETF</title><link>https://example.com</link></item></channel></rss>'
def good(u):return b'["ETF",["ETF tax"]]' if 'complete/search' in u else FEED
class Tests(unittest.TestCase):
    def test_rss(self):self.assertEqual(rss(FEED)[0][0],'ETF')
    def test_suggestions(self):self.assertEqual(suggestions(b'["ETF",["ETF tax"]]'),['ETF tax'])
    def test_invalid_rss(self):
        with self.assertRaises(ValueError):rss(b'<html/>')
    def test_collection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);r=collect(good,pause=lambda x:None,directory=p)
            self.assertEqual(r['keyword_count'],2);self.assertTrue(validate(r)['passed'])
            self.assertGreater(len(r['news']),0);self.assertTrue((p/'keywords.csv').exists())
    def test_preserve_failure(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);collect(good,pause=lambda x:None,directory=p);old=(p/'latest.json').read_bytes()
            def bad(u):raise OSError('unavailable')
            r=collect(bad,pause=lambda x:None,directory=p)
            self.assertEqual(r['status'],'unavailable');self.assertEqual(old,(p/'latest.json').read_bytes())
    def test_news_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);collect(good,pause=lambda x:None,directory=p);old=(p/'latest.json').read_bytes()
            def only(u):
                if 'news.google' in u:return FEED
                raise OSError('unavailable')
            r=collect(only,pause=lambda x:None,directory=p)
            self.assertEqual(r['status'],'news_only');self.assertEqual(old,(p/'latest.json').read_bytes())
    def test_stale(self):
        with tempfile.TemporaryDirectory() as d:
            now=datetime.now(timezone.utc);r=collect(good,now=now,pause=lambda x:None,directory=Path(d))
            with self.assertRaises(ValueError):validate(r,now+timedelta(hours=49))
    def test_same_day_union(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);now=datetime.now(timezone.utc);collect(good,now=now,pause=lambda x:None,directory=p)
            def changed(u):return b'["ETF",["new term"]]' if 'complete/search' in u else FEED
            collect(changed,now=now,pause=lambda x:None,directory=p)
            self.assertEqual(len(next(iter(json.loads((p/'history.json').read_text()).values()))),3)
