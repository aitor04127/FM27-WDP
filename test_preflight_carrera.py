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

# Integration tests for the real official sports engine, using reconstructed
# sessions and temporary stores only. No FM process, native writer or real save.
import copy
from contextlib import closing
from unittest.mock import patch
from beta_deportiva import SAMPLE,CALENDAR,load
from previsualizar_ciclo_deportivo import build_local_report
from transaccion_anual import population,apply_expected,ordered
from registro import snapshot_state,set_enabled


def sports_fixture(a,b):
    old,cur,before,after,selection=(load(SAMPLE/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats','selection'))
    calendar=load(CALENDAR)
    # Use the exact archived sports data; rebind SHA only for the test files.
    old['sha']=before['sha']=a;cur['sha']=after['sha']=calendar['sha']=b
    result=build_local_report(old,cur,before,after,calendar,selection)
    targets=result['pa_targets_candidate']['targets']
    players=[]
    for t in targets:
        d=t['birth'];players.append(dict(uid=t['uid'],name='Fixture '+str(t['uid']),fullName='Fixture '+str(t['uid']),dateOfBirth=dict(year=d//10000,month=d//100%100,day=d%100),age=22,clubUid=1,nationUid=1,positions=[],contractExpires=None,currentAbility=t['ca'],potentialAbility=t['pa']))
    snap=dict(schema=1,build=BUILD,game_date=20280621,saves_loaded=1,players=players)
    result['confirmed_profile_scope']=dict(references=sorted({r for _,r in selection}),clubs=len(selection),division_scope_verified=False,write_authorized=False)
    return result,snap


class OfficialIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sports,cls.snapshot=sports_fixture('a'*64,'b'*64)

    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
        self.first=self.p/'initial.fm';self.last=self.p/'current.fm';self.first.write_bytes(b'initial fixture');self.last.write_bytes(b'current fixture')
        self.a,self.b=[w.sha_file(p)[0] for p in (self.first,self.last)]
        self.report=copy.deepcopy(self.sports);self.report.update(origen=self.a,final=self.b)
        self.snap=copy.deepcopy(self.snapshot);self.settings=self.p/'fecha_anual.json'
        self.reg=create(self.p/'carreras.sqlite3');self.addCleanup(self.reg.close);self.cid=new_career(self.reg,'Fixture');set_enabled(self.reg,self.cid,True)
        d,b,p,n=snapshot_state(self.snap)
        register(self.reg,self.a,self.cid,None,20270621,b,'initial','explicit_new_root','c'*64,n)
        register(self.reg,self.b,self.cid,self.a,d,b,'current','explicit_descendant',p,n)
        self.state=dict(status='KNOWN_STATE_READ_ONLY',career=self.cid,checkpoint=self.b,date=d,count=n,loads=1,local_enabled=True,write_authorized=False)
        self.schedule=w.assess_date(self.reg,self.state,self.settings)
        self.cycle=dict(status='NO_COPY_CYCLE')

    def prepare(self):
        with patch('capturar_beta_deportiva.from_saves',return_value=self.report):
            return w.prepare_official_registered(self.reg,self.state,self.schedule,self.cycle,self.settings,self.first,self.last,{},lambda:copy.deepcopy(self.snap),lambda:None)

    def test_real_archived_proposals_to_native_contract_and_durable_copy(self):
        from registro_diario_nativo import checked_plan
        from registro_copia_anual import CopyCycleLedger
        prepared=self.prepare();plan=checked_plan(prepared['plan']);self.assertEqual(prepared['status'],'OFFICIAL_REGISTERED_PREFLIGHT_PLAN_ONLY')
        self.assertEqual(len(plan['changes']),13);self.assertEqual(sum(t['new_pa']-t['pa'] for t in plan['changes']),37)
        self.assertTrue(all(t['ca']==t['new_ca'] for t in plan['changes']))
        plan=__import__('beta_copia_girona').rebase_registered(plan,2)
        receipt=dict(status='ANNUAL_LIVE_PREFLIGHT_MATCH',plan_sha=plan['plan_sha'],players=len(plan['baseline']),targets=13,batches=1,writes=0,native_save_identity_verified=False,write_authorized=False,permanent_write_authorized=False)
        # Simulated native journal and disk readback. The real ledger methods
        # validate the exact contract; no native receipt is claimed as observed.
        rows=[dict(status='ANNUAL_INTENT_START',plan_sha=plan['plan_sha'],career=self.cid,cycle_year=2028,checkpoint=self.b,targets=13,expected_sha=plan['expected_sha'],applied=False),*[dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']) for t in plan['changes']],dict(status='ANNUAL_HELD_NOT_PERSISTED',plan_sha=plan['plan_sha'],targets=13,expected_sha=plan['expected_sha'],applied=False)]
        path=self.p/'registered_copy_cycles.sqlite3';dest=self.p/'result.fm';dest.write_bytes(b'fixture result');h=w.sha_file(dest)[0]
        post=dict(self.snap,saves_loaded=3,players=ordered(apply_expected(population(self.snap),plan['changes'])))
        def reader(p,full):
            native=self.snap if p==self.last else post
            return dict(sha=w.sha_file(p)[0],build='27.1.1+2511875',game_date='2028-06-21',warnings={},players=[dict(uid=x['uid'],birth='{year:04d}-{month:02d}-{day:02d}'.format(**x['dateOfBirth']),ca=x['currentAbility'],pa=x['potentialAbility'],reader=x['uid']) for x in native['players']])
        with closing(CopyCycleLedger(path)) as ledger:
            self.assertEqual(ledger.reserve(plan,receipt,self.reg)['status'],'RESERVED_STAGING_ONLY')
            self.assertEqual(ledger.record_journal(plan,rows)['status'],'HELD_PENDING_PERSISTENCE')
            self.assertEqual(ledger.reserve(plan,receipt,self.reg)['status'],'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION')
            verified=ledger.verify_copy(plan,rows,self.last,dest,post,readback_confirmed=True,reader=reader)
            self.assertEqual((verified['result_sha'],verified['disk']['changed'],verified['disk']['net_pa'],verified['disk']['ca_changes']),(h,13,37,0));self.assertFalse(verified['applied'])
        with closing(CopyCycleLedger(path)) as ledger:
            self.assertEqual(ledger.reserve(plan,receipt,self.reg)['status'],'BLOCKED_CYCLE_ALREADY_VERIFIED')
        self.assertEqual(w.sha_file(self.first)[0],self.a);self.assertEqual(w.sha_file(self.last)[0],self.b)

    def test_cycle_pending_blocks_before_motor(self):
        self.cycle['status']='BLOCKED_EXISTING_UNRESOLVED_TRANSACTION'
        with patch('capturar_beta_deportiva.from_saves') as engine:
            with self.assertRaises(ValueError):w.prepare_official_registered(self.reg,self.state,self.schedule,self.cycle,self.settings,self.first,self.last,{},lambda:self.snap,lambda:None)
            engine.assert_not_called()

    def test_bad_checkpoint_and_target_fail(self):
        self.report['final']=self.a
        with self.assertRaises(ValueError):self.prepare()
        self.report['final']=self.b;self.report['pa_targets_candidate']['targets'][0]['new_ca']+=1
        with self.assertRaises(ValueError):self.prepare()

    def test_changed_live_blocks(self):
        altered=copy.deepcopy(self.snap);altered['players'][0]['potentialAbility']+=1
        with patch('capturar_beta_deportiva.from_saves',return_value=self.report):
            with self.assertRaises(ValueError):w.prepare_official_registered(self.reg,self.state,self.schedule,self.cycle,self.settings,self.first,self.last,{},iter([self.snap,altered]).__next__,lambda:None)

    def test_profile_requires_unique_exact_divisions(self):
        from capturar_beta_deportiva import confirmed_profile_refs
        cal=copy.deepcopy(load(CALENDAR));g=next(x for x in cal['groups'] if x['competition']==51 and x['season']==2027)
        cal['groups']=[g];cal['selected_male_settings']=[dict(nation_code=g['nation_code'],division_label='Fixture',raw_values=[0,0])]
        profile=dict(schema=1,policy='CONFIRMED_SELECTED_MALE_DIVISIONS',career=self.cid,settings=cal['selected_male_settings'],divisions=[dict(database_id=g['database_id_candidate'],nation_code=g['nation_code'],expected_teams=g['teams'],label='Fixture')],write_authorized=False)
        self.assertEqual(confirmed_profile_refs(cal,profile,self.cid),{51:g['teams']})
        cal['groups'].append(dict(g,competition=999))
        with self.assertRaises(ValueError):confirmed_profile_refs(cal,profile,self.cid)
        cal['groups'].pop();profile['divisions'][0]['expected_teams']-=1
        with self.assertRaises(ValueError):confirmed_profile_refs(cal,profile,self.cid)

    def test_local_path_to_native_plan_no_registration(self):
        from auditar_identidad_local import NAME,open_store,reconcile
        from test_auditar_continuidad_residente import entry,P
        from previsualizar_ciclo_deportivo import assess_local_pair
        from registro_diario_nativo import checked_plan
        g=dict(components=[dict(files=[self.a,self.b],issues=[],career_candidate=None,parent_candidates={self.b:[self.a]})],context_references=[dict(sha=s,digest=P,first_utc=1,last_utc=1000) for s in (self.a,self.b)],capture_receipts=[entry(self.a,'LOAD',3),entry(self.b,'SAVE',5,time=200),entry(self.b,'LOAD',3,run='2'*32,pid=20,nonce='b'*32,time=300)],edge_evidence=[dict(source=self.a,destination=self.b,run='1'*32,seq=5)],node_metadata={self.a:[1,20270621],self.b:[1,20280621]})
        ch=dict(pid=20,nonce='b'*32,loads=1,observer_cursor=dict(run='2'*32,seq=3))
        with closing(open_store(self.p/NAME)) as db:
            for h in (self.a,self.b):reconcile(db,g,h,self.settings)
            ctx=w.observed_context(db,g,ch,self.settings);self.assertEqual(ctx['status'],'LOCAL_OBSERVED_DUE')
            start=w.observed_context(db,g,dict(pid=10,nonce='a'*32,loads=1,observer_cursor=dict(run='1'*32,seq=3)),self.settings)
            self.assertEqual(start['status'],'LOCAL_ANNUAL_NOT_DUE')
            self.assertEqual(w.observed_context(db,g,dict(ch,loads=2),self.settings)['status'],'WAITING_CURRENT_OBSERVED_LOAD')
            preview=assess_local_pair(db,g,self.settings,self.a,self.b);preview.update(status='LOCAL_ANNUAL_OFFICIAL_PREVIEW_ONLY',sports_preview=self.report)
            decoded=dict(sha=self.b,date=20280621,build='27.1.1+2511875',rows=[dict(index=i+1,uid=x['uid'],birth=x['dateOfBirth']['year']*10000+x['dateOfBirth']['month']*100+x['dateOfBirth']['day'],ca=x['currentAbility'],pa=x['potentialAbility'],name=x['name']) for i,x in enumerate(self.snap['players'])])
            state,plan=w.prepare_observed_plan(ctx,preview,self.snap,self.snap,decoded)
            checked_plan(plan);self.assertEqual(len(plan['changes']),13);self.assertNotEqual(plan['career'],self.cid);self.assertFalse(state['registration_authorized'])
            from registro_copia_anual import lineage
            with self.assertRaises(ValueError):lineage(self.reg,plan)
            decoded['rows'][0]['uid']=None
            with self.assertRaises(ValueError):w.prepare_observed_plan(ctx,preview,self.snap,self.snap,decoded)




class CopyInventory(unittest.TestCase):
    def test_only_exact_new_paths_allowed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();original=root/'original.fm';original.write_bytes(b'original')
            initial=w.inventory(root);copy_path=root/'copy.fm';result=root/'result.fm'
            copy_path.write_bytes(b'original');w.check_copy_inventory(root,initial,(copy_path,))
            result.write_bytes(b'result')
            with self.assertRaises(ValueError):w.check_copy_inventory(root,initial,(copy_path,))
            w.check_copy_inventory(root,initial,(copy_path,result))
            original.write_bytes(b'modified')
            with self.assertRaises(ValueError):w.check_copy_inventory(root,initial,(copy_path,result))
    def test_existing_path_cannot_be_excluded(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();p=root/'source.fm';p.write_bytes(b'original');initial=w.inventory(root)
            with self.assertRaises(ValueError):w.check_copy_inventory(root,initial,(p,))


class PersonalControl(unittest.TestCase):
    def run_choice(self,choice,confirmation=None):
        import control_beta as c
        import sys
        from unittest.mock import patch
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'menu_config.json').touch();(root/'carreras.sqlite3').touch()
            answers=[choice] if confirmation is None else [choice,confirmation]
            with patch.object(c,'os',SimpleNamespace(name='nt')),patch.object(sys,'argv',['control_beta.py','--personal','--folder',str(root)]),patch('builtins.input',side_effect=answers),patch.object(c.subprocess,'call',return_value=0) as call:
                rc=c.main();return rc,call.call_args
    def test_preview_uses_official_read_only(self):
        rc,call=self.run_choice('3');self.assertEqual(rc,0);self.assertIn('--official',call.args[0]);self.assertNotIn('--copy-trial',call.args[0])
    def test_copy_requires_explicit_confirmation(self):
        rc,call=self.run_choice('5','NO');self.assertEqual(rc,1);self.assertIsNone(call)
        rc,call=self.run_choice('5','PROBAR COPIA');self.assertEqual(rc,0);self.assertIn('--official',call.args[0]);self.assertIn('--copy-trial',call.args[0])
    def test_scope_confirmation_can_cancel(self):
        rc,call=self.run_choice('4','NO');self.assertEqual(rc,1);self.assertIsNone(call)

if __name__=='__main__':unittest.main()
