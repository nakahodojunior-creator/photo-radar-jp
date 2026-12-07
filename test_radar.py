import os,tempfile,unittest
from unittest.mock import patch
os.environ['RADAR_DATA_DIR']=tempfile.mkdtemp()
import app
class RadarTests(unittest.TestCase):
 def setUp(self):
  app.robot_cache.clear()
  state=patch.object(app,'state',{'jobs':[],'sources':[],'history':[],'new_count':0,'running':False})
  state.start(); self.addCleanup(state.stop)
 def response(self,status,text='',headers=None):
  r=app.requests.Response(); r.status_code=status; r._content=text.encode(); r.headers.update(headers or {}); return r
 def test_temporary_refusal_recovers(self):
  replies=[self.response(403),self.response(200,'User-agent: *\nDisallow:'),self.response(200,'<h1>Vagas</h1>')]
  with patch.object(app.session,'get',side_effect=replies) as get,patch.object(app.time,'sleep') as sleep:
   self.assertEqual(app.fetch('https://example.org/jobs').h1.text,'Vagas')
   self.assertEqual(get.call_count,3); sleep.assert_any_call(2)
 def test_persistent_refusal_does_not_fetch_page(self):
  with patch.object(app.session,'get',return_value=self.response(403)) as get,patch.object(app.time,'sleep'):
   with self.assertRaises(app.SourceAccessError): app.fetch('https://example.org/jobs')
   self.assertEqual(get.call_count,3)
   self.assertTrue(all(c.args[0]=='https://example.org/robots.txt' for c in get.call_args_list))
 def test_robots_disallow_is_respected(self):
  with patch.object(app.session,'get',return_value=self.response(200,'User-agent: *\nDisallow: /')) as get:
   with self.assertRaises(app.SourceAccessError): app.fetch('https://example.org/jobs')
   self.assertEqual(get.call_count,1)
 def test_robots_challenge_is_not_permission(self):
  with patch.object(app.session,'get',return_value=self.response(200,'<html>Access denied</html>',{'Content-Type':'text/html'})) as get:
   with self.assertRaises(app.SourceAccessError): app.fetch('https://example.org/jobs')
   self.assertEqual(get.call_count,1)
 def test_connection_timeout_recovers(self):
  with patch.object(app.session,'get',side_effect=[app.requests.Timeout(),self.response(200)]) as get,patch.object(app.time,'sleep'):
   self.assertEqual(app.request_page('https://example.org/',12).status_code,200)
   self.assertEqual(get.call_count,2)
 def test_retry_after_is_respected(self):
  with patch.object(app.session,'get',side_effect=[self.response(429,headers={'Retry-After':'12'}),self.response(200)]),patch.object(app.time,'sleep') as sleep:
   app.request_page('https://example.org/',12); sleep.assert_called_once_with(12)
 def test_long_retry_after_stops_scan(self):
  with patch.object(app.session,'get',return_value=self.response(429,headers={'Retry-After':'120'})) as get,patch.object(app.time,'sleep') as sleep:
   self.assertEqual(app.request_page('https://example.org/',12).status_code,429)
   self.assertEqual(get.call_count,1); sleep.assert_not_called()
 def test_blocked_source_keeps_stale_results(self):
  job=app.candidate('test','https://example.org/a','カメラマン','東京 正社員 月給35万円')[0]
  app.state.update(jobs=[job],sources=[{'name':'test','last_success':'2026-12-07T12:00:00+09:00'}])
  with patch.object(app,'SOURCES',[('test','https://example.org','finder')]),patch.object(app,'scan_source',side_effect=app.SourceAccessError('HTTP 403',403)):
   app.scan(); self.assertEqual(app.state['sources'][0]['status'],'blocked'); self.assertTrue(app.state['jobs'][0]['stale'])
   self.assertEqual(app.state['sources'][0]['last_success'],'2026-12-07T12:00:00+09:00')

 def test_filters(self):
  f=lambda t:app.candidate('test','https://example.org/a','カメラマン',t)
  self.assertEqual(f('東京 正社員 月給35万円')[0]['minimum'],350000)
  self.assertFalse(f('東京 正社員 月給30〜40万円'))
  self.assertEqual(f('神奈川 業務委託 日給16,000円')[0]['minimum'],16000)
  self.assertFalse(f('東京 業務委託 日給15,000円'))
  self.assertFalse(f('東京 正社員 月給40万円 募集終了'))
  self.assertFalse(f('大阪 正社員 月給40万円'))
  self.assertFalse(f('東京 正社員 業務委託 月給40万円'))
 def test_schedule(self):
  from datetime import datetime
  self.assertEqual(app.next_scheduled_scan(datetime.fromisoformat("2026-12-07T19:00:00+09:00")),"2026-12-07T20:17:00+09:00")
  self.assertEqual(app.next_scheduled_scan(datetime.fromisoformat("2026-12-07T20:17:00+09:00")),"2026-12-08T02:17:00+09:00")
 def test_stale(self):
  job=app.candidate('test','https://example.org/a','カメラマン','東京 正社員 月給35万円')[0]
  with patch.object(app,'SOURCES',[('test','https://example.org','finder')]),patch.object(app,'scan_source',return_value=([job],'abc',1)):
   app.scan(); self.assertEqual(app.state['new_count'],1); self.assertEqual(len(app.state['history']),1)
  with patch.object(app,'SOURCES',[('test','https://example.org','finder')]),patch.object(app,'scan_source',side_effect=RuntimeError('offline')):
   app.scan(); self.assertTrue(app.state['jobs'][0]['stale']); self.assertEqual(app.state['new_count'],0)
if __name__=='__main__': unittest.main()
