import copy
import json
import tempfile
import hashlib
import sqlite3
import types
import sys
from contextlib import ExitStack
import unittest
from pathlib import Path
from unittest.mock import patch
import beta_copia_girona as beta
from test_registro_diario_nativo import data
from transaccion_anual import native_digest
from registro_copia_anual import CopyCycleLedger
from persistencia_anual import SAVE_BUILD

class BetaCopy(unittest.TestCase):
    def test_native_write_entry_is_feature_gated(self):
        root=beta.pf.MOTOR/'native_source/crates/wdp-annual-preflight'
        main=(root/'src/main.rs').read_text();trial=(root/'src/disposable_trial.rs').read_text()
        self.assertIn('#[cfg(feature="disposable-trial")]\nmod disposable_trial;',main)
        self.assertIn('#[cfg(not(feature="disposable-trial"))]',main)
        self.assertNotIn('open_read_write',main)
        self.assertEqual(trial.count('Process::open_read_write('),1)
        self.assertLess(trial.index('staging receipt mismatch'),trial.index('Process::open_read_write('))
        self.assertIn('disposable-trial = []',(root/'Cargo.toml').read_text())
    def test_reference_from_real_receipt(self):
        p=beta.pf.ROOT/'evidencia'/'validacion_490ecea'/'preflight_anual_vivo_20261201_192542_418946.json'
        self.assertEqual(json.loads(p.read_text(encoding='utf-8-sig'))['plan_sha'],beta.REFERENCE)
    def test_arbitrary_valid_plan_blocked(self):
        p,_,_=data()
        with self.assertRaises(ValueError):beta.rebase(p,2)
    def test_rebase_preserves_exact_payload_except_loads(self):
        p,_,_=data();old=copy.deepcopy(p)
        with patch.object(beta,'REFERENCE',p['plan_sha']):q=beta.rebase(p,2)
        self.assertEqual(p,old)
        self.assertEqual({k:v for k,v in p.items() if k not in ('loads','plan_sha')},{k:v for k,v in q.items() if k not in ('loads','plan_sha')})
        self.assertEqual(q['loads'],2)
        self.assertEqual(q['plan_sha'],native_digest({k:v for k,v in q.items() if k!='plan_sha'}))
    def test_rebase_rejects_same_load(self):
        p,_,_=data()
        with patch.object(beta,'REFERENCE',p['plan_sha']):
            with self.assertRaises(ValueError):beta.rebase(p,1)
    def test_rebase_rejects_tampered_plan(self):
        p,_,_=data();h=p['plan_sha'];p['changes'][0]['new_pa']=152
        with patch.object(beta,'REFERENCE',h):
            with self.assertRaises(ValueError):beta.rebase(p,2)
    def test_result_can_have_different_name_but_must_be_new_in_trial_folder(self):
        with tempfile.TemporaryDirectory() as td:
            work=Path(td)/'trial';work.mkdir();original=Path(td)/'original.fm';original.write_bytes(b'a');backup=work/'WDP_BETA_COPY.fm';backup.write_bytes(b'a');result=work/'different_name.fm';result.write_bytes(b'b')
            self.assertEqual(beta.fresh_result(result,work,(original,backup)),result.resolve())
            for path in (original,backup):
                with self.assertRaises(ValueError):beta.fresh_result(path,work,(original,backup))
    def test_result_hardlink_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);a=p/'original.fm';a.write_bytes(b'a');b=p/'alias.fm';b.hardlink_to(a)
            with self.assertRaises(ValueError):beta.fresh_result(b,p,(a,))
    def test_sports_paths_preserve_existing_files(self):
        with tempfile.TemporaryDirectory() as td:
            games=Path(td);cur=games/'original.fm';cur.write_bytes(b'a')
            old=games/'WDP_BETA_COPY.fm';old.write_bytes(b'b')
            dest,result=beta.sports_paths(cur)
            self.assertEqual(dest,games/beta.SPORTS_COPY_NAME)
            self.assertEqual(result,games/beta.SPORTS_RESULT_NAME)
            for path in (dest,result):
                path.write_bytes(b'c')
                with self.assertRaises(ValueError):beta.sports_paths(cur)
                path.unlink()
            self.assertEqual(old.read_bytes(),b'b')
    def test_exclusive_json_does_not_replace(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'report.json';beta.save_json(p,{'x':1})
            with self.assertRaises(FileExistsError):beta.save_json(p,{'x':2})
            self.assertEqual(json.loads(p.read_text()),{'x':1})

    def exercise(self, cancel=False, fail_writer=False, registered=False, sports=False, alias=False, games=False):
        from test_transaccion_anual import fixture
        from contrato_nativo_anual import compact_plan
        from transaccion_anual import apply_expected, population, ordered
        _,_,snap,_=fixture(n=3)
        plan=compact_plan(*fixture(n=3))
        with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
            root=Path(td);work=root/'trial';work.mkdir();base=root/'base.fm';cur=root/'cur.fm';exe=root/'reader.exe';native=root/'native.exe'
            for i,f in enumerate((base,cur,exe,native)):f.write_bytes(bytes([i]))
            def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
            policy=None
            if registered:
                plan['career']='11111111-2222-4333-8444-555555555555';plan['checkpoint']=sha(cur)
                plan.pop('plan_sha');plan['plan_sha']=native_digest(plan)
                reg=stack.enter_context(beta.closing(sqlite3.connect(':memory:')))
                reg.executescript('CREATE TABLE career(id,enabled); CREATE TABLE checkpoint(sha,career,parent,date,build,count);')
                reg.execute('INSERT INTO career VALUES(?,1)',(plan['career'],));reg.execute('INSERT INTO checkpoint VALUES(?,?,?,?,?,?)',(plan['checkpoint'],plan['career'],None,plan['date'],plan['build'],3))
                policy=dict(plan_sha=plan['plan_sha'],checkpoint=plan['checkpoint'],career=plan['career'],baseline=sha(base),plugin=root,ledger_path=root/'registered_copy_cycles.sqlite3',registry=reg,files_guard=lambda:None)
            if games:
                policy.update(games_copy=True,games_paths=beta.registered_games_paths(cur,plan))
            if sports:
                import beta_anual_nativa
                policy['sports_trial']=True
                stack.enter_context(patch.object(beta_anual_nativa,'check_sports_plan',lambda p:p))
                if alias:
                    stack.enter_context(patch.object(beta_anual_nativa,'HISTORICAL_NAME_UIDS',(1,2)))
                    names=beta_anual_nativa.historical_names(plan)
                    policy['sports_rebase']=lambda p,s:beta_anual_nativa.rebase_sports_copy(p,s,names)
            ch={'pid':7,'nonce':'a','loads':1};current=copy.deepcopy(snap);calls=[]
            def session(c):return c['pid'],c['nonce'],c['loads']
            def new_load(a,b):return a[0]==b[0] and a[1]!=b[1] and a[2]+1==b[2]
            def confirm(text,token):
                if token in ('SOLO COPIA GIRONA 2028','SOLO COPIA REGISTRADA','SOLO COPIA DEPORTIVA GIRONA'):
                    if cancel:raise ValueError('cancelled')
                    return
                ch['loads']+=1;ch['nonce']+= 'a';current['saves_loaded']=ch['loads']
                if alias and token=='COPIA CARGADA':
                    for p in current['players']:
                        if p['uid'] in (1,2):p['name']='Copy display '+str(p['uid'])
            def fake_input(text):
                r=(cur.parent/beta.SPORTS_RESULT_NAME) if sports else policy['games_paths'][1] if games else work/'result.fm';r.write_bytes(b'changed');return str(r)
            def read(f):
                if f.name=='menu_sesion.json':return dict(ch)
                return json.loads(f.read_text())
            def runner(args,**kw):
                payload=json.loads(Path(args[args.index('--input')+1]).read_text());journal=Path(args[args.index('--journal')+1]);calls.append(args)
                if alias:self.assertEqual(payload['baseline'][0]['name'],'Copy display 1')
                if '--trial-confirm' not in args:
                    journal.write_text(json.dumps(dict(status='ANNUAL_LIVE_PREFLIGHT_MATCH',plan_sha=payload['plan_sha'],players=3,targets=3,batches=1,writes=0,native_save_identity_verified=False,permanent_write_authorized=False,write_authorized=False)))
                elif fail_writer:return types.SimpleNamespace(returncode=1)
                else:
                    self.assertTrue((work/'reservation.json').exists())
                    start=dict(status='ANNUAL_INTENT_START',plan_sha=payload['plan_sha'],career=payload['career'],cycle_year=payload['cycle_year'],checkpoint=payload['checkpoint'],targets=3,expected_sha=payload['expected_sha'],applied=False)
                    intents=[dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']) for t in payload['changes']]
                    end=dict(status='ANNUAL_HELD_NOT_PERSISTED',plan_sha=payload['plan_sha'],targets=3,expected_sha=payload['expected_sha'],applied=False)
                    journal.write_text('\n'.join(json.dumps(x) for x in [start,*intents,end]))
                    current['players']=ordered(apply_expected(population(current),payload['changes']))
                return types.SimpleNamespace(returncode=0)
            def decoded(path,full):
                return dict(sha=sha(path),build=SAVE_BUILD,game_date='2028-06-25',warnings={},players=[dict(uid=i,birth='2000-01-01',ca=100,pa=150 if path==cur else 151,reader=i) for i in range(1,4)])
            fake_modules={
                'menu_core':types.SimpleNamespace(challenge_valid=lambda c,t:True,session=session,single_game=lambda p:True,now=lambda:0),
                'automatizacion':types.SimpleNamespace(probe=lambda e,p:copy.deepcopy(current)),
                'registro':types.SimpleNamespace(sha_file=lambda f:(sha(f),None)),
                'ensayo_pa_0973':types.SimpleNamespace(new_load=new_load,copy_exclusive=lambda a,b,h:b.write_bytes(a.read_bytes())),
                'lote_pa_0976':types.SimpleNamespace(check_disk=lambda a,b,c:{'changed':len(c)}),
                'extraer_temporada':types.SimpleNamespace(read_save=decoded if registered else lambda p,f:{}),
            }
            stack.enter_context(patch.dict(sys.modules,fake_modules))
            stack.enter_context(patch.object(beta,'REFERENCE',plan['plan_sha']))
            stack.enter_context(patch.object(beta,'TRIAL_POPULATION',3));stack.enter_context(patch.object(beta,'TRIAL_TARGETS',3))
            for k,v in [('BASE',sha(base)),('CURRENT',sha(cur)),('READER_SHA',sha(exe)),('read',read),('PLUGIN',root)]:stack.enter_context(patch.object(beta.pf,k,v))
            stack.enter_context(patch.object(beta,'confirm',confirm));stack.enter_context(patch('builtins.input',fake_input));stack.enter_context(patch.object(beta.subprocess,'run',runner))
            report={}
            if cancel or fail_writer:
                with self.assertRaises(ValueError):beta.trial(report,plan,snap,dict(ch),exe,native,base,cur,lambda:None,work,registered=policy)
                self.assertEqual(len(calls),1 if cancel else 2)
                if fail_writer:
                    self.assertEqual(report['status'],'DO_NOT_SAVE_UNVERIFIED')
                    with beta.closing(CopyCycleLedger(policy['ledger_path']) if registered else beta.NativeStagingLedger(work/'native_annual_staging.sqlite3')) as ledger:
                        self.assertEqual(ledger.db.execute('select state from '+('registered_copy_cycles' if registered else 'native_annual_staging')).fetchone()[0],'RESERVED')
                else:self.assertFalse((policy['ledger_path'] if registered else work/'native_annual_staging.sqlite3').exists())
            else:
                self.assertEqual(beta.trial(report,plan,snap,dict(ch),exe,native,base,cur,lambda:None,work,registered=policy),0)
                self.assertTrue(report['duplicate_blocked']);self.assertEqual(report['status'],'SPORTS_COPY_PERSISTENCE_VERIFIED' if sports else 'REGISTERED_COPY_PERSISTENCE_VERIFIED' if registered else beta.SUCCESS)
                if registered:
                    self.assertEqual(report['verified_copy']['status'],'COPY_VERIFIED')
                    self.assertEqual('--registered-copy' in calls[1],not sports)
                    if sports:
                        self.assertIn('SOLO_COPIA_DEPORTIVA_GIRONA',calls[1])
                        with beta.closing(CopyCycleLedger(policy['ledger_path'])) as reopened:
                            self.assertEqual(reopened.status(plan,policy['registry']),'BLOCKED_CYCLE_ALREADY_VERIFIED')
                self.assertFalse(report['production_eligible']);self.assertEqual(len(calls),2)
            self.assertEqual(cur.read_bytes(),b'\x01');self.assertEqual(((cur.parent/beta.SPORTS_COPY_NAME) if sports else policy['games_paths'][0] if games else work/'WDP_BETA_COPY.fm').read_bytes(),cur.read_bytes())
    def test_simulated_full_flow(self):self.exercise()
    def test_cancel_before_reserving_or_writing(self):self.exercise(cancel=True)
    def test_failed_native_run_keeps_pending(self):self.exercise(fail_writer=True)
    def test_registered_games_flow(self):self.exercise(registered=True,games=True)
    def test_registered_games_cancel(self):self.exercise(registered=True,games=True,cancel=True)
    def test_registered_games_failed_write(self):self.exercise(registered=True,games=True,fail_writer=True)
    def test_registered_games_paths_refuse_existing(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'source.fm';p.write_bytes(b'original');plan=dict(career='11111111-2222-4333-8444-555555555555',cycle_year=2027)
            copy_path,result=beta.registered_games_paths(p,plan)
            self.assertEqual(copy_path.parent,p.parent);result.write_bytes(b'existing')
            with self.assertRaises(ValueError):beta.registered_games_paths(p,plan)
            self.assertEqual(result.read_bytes(),b'existing')
    def test_registered_full_flow(self):self.exercise(registered=True)
    def test_registered_cancel(self):self.exercise(registered=True,cancel=True)
    def test_registered_failed_write(self):self.exercise(registered=True,fail_writer=True)
    def test_sports_full_flow(self):self.exercise(registered=True,sports=True)
    def test_sports_copy_with_observed_name_aliases(self):self.exercise(registered=True,sports=True,alias=True)
    def test_sports_cancel(self):self.exercise(registered=True,sports=True,cancel=True)
    def test_sports_failed_write(self):self.exercise(registered=True,sports=True,fail_writer=True)

if __name__=='__main__':unittest.main()
