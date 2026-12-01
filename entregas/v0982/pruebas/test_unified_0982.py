import copy, sqlite3, tempfile, unittest, json, hashlib
from pathlib import Path
from unittest.mock import patch
from registro import create, new_career, register, BUILD
from registro_0980 import ORIGINAL, RESULT, load_evidence
from wdp_safety_0982 import assess, UnifiedWorker, ROOT
from wdp_menu_adapter import Worker
import instalar_0982 as installer
BASE='a'*64; CID='fa9aeba8-7eac-5abc-adb3-7f614495edc7'
FLAGS=dict(write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,automatic_playable_detection=False)
class Joint(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.reg=create(self.root/'c.sqlite');new_career(self.reg,'Girona test',CID);register(self.reg,BASE,CID,None,20270621,BUILD,'base','known_original_test','c'*64,63516);register(self.reg,ORIGINAL,CID,BASE,20280621,BUILD,'current','known_original_test','d'*64,64327)
  self.state=dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,career=CID,checkpoint=ORIGINAL,date=20280621,count=64327,**FLAGS)
  self.trial=load_evidence(ROOT/'evidencia_0982'/'escritura.json',ROOT/'evidencia_0982'/'recarga.json')[0]
  self.rows=[dict(uid=t['uid'],birth=f"{t['birth']:08d}"[:4]+'-'+f"{t['birth']:08d}"[4:6]+'-'+f"{t['birth']:08d}"[6:],season_start=2027,competition=22,source='active',ca_before=t['ca'],pa_before=t['pa'],new_pa=t['new_pa'],delta_pa=t['new_pa']-t['pa']) for t in self.trial['targets']]
  self.result=dict(extraction=dict(baseline=BASE,checkpoint=ORIGINAL),scope={'22':dict(status='round_robin_and_table')},annual=dict(rows=self.rows),mode='exact_girona_experimental',**FLAGS)
 def tearDown(self):self.reg.close();self.tmp.cleanup()
 def run_assess(self):return assess(self.reg,self.state,self.result,self.trial)
 def test_actual_receipt_targets(self):
  r=self.run_assess();self.assertEqual(r['exact_disposable_trial_matches'],184);self.assertEqual(r['proposal_count'],184);self.assertEqual(r['legacy_history_matches'],{});self.assertEqual(r['production_eligible'],0);self.assertFalse(r['write_authorized']);self.assertEqual(self.reg.execute('select count(*) from history').fetchone()[0],0)
 def add_history(self,sha,birth=None):
  t=self.trial['targets'][0];b=birth or t['birth'];self.reg.execute('insert into history values(?,?,?,?,?,?,?,?,?,?,?,?)',(sha,'2027/28',t['uid'],b,'player',t['ca'],t['pa'],t['ca'],t['new_pa'],0,t['new_pa']-t['pa'],'legacy'));self.reg.commit()
 def test_on_chain(self):
  self.add_history(ORIGINAL);self.assertEqual(self.run_assess()['legacy_history_matches'],{'LEGACY_HISTORY_ON_CHAIN':1})
 def test_branch(self):
  register(self.reg,'e'*64,CID,BASE,20280621,BUILD,'branch','explicit_descendant','f'*64,64327);self.add_history('e'*64);self.assertEqual(self.run_assess()['legacy_history_matches'],{'LEGACY_HISTORY_OTHER_BRANCH':1})
 def test_birth_conflict(self):
  self.add_history(ORIGINAL,20000101);self.assertEqual(self.run_assess()['legacy_history_matches'],{'UID_BIRTH_CONFLICT':1})
 def test_archive(self):
  self.rows[0]['source']='archive_unverified';r=self.run_assess();self.assertEqual(r['source_counts']['archive_unverified'],1);self.assertEqual(r['local_review_counts']['NON_ACTIVE_STATISTICS'],1)
 def test_duplicate(self):
  self.rows.append(copy.copy(self.rows[0]));self.assertRaises(ValueError,self.run_assess)
 def test_wrong_year(self):
  self.rows[0]['season_start']=2026;self.assertRaises(ValueError,self.run_assess)
 def test_wrong_chain(self):
  self.result['extraction']['baseline']='f'*64;self.assertRaises(ValueError,self.run_assess)
 def test_flags(self):
  self.state['native_save_identity_verified']=True;self.assertRaises(ValueError,self.run_assess)
 def test_other_career_no_trial(self):
  cid=new_career(self.reg,'other');register(self.reg,'1'*64,cid,None,20270621,BUILD,'base','explicit_new_root','c'*64,63516);register(self.reg,'2'*64,cid,'1'*64,20280621,BUILD,'current','explicit_descendant','d'*64,64327);self.state.update(career=cid,checkpoint='2'*64);self.result.update(mode='manual_active_local_only',extraction=dict(baseline='1'*64,checkpoint='2'*64));self.result['scope']['22']['season_start']=2027;r=self.run_assess();self.assertEqual(r['exact_disposable_trial_matches'],0);self.assertEqual(r['production_eligible'],0)
 def test_wrapper(self):
  w=UnifiedWorker(self.root);w.cached=(None,self.result)
  with patch.object(Worker,'__call__',return_value=dict(status='PREVIEW_CACHED',evaluated=3567,write_authorized=False)):
   p=w(self.reg,None,None,None,self.state);self.assertEqual(p['evaluated'],3567);self.assertEqual(p['safety_0982']['exact_disposable_trial_matches'],184)
 def test_wrapper_failure_is_read_only(self):
  w=UnifiedWorker(self.root);w.cached=(None,{})
  with patch.object(Worker,'__call__',return_value=dict(status='PREVIEW_CACHED',write_authorized=False)):
   p=w(self.reg,None,None,None,self.state);self.assertEqual(p['safety_0982']['status'],'BLOCKED_SAFETY_ERROR');self.assertFalse(p['safety_0982']['write_authorized'])
class Installer(unittest.TestCase):
 def test_install_restore_and_preservation(self):
  with tempfile.TemporaryDirectory() as d:
   g=Path(d);f=g/'BepInEx'/'plugins'/'FM27WDPMenu';f.mkdir(parents=True);(g/'fm.exe').touch();(f/'FM27WDPMenu.dll').write_bytes(b'dll');(f/'version.txt').write_text('0.9.49\n');(f/'carreras.sqlite3').write_bytes(b'old-history');(f/'beta_anual.sqlite3').write_bytes(b'old-preview')
   for n in installer.BASE:
    (f/n).parent.mkdir(parents=True,exist_ok=True);(f/n).write_text(n)
   fake={n:installer.sha(f/n) for n in installer.BASE}
   with patch.object(installer,'BASE',fake):
    installer.install(g);installer.install(g);self.assertEqual((f/'carreras.sqlite3').read_bytes(),b'old-history');self.assertEqual((f/'beta_anual.sqlite3').read_bytes(),b'old-preview');self.assertEqual((f/'FM27WDPMenu.dll').read_bytes(),b'dll');installer.install(g,True);self.assertEqual((f/'menu_bridge.py').read_text(),'menu_bridge.py');installer.install(g)
 def test_unknown_install(self):
  with tempfile.TemporaryDirectory() as d:
   self.assertRaises((ValueError,FileNotFoundError),installer.install,Path(d))
if __name__=='__main__':unittest.main()
