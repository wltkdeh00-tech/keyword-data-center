import unittest
from datetime import datetime,timedelta,timezone
from blog_center import sitemap,feed,page,group_news,ical,article,safe,post_db,KST
class TestBlog(unittest.TestCase):
    def test_sitemap(self):
        t,r=sitemap(b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://gossinesan.tistory.com/1</loc></url></urlset>')
        self.assertEqual(t,'urlset');self.assertEqual(len(r),1)
    def test_feed(self):
        r=feed(b'<rss><channel><item><title>Test</title><link>https://example.com/1</link></item></channel></rss>');self.assertEqual(r[0]['title'],'Test')
    def test_page(self):
        p=page(b'<title>Test</title><meta property="og:title" content="T"><h2>One</h2><a href="/1">Link</a>');self.assertEqual(p.meta['og:title'],'T');self.assertEqual(p.headings,['One'])
    def test_group(self):
        rows=[{'term':'기업 유상증자 청약 마감 - A','url':'a'},{'term':'기업 유상증자 청약 마감 - B','url':'b'},{'term':'국채 금리 하락','url':'c'}]
        g=group_news(rows);self.assertEqual(len(g),2);self.assertEqual(g[0]['article_count'],2)
    def test_calendar(self):
        now=datetime(2026,12,3,tzinfo=KST);data=b'BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:CPI\r\nDTSTART:20261204T133000Z\r\nEND:VEVENT\r\nEND:VCALENDAR'
        r=ical(data,now,'bls','https://www.bls.gov');self.assertEqual(r[0]['date'],'2026-12-04T22:30:00+09:00')
    def test_scope(self):
        self.assertTrue(article('https://gossinesan.tistory.com/entry/hello','https://gossinesan.tistory.com'));self.assertFalse(article('https://gossinesan.tistory.com/category/1','https://gossinesan.tistory.com'));self.assertFalse(safe('https://127.0.0.1/'))
    def test_preserve(self):
        class Bad:
            def get(self,*a,**k):raise ValueError('unavailable')
        d=post_db(Bad(),'https://gossinesan.tistory.com',{'posts':[{'url':'https://gossinesan.tistory.com/1','title':'Old'}]},'2026-12-03')
        self.assertEqual(d['status'],'unavailable');self.assertEqual(d['known_count'],1)
