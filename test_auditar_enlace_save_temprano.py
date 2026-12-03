import copy
import json
import unittest
from contextlib import closing
from auditar_enlace_save_temprano import correlate
from captura_save_temprana import capture_once
from diagnostico_sesion import DiagnosticRecorder, make_observation
from auditar_ascendencia_observada import audit
from registro_observado import capture_multifactor
import test_registro_observado as fixtures


class EarlyLink(unittest.TestCase):
    def setUp(self):
        # Real archived event and population profiles; temporary DB and synthetic
        # second SAVE, never a real game process or a real .fm write.
        self.fixture=fixtures.MultifactorPersistence('test_repeat_is_idempotent')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        f=self.fixture;f.anchor(f.a);self.a=f.a;self.b=f.b
        self.local=f.folder/'local';self.plugin=f.folder/'plugin';self.plugin.mkdir()
        from registro import create
        # Copy existing production registry for the read-only auditor.
        with closing(create(self.plugin/'carreras.sqlite3')) as reg:f.reg.backup(reg)
        a,b=f.records;log=f.folder/'events.jsonl';log.write_text(''.join(json.dumps(e)+'\n' for e in a['events']))
        out=capture_multifactor(self.local,f.reg,a['gate'],f.advice(a),log,lambda:a['challenge'],a['challenge'],lambda:a['captured_utc'],lambda:None,origin='MENU_MULTIFACTOR_READ_ONLY')
        self.assertEqual(out['status'],'OBSERVATION_RECORDED')
        self.old=DiagnosticRecorder(self.local).load()[0]
        self.graph=audit(self.plugin,[],self.local,persistent_only=True)['graph']
        self.name=b['gate']['inventory'][self.b][0]
        games=f.folder/'games';games.mkdir();path=games/self.name;path.write_bytes(b'simulated archive bytes')
        log.write_text(''.join(json.dumps(e)+'\n' for e in b['events']))
        self.early=capture_once(self.local,games,log,lambda:b['challenge'],lambda:b['captured_utc'],lambda:True,b['challenge']['pid'],hasher=lambda p:(self.b,p.stat()))
        self.assertIsNotNone(self.early)
        rows=copy.deepcopy(b['events']);extra=copy.deepcopy(rows[3:6]);base=rows[-1]['utc']+15000
        for i,row in enumerate(extra):row['seq']=7+i;row['utc']=base+i
        extra[0]['detail']['fields']=[];extra[0]['detail']['count']=0;rows+=extra
        t=rows[-1]['utc']//1000+60;ch=dict(b['challenge'],utc=t,observer_cursor=dict(b['challenge']['observer_cursor'],seq=9))
        self.later=make_observation(b['gate'],b['menu'],rows,ch,ch,t)
        self.assertIsNotNone(self.later)
    def check(self,early=None,records=None,graph=None):
        return correlate(self.graph if graph is None else graph,self.a,self.b,self.name,[self.early] if early is None else early,[self.old,self.later] if records is None else records)
    def test_second_save_preserves_candidate_not_parent(self):
        before=copy.deepcopy(self.graph);r=self.check();self.assertEqual(r['status'],'EARLY_SAVE_LINK_CANDIDATE_ONLY',r)
        self.assertEqual(r['evidence']['later_saves'],[7]);self.assertTrue(r['unresolved_later_saves']);self.assertIsNone(r['selected_parent']);self.assertFalse(r['native_lineage_verified']);self.assertFalse(r['write_authorized']);self.assertEqual(before,self.graph)
    def test_no_receipt(self):self.assertEqual(self.check(early=[])['status'],'EARLY_RECEIPT_MISSING')
    def test_tampered_prefix(self):
        r=self.check(early=[dict(self.early,event_prefix_sha='0'*64)]);self.assertEqual(r['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_missing_source_archive(self):self.assertEqual(self.check(records=[self.later])['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_wrong_session(self):
        e=copy.deepcopy(self.early);e['nonce']='b'*32;e['challenge']['nonce']='b'*32;self.assertEqual(self.check(early=[e])['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_partial_population_blocks(self):
        r=copy.deepcopy(self.later);c=next(c for c in r['gate']['candidates'] if c['sha']==self.b);c['undecoded']=1;c['matched']-=1
        self.assertEqual(self.check(records=[self.old,r])['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_conflicting_parent_blocks(self):
        g=copy.deepcopy(self.graph);g['components'].append(dict(files=[self.b],issues=['MULTIPLE_OBSERVED_PARENTS'],career_candidate=None,parent_candidates={self.b:['e'*64]}))
        self.assertEqual(self.check(graph=g)['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_later_load_blocks(self):
        r=copy.deepcopy(self.later);rows=r['events'][:6];extra=copy.deepcopy(rows[1:3]);base=rows[-1]['utc']+15000
        for i,row in enumerate(extra):row['seq']=7+i;row['utc']=base+i
        rows+=extra;ch=dict(r['challenge'],observer_cursor=dict(r['challenge']['observer_cursor'],seq=8));r=make_observation(r['gate'],r['menu'],rows,ch,ch,r['captured_utc'])
        self.assertEqual(self.check(records=[self.old,r])['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_changed_original_path_blocks(self):
        r=copy.deepcopy(self.later);r['gate']['inventory'].pop(self.a)
        self.assertEqual(self.check(records=[self.old,r])['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_receipt_after_later_request_blocks(self):
        e=copy.deepcopy(self.early);t=self.later['events'][6]['utc']//1000+1;e['captured_utc']=t;e['challenge']['utc']=t
        self.assertEqual(self.check(early=[e])['status'],'EARLY_SAVE_LINK_NOT_CORROBORATED')
    def test_duplicate_receipts_conflict(self):self.assertEqual(self.check(early=[self.early,self.early])['status'],'EARLY_SAVE_EVIDENCE_CONFLICT')
    def test_reload_candidate_only(self):
        from test_auditar_continuidad_residente import entry
        g=copy.deepcopy(self.graph);g['components'].append(dict(files=[self.b],issues=[],career_candidate=None,parent_candidates={}))
        g['node_metadata'][self.b]=[self.later['gate']['candidates'][0]['disk_identity_candidate'],self.later['gate']['date']]
        load=entry(self.b,'LOAD',3,run='2'*32,pid=999,nonce='b'*32,time=self.later['captured_utc']+100)
        g['capture_receipts'].append(load);g['context_references'].append(dict(sha=self.b,digest=load['receipt']['profile_digest'],first_utc=1,last_utc=load['receipt']['captured_utc']))
        r=self.check(graph=g);self.assertEqual(r['status'],'EARLY_SAVE_AND_RELOAD_CANDIDATE_ONLY',r);self.assertIsNone(r['selected_parent']);self.assertTrue(r['unresolved_later_saves']);self.assertFalse(r['write_authorized'])

if __name__=='__main__':unittest.main()
