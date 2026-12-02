import copy, json, tempfile, unittest
from pathlib import Path
from registro import create, snapshot_state, register
from alta_carrera import enroll
from test_alta_carrera import example
from continuidad_observada import ContinuityObserver, parent_hint
from menu_bridge import StatePublisher,integrated_tick

class Observer(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.reg=create(Path(self.tmp.name)/'db');self.addCleanup(self.reg.close)
        self.d,self.s=example();self.root=enroll(self.reg,self.d,self.s,self.s,label='Root',confirmed=True)
        self.t=100;self.ch=dict(schema=1,pid=123,nonce='a'*32,loads=1,utc=self.t)
        self.o=ContinuityObserver();self.next=copy.deepcopy(self.s);self.next['game_date']+=1
        self.next['players'][0]['currentAbility']+=1
        self.o.observe(self.reg,self.gate(self.s,True),self.s,self.ch,self.t)
    def gate(self,s,known=False):
        d,b,p,n=snapshot_state(s)
        return dict(status='REGISTERED_POPULATION_CANDIDATE' if known else 'UNREGISTERED_POPULATION_CANDIDATE',date=d,population=p,players=n,loads=s['saves_loaded'],checkpoint=self.root['checkpoint'] if known else None,career=self.root['career'] if known else None,candidates=[dict(sha='b'*64,registered=False)] if not known else [],uncertain=[])
    def propose(self,**changes):
        return self.o.propose(self.reg,dict(self.gate(self.next),**changes),self.next,self.ch,self.t)
    def test_suggest_no_registration(self):
        r=self.propose();self.assertEqual(r['parent'],self.root['checkpoint']);self.assertEqual(r['checkpoint'],'b'*64)
        self.assertFalse(r['registration_authorized']);self.assertFalse(r['write_authorized']);self.assertFalse(r['native_lineage_verified'])
        self.assertEqual(self.reg.execute('select count(*) from checkpoint').fetchone()[0],1)
    def disk_anchor(self):
        g=self.gate(self.s,True);g['candidates']=[dict(sha=self.root['checkpoint'],registered=True,disk_identity_candidate=9694864)]
        self.o.observe(self.reg,g,self.s,self.ch,self.t)
    def test_disk_word_matches_only_advisory(self):
        self.disk_anchor();r=self.propose(candidates=[dict(sha='b'*64,registered=False,disk_identity_candidate=9694864)])
        self.assertTrue(r['disk_identity_candidate_correlated']);self.assertFalse(r['native_lineage_verified']);self.assertFalse(r['registration_authorized'])
    def test_disk_word_conflicts(self):
        self.disk_anchor();r=self.propose(candidates=[dict(sha='b'*64,registered=False,disk_identity_candidate=8212930)])
        self.assertEqual(r['status'],'DISK_IDENTITY_CANDIDATE_CONFLICT_OR_MISSING');self.assertIsNone(self.o.anchor)
    def test_disk_word_missing(self):
        self.disk_anchor();self.assertEqual(self.propose()['status'],'DISK_IDENTITY_CANDIDATE_CONFLICT_OR_MISSING')
    def test_stale(self):
        self.t+=181;self.ch['utc']=self.t;self.assertEqual(self.propose()['status'],'SESSION_CONTINUITY_UNPROVEN');self.assertIsNone(self.o.anchor)
    def test_reload(self):
        self.ch['loads']=2;self.next['saves_loaded']=2;self.assertEqual(self.propose()['status'],'SESSION_CONTINUITY_UNPROVEN')
    def test_uncertain(self):self.assertEqual(self.propose(uncertain=[{}])['status'],'CANDIDATE_NOT_UNIQUE')
    def test_multiple_candidates(self):self.assertEqual(self.propose(candidates=[{},{}])['status'],'CANDIDATE_NOT_UNIQUE')
    def test_population_changed(self):self.assertEqual(self.propose(players=99)['status'],'CANDIDATE_CHANGED')
    def test_pa_changed(self):
        self.next['players'][0]['potentialAbility']+=1;self.assertEqual(self.propose()['status'],'POTENTIAL_CHANGED_REVIEW')
    def test_descendant_exists(self):
        register(self.reg,'c'*64,self.root['career'],self.root['checkpoint'],self.next['game_date'],self.next['build'],'another','explicit_descendant','d'*64,100)
        self.assertEqual(self.propose()['status'],'PARENT_HAS_REGISTERED_DESCENDANT')
    def test_hint_session_file_expiry(self):
        h=dict(status='UNREGISTERED_POPULATION_CANDIDATE',continuity=self.propose())
        self.assertEqual(parent_hint(h,self.ch,self.t,'b'*64),self.root['checkpoint'])
        self.assertIsNone(parent_hint(h,self.ch,self.t,'c'*64));self.assertIsNone(parent_hint(h,dict(self.ch,nonce='b'*32),self.t,'b'*64))
        self.assertIsNone(parent_hint(h,dict(self.ch,utc=281),281,'b'*64))
        h['continuity']['registration_authorized']=True;self.assertIsNone(parent_hint(h,self.ch,self.t,'b'*64))
    def test_publish_invalid_session(self):
        p=StatePublisher(lambda _:None,lambda:self.t);h=dict(status='UNREGISTERED_POPULATION_CANDIDATE',continuity=self.propose())
        p.bind(self.ch);self.assertIn('continuity',p.publish(h));p.bind(dict(self.ch,loads=2));self.assertNotIn('continuity',p.publish(h))
    def test_integrated_unknown_never_runs_engine(self):
        g=self.gate(self.next)
        r=integrated_tick(self.reg,None,None,Path(self.tmp.name),None,lambda:self.next,lambda:self.ch,lambda p:True,{},lambda r:self.fail('Unexpected publish'),Path(self.tmp.name)/'history',clock=lambda:self.t,gate_factory=lambda reg,folder:lambda read,state:g,advanced_worker=lambda *args:self.fail('Unexpected engine'),continuity=self.o)
        self.assertEqual(r['status'],'UNREGISTERED_POPULATION_CANDIDATE');self.assertEqual(r['continuity']['parent'],self.root['checkpoint']);self.assertFalse(r['write_authorized'])

    # Use real A -> A2 event prefix with reconstructed challenge and synthetic
    # registry/population. The A2 file itself has not been decoded.
    def correlated(self):
        from eventos_guardado import FLAGS
        fixture=Path(__file__).resolve().parents[2]/'evidencia/eventos_nombres_20261202/wdp_eventos_guardado.jsonl'
        from eventos_guardado import latest_run
        self.rows=latest_run([json.loads(line) for line in fixture.read_text().splitlines()])[:6]
        old_time=self.rows[2]['utc']//1000;self.t=self.rows[-1]['utc']//1000
        self.ch.update(pid=self.rows[0]['pid'],utc=self.t,observer_cursor=dict(run=self.rows[0]['run'],seq=6))
        self.old=dict(self.ch,utc=old_time,observer_cursor=dict(run=self.rows[0]['run'],seq=3))
        self.o.observe(self.reg,self.gate(self.s,True),self.s,self.old,old_time)
        self.path=Path(self.tmp.name)/'events.jsonl';self.write_rows()
        path='WDP_DIAG_EVENTOS_A2.fm';sha='b'*64
        self.g=dict(self.gate(self.next),inventory={sha:[path]},candidates=[dict(sha=sha,registered=False,aliases=[path],matched=len(self.next['players']),undecoded=0)],registration_authorized=False,**FLAGS)
    def write_rows(self):self.path.write_text(''.join(json.dumps(r)+'\n' for r in self.rows))
    def check(self):return self.o.propose(self.reg,self.g,self.next,self.ch,self.t,event_trace=self.path)
    def test_real_save_prefix(self):
        self.correlated();r=self.check();self.assertEqual(r['status'],'PARENT_CANDIDATE_USER_CONFIRMATION_REQUIRED');self.assertTrue(r['event_cursor_correlated']);self.assertFalse(r['event_session_verified']);self.assertFalse(r['write_authorized']);self.assertEqual(self.reg.execute('select count(*) from checkpoint').fetchone()[0],1)
    def test_missing_trace(self):
        self.correlated();self.path.unlink();self.assertEqual(self.check()['status'],'SAVE_TRANSITION_UNPROVEN');self.assertIsNone(self.o.anchor)
    def test_wrong_name(self):
        self.correlated();self.g['inventory']['b'*64]=['different.fm'];self.assertEqual(self.check()['status'],'SAVE_TRANSITION_UNPROVEN')
    def test_incomplete_anchor(self):
        self.correlated();self.old['observer_cursor']['seq']=2;self.o.observe(self.reg,self.gate(self.s,True),self.s,self.old,self.old['utc']);self.assertEqual(self.check()['status'],'SAVE_TRANSITION_UNPROVEN')
    def test_cursor_unchanged(self):
        self.correlated();self.ch['observer_cursor']['seq']=3;self.assertEqual(self.check()['status'],'SAVE_TRANSITION_UNPROVEN')
    def test_new_protocol_null_cursor(self):
        self.correlated();self.ch['observer_cursor']=None;self.assertEqual(self.check()['status'],'SAVE_TRANSITION_UNPROVEN')
    def test_observer_run_changed(self):
        self.correlated();self.ch['observer_cursor']['run']='f'*32;self.assertEqual(self.check()['status'],'SAVE_TRANSITION_UNPROVEN')
    def test_multiple_operations(self):
        self.correlated();self.old['observer_cursor']['seq']=1;self.o.observe(self.reg,self.gate(self.s,True),self.s,self.old,self.old['utc']);self.assertEqual(self.check()['status'],'SAVE_TRANSITION_UNPROVEN')
    def test_deepcopy_anchor(self):
        self.correlated();self.old['observer_cursor']['seq']=1;self.assertTrue(self.check()['event_cursor_correlated'])
    def test_correlated_hint_revoked(self):
        self.correlated();r=self.check();state=dict(status='UNREGISTERED_POPULATION_CANDIDATE',continuity=r);p=StatePublisher(lambda _:None,lambda:self.t);p.bind(self.ch)
        self.assertIn('continuity',p.publish(state));self.assertEqual(parent_hint(state,self.ch,self.t,'b'*64),self.root['checkpoint'])
        later=dict(self.ch,observer_cursor=dict(self.ch['observer_cursor'],seq=7));p.bind(later)
        self.assertNotIn('continuity',p.publish(state));self.assertIsNone(parent_hint(state,later,self.t,'b'*64))
    def test_legacy_cannot_promote(self):
        r=self.propose();self.correlated();p=StatePublisher(lambda _:None,lambda:self.t);p.bind(self.ch)
        r.update(pid=self.ch['pid'],observed_utc=self.t);self.assertNotIn('continuity',p.publish(dict(status='UNREGISTERED_POPULATION_CANDIDATE',continuity=r)))

if __name__=='__main__':unittest.main()
