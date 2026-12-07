import os,tempfile,unittest
from unittest.mock import patch
os.environ['RADAR_DATA_DIR']=tempfile.mkdtemp()
import app
class RadarTests(unittest.TestCase):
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
