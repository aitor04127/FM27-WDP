import unittest,json,copy
from pathlib import Path
import test_identificar_guardado as matching
from registro_anual import open_ledger
from identificar_guardado import make_guard
from registro import set_enabled
from menu_bridge import integrated_tick

class Beta(unittest.TestCase):
 header=matching.Matching.header;decoded=matching.Matching.decoded
 def setUp(self):
  matching.Matching.setUp(self)
  self.ledger=open_ledger(self.f.root/'annual.sqlite3');self.addCleanup(self.ledger.close)
  self.ref={self.f.bh:dict(date=20280621,count=1,rows=[[1,1,20000101,['Test']]])};self.output=[]
  self.ch=dict(schema=1,pid=1,nonce='a'*32,loads=1,utc=100);self.hp=self.f.root/'history.json'
  self.f.payload['report']['metrics']=dict(delta_pa=dict(distribution=dict(up=1,down=0)))
 def go(self,**kw):
  return integrated_tick(self.f.reg,self.f.cache,self.ledger,self.f.folder,self.f.w,self.f.read,lambda:self.ch,lambda p:True,self.ref,self.output.append,self.hp,clock=lambda:100,gate_factory=lambda r,f:make_guard(r,f,decode_file=self.decoded,read_header=self.header),extractor=kw.pop('extractor',self.f.extract),**kw)
 def reserved(self):return self.ledger.execute('select count(*) from annual_preview').fetchone()[0]
 def test_end_to_end(self):
  r=self.go();self.assertEqual(r['status'],'KNOWN_STATE_READ_ONLY');self.assertEqual(r['evaluation']['status'],'PREVIEW_CACHED');self.assertEqual(self.reserved(),1);self.assertEqual(self.go()['evaluation']['annual_counts'],{'SAME_PREVIEW':1});self.assertEqual(self.f.count,1);self.assertFalse(r['write_authorized']);self.assertEqual(json.loads(self.hp.read_text())['records'],[])
 def test_disabled(self):set_enabled(self.f.reg,self.f.cid,False);r=self.go();self.assertFalse(r['local_enabled']);self.assertEqual(self.f.count,0);self.assertEqual(self.reserved(),0)
 def test_ambiguous(self):
  (self.f.folder/'other.fm').write_bytes(b'other');self.assertEqual(self.go()['status'],'AMBIGUOUS_SAVED_POPULATION');self.assertFalse(self.hp.exists());self.assertEqual(self.reserved(),0)
 def test_pending(self):
  self.assertEqual(self.go(pending=lambda:True)['status'],'BLOCKED');self.assertEqual(self.reserved(),0)
 def test_pending_during_extract(self):
  pending=False
  def ex(a,b):
   nonlocal pending
   pending=True;return self.f.extract(a,b)
  with self.assertRaises(ValueError):self.go(extractor=ex,pending=lambda:pending)
  self.assertEqual(self.reserved(),0)
 def test_reload_during_extraction(self):
  def ex(a,b):self.ch['loads']=2;return self.f.extract(a,b)
  with self.assertRaises(ValueError):self.go(extractor=ex)
  self.assertEqual(self.reserved(),0)
 def test_history_separate(self):
  with self.f.reg:self.f.reg.execute('insert into history values(?,?,?,?,?,?,?,?,?,?,?,?)',(self.f.ah,'2026/27',1,20000101,'Test',110,129,110,130,0,1,'test'))
  self.go();r=json.loads(self.hp.read_text());self.assertEqual(len(r['records']),1);self.assertEqual(r['records'][0]['season'],'2026/27');self.assertEqual(self.reserved(),1)
 def test_unknown_not_published(self):
  self.f.b.write_bytes(b'new unknown');self.assertEqual(self.go()['status'],'UNREGISTERED_POPULATION_CANDIDATE');self.assertFalse(self.hp.exists());self.assertEqual(self.reserved(),0)
if __name__=='__main__':unittest.main()

class Packaging(unittest.TestCase):
 def test_lock_released(self):
  from menu_bridge import exclusive_worker
  import tempfile
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'lock'
   with exclusive_worker(p):
    with self.assertRaises(OSError):
     with exclusive_worker(p):pass
   with exclusive_worker(p):pass
 def test_stage_preserves_registry_and_refs(self):
  from instalar import stage_payload,ROOT,commit
  import tempfile,sqlite3
  from registro import create,new_career
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);old=p/'installed';old.mkdir();c=create(old/'carreras.sqlite3');cid=new_career(c,'personal');c.close()
   (old/'indices_historial.json').write_text('{}');(old/'other.txt').write_text('preserve in backup');dll=p/'dll';dll.write_bytes(b'mock DLL');exe=p/'fmlibre-probe.exe';exe.write_bytes(b'mock probe')
   stage=p/'stage';stage_payload(stage,ROOT,old,dll,exe,p,p/'python.exe')
   c=sqlite3.connect(stage/'carreras.sqlite3');self.assertEqual(c.execute('select id,label from career').fetchone(),(cid,'personal'));c.close();self.assertEqual((stage/'indices_historial.json').read_text(),'{}');self.assertFalse((stage/'other.txt').exists());self.assertTrue(commit(stage,old,p/'backup'));self.assertTrue((p/'backup'/'other.txt').exists())
 def test_no_seed_fallback(self):
  from instalar import stage_payload,ROOT
  import tempfile
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);dll=p/'dll';dll.write_bytes(b'mock')
   with self.assertRaises(ValueError):stage_payload(p/'stage',ROOT,p/'missing',dll,p/'probe',p,p/'python')
   self.assertFalse((p/'stage').exists())
