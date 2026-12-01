import json,tempfile,unittest
from pathlib import Path
import preflight_carrera as w
from registro import create,new_career,register,BUILD

class GeneralPreflight(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.reg=create(self.root/'registry.sqlite3');self.cid=new_career(self.reg,'Nueva');self.cur=self.root/'different.fm';self.cur.write_bytes(b'current');self.base=self.root/'previous.fm';self.base.write_bytes(b'base');self.h=w.sha_file(self.cur)[0];self.b=w.sha_file(self.base)[0];register(self.reg,self.b,self.cid,None,20340621,BUILD,'previous','explicit_new_root','c'*64,3);register(self.reg,self.h,self.cid,self.b,20350621,BUILD,'different','explicit_descendant','d'*64,3)
        self.state=dict(status='KNOWN_STATE_READ_ONLY',career=self.cid,checkpoint=self.h,date=20350621,count=3,local_enabled=True,pid=1,nonce='a',loads=2,observed_utc=100,**dict.fromkeys(w.pf.FLAGS,False))
        self.ch=dict(pid=1,nonce='a',loads=2)
    def tearDown(self): self.reg.close();self.tmp.cleanup()
    def test_generic_session(self):self.assertEqual(w.current_state(self.state,self.ch,110),self.state)
    def test_stale_session(self):
        with self.assertRaises(ValueError):w.current_state(self.state,self.ch,281)
    def test_wrong_load(self):
        self.ch['loads']=3
        with self.assertRaises(ValueError):w.current_state(self.state,self.ch,110)
    def test_choose_annual_pair(self):
        files,_=w.make_catalog(self.reg,self.root);self.assertEqual(w.pick_pair(self.reg,self.state,files),(self.cur,(self.b,self.base)))
    def test_unknown_profile_held(self):self.assertEqual(w.scope_args(self.root,self.state,self.b,self.h),(None,None))
    def test_correct_profile(self):
        p=self.root/('alcance_perfil_'+self.cid+'.json');p.write_text(json.dumps(dict(career=self.cid,write_authorized=False,policy='CONFIRMED_SELECTED_MALE_DIVISIONS')));self.assertEqual(w.scope_args(self.root,self.state,self.b,self.h)[1],p)
    def test_foreign_profile(self):
        p=self.root/'profile.json';p.write_text(json.dumps(dict(career='other',write_authorized=False,policy='CONFIRMED_SELECTED_MALE_DIVISIONS')))
        with self.assertRaises(ValueError):w.scope_args(self.root,self.state,self.b,self.h,p)
    def test_wrong_career(self):
        self.state['career']=new_career(self.reg,'Otra');files,_=w.make_catalog(self.reg,self.root)
        with self.assertRaises(ValueError):w.pick_pair(self.reg,self.state,files)
if __name__=='__main__':unittest.main()
