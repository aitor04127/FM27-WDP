import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import beta_anual_nativa as native
from transaccion_anual import BUILD, native_digest


class SportsNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cur=native.load(native.SAMPLE/'current_players.json')
        rows={p['uid']:dict(uid=p['uid'],dateOfBirth=dict(zip(('year','month','day'),
                     map(int,p['birth'].split('-')))),currentAbility=p['ca'],potentialAbility=p['pa'],name=p['name'],fullName=p['name'],age=25,clubUid=1,nationUid=1,positions=[],contractExpires=None)
              for p in cur['players'] if p['uid'] and p['birth'] and 1<=p['ca']<=p['pa']<=200}
        cls.snapshot=dict(schema=1,build=BUILD,game_date=20280621,saves_loaded=1,players=list(rows.values()))
        cls.state=dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,write_authorized=False,
                       career=native.w.pf.CAREER,checkpoint=native.w.pf.CURRENT,date=20280621,loads=1,count=len(rows))
        cls.schedule=dict(policy='ANNUAL_GAME_DATE',status='DATE_REACHED_READ_ONLY',write_authorized=False,
                          closure_required=False,career=cls.state['career'],checkpoint=cls.state['checkpoint'],
                          month=6,day=20,cycle_year=2028,game_date='2028-06-21',
                          first_registered_date='2027-06-21',due_date='2028-06-20')

    def prepare(self):
        # Archived sports population is a subset, not the native 64,327 players.
        with patch.object(native,'NATIVE_COUNT',self.state['count']):
            return native.prepare_sports(self.schedule,self.state,self.snapshot,copy.deepcopy(self.snapshot))

    def test_exact_native_contract_and_rust_fixture(self):
        plan,report=self.prepare()
        self.assertEqual(len(plan['changes']),13)
        self.assertEqual(native_digest(plan['changes']),native.TARGET_SHA)
        self.assertEqual(sum(r['new_pa']-r['pa'] for r in plan['changes']),37)
        self.assertTrue(all(r['ca']==r['new_ca'] for r in plan['changes']))
        self.assertFalse(plan['write_authorized'])
        self.assertEqual(report['game_writes'],0)
        path=native.w.pf.MOTOR/'native_source/crates/wdp-annual-preflight/fixtures/sports_targets.json'
        self.assertEqual(json.loads(path.read_text()),plan['changes'])

    def test_population_count_gate(self):
        with self.assertRaisesRegex(ValueError,'Plan deportivo distinto'):
            native.prepare_sports(self.schedule,self.state,self.snapshot,self.snapshot)

    def test_two_snapshots_must_match(self):
        second=copy.deepcopy(self.snapshot);second['players'][0]['potentialAbility']+=1
        with self.assertRaisesRegex(ValueError,'Lecturas nativas distintas'):
            native.prepare_sports(self.schedule,self.state,self.snapshot,second)

    def test_wrong_checkpoint(self):
        state=dict(self.state,checkpoint='a'*64)
        with patch('ensayar_beta_anual.build_report', side_effect=AssertionError('No calcular estadísticas')) as compute:
            with self.assertRaisesRegex(ValueError,'otro guardado'):
                native.prepare_sports(self.schedule,state,self.snapshot,self.snapshot)
            compute.assert_not_called()

    def test_wrong_date_and_cycle_rejected_before_statistics(self):
        cases = ((self.schedule,dict(self.state,date=20280622),'otra fecha'),
                 (dict(self.schedule,cycle_year=2029),self.state,'otro ciclo anual'))
        for schedule,state,error in cases:
            with self.subTest(error=error):
                with patch('ensayar_beta_anual.build_report', side_effect=AssertionError('No calcular estadísticas')) as compute:
                    with self.assertRaisesRegex(ValueError,error):
                        native.prepare_sports(schedule,state,self.snapshot,self.snapshot)
                    compute.assert_not_called()

    def test_calculated_report_still_checked(self):
        for result,error in ((dict(final='a'*64,ventana=['2027-06-21','2028-06-21']),'otro guardado'),
                             (dict(final=self.state['checkpoint'],ventana=['2027-06-21','2028-06-22']),'otra fecha')):
            with self.subTest(error=error):
                with patch('ensayar_beta_anual.build_report', return_value=result) as compute:
                    with self.assertRaisesRegex(ValueError,error):
                        native.prepare_sports(self.schedule,self.state,self.snapshot,self.snapshot)
                    compute.assert_called_once()

    def test_rejects_recomputed_but_different_valid_targets(self):
        plan,_=self.prepare()
        from contrato_nativo_anual import compact_plan
        changes=copy.deepcopy(plan['changes']);changes[0]['new_pa']-=1
        bad=compact_plan(self.schedule,self.state,self.snapshot,changes)
        with patch.object(native,'NATIVE_COUNT',self.state['count']):
            with self.assertRaisesRegex(ValueError,'Plan deportivo distinto'):
                native.check_sports_plan(bad)

    def test_historical_anchor_uses_actual_previous_journal(self):
        journal=native.w.pf.ROOT/'evidencia/beta_5f64d6f/native.jsonl'
        rows=[json.loads(line) for line in journal.read_text(encoding='utf-8-sig').splitlines()]
        self.assertEqual(native.load(native.HISTORICAL_INTENTS),rows[1:-1])
        self.assertEqual(rows[0]['expected_sha'],rows[-1]['expected_sha'])
        self.assertEqual(rows[-1]['expected_sha'],native.HISTORICAL_AFTER_SHA)
        self.assertEqual(len(rows[1:-1]),184)

    def test_historical_projection_does_not_mutate_and_rejects_stale_pa(self):
        source=[dict(uid=1,potentialAbility=150)]
        intent=dict(uid=1,field='pa',status='INTENT',old=150,new=151)
        self.assertEqual(native.historical_projection(source,[intent]),native_digest([dict(uid=1,potentialAbility=151)]))
        self.assertEqual(source,[dict(uid=1,potentialAbility=150)])
        for bad in ([dict(intent,old=149)], [intent,intent]):
            with self.assertRaises(ValueError):native.historical_projection(source,bad)

    def alias_fixture(self):
        rows=copy.deepcopy(self.snapshot['players'])
        existing={p['uid'] for p in rows}
        for uid in native.HISTORICAL_NAME_UIDS:
            if uid not in existing:
                rows.append(dict(copy.deepcopy(rows[0]),uid=uid))
        for p in rows:
            if p['uid'] in native.HISTORICAL_NAME_UIDS:p['name']='Historical '+str(p['uid'])
        rows.sort(key=lambda p:p['uid'])
        snap=dict(self.snapshot,players=rows)
        ref=dict(date=snap['game_date'],build=snap['build'],baseline=copy.deepcopy(rows))
        return snap,ref,native.historical_names(ref)

    def test_name_projection_keeps_live_rows_and_proves_all_other_fields(self):
        snap,ref,names=self.alias_fixture();actual=copy.deepcopy(snap)
        for p in actual['players']:
            if p['uid'] in native.HISTORICAL_NAME_UIDS:p['name']='Live '+str(p['uid'])
        original=copy.deepcopy(actual)
        with patch.object(native,'verify_reference_population') as verify:
            projected=native.reference_snapshot(actual,ref,names)
        self.assertEqual(projected,snap);self.assertEqual(actual,original)
        verify.assert_called_once_with({'baseline':ref['baseline']})

    def test_projection_blocks_other_field_uid_or_wrong_reference_name(self):
        snap,ref,names=self.alias_fixture()
        for field in ('fullName','clubUid','currentAbility','potentialAbility','dateOfBirth','positions','age','contractExpires','nationUid'):
            bad=copy.deepcopy(snap);p=next(x for x in bad['players'] if x['uid']==native.HISTORICAL_NAME_UIDS[0])
            if field=='currentAbility':p[field]=max(1,p[field]-1)
            elif field=='potentialAbility':p[field]=p[field]+1 if p[field]<200 else p[field]-1
            elif field=='dateOfBirth':p[field]=dict(year=1990,month=1,day=1)
            else:p[field]='DIFFERENT'
            with self.subTest(field=field),self.assertRaises(ValueError):native.reference_snapshot(bad,ref,names)
        for bad in (dict(names,**{'999':'Other'}), {str(native.HISTORICAL_NAME_UIDS[0]):'Wrong'}):
            with self.assertRaises(ValueError):native.reference_snapshot(snap,ref,bad)
        wrong=dict(names);wrong[str(native.HISTORICAL_NAME_UIDS[0])]='Wrong'
        with self.assertRaisesRegex(ValueError,'Diferencias fuera'):native.reference_snapshot(snap,ref,wrong)
        extra=copy.deepcopy(snap);extra['players'][0]['name']='Changed outside the observed UIDs'
        if extra['players'][0]['uid'] not in native.HISTORICAL_NAME_UIDS:
            with self.assertRaisesRegex(ValueError,'Diferencias fuera'):native.reference_snapshot(extra,ref,names)
        missing=copy.deepcopy(snap);missing['players']=[p for p in missing['players'] if p['uid']!=native.HISTORICAL_NAME_UIDS[0]]
        with self.assertRaises(ValueError):native.reference_snapshot(missing,ref,names)

    def test_copy_rebase_uses_actual_names_and_exact_targets(self):
        snap,ref,names=self.alias_fixture();state=dict(self.state,count=len(snap['players']))
        with patch.object(native,'NATIVE_COUNT',state['count']):
            plan,_=native.prepare_sports(self.schedule,state,snap,snap)
            actual=copy.deepcopy(snap);actual['saves_loaded']=2
            for p in actual['players']:
                if p['uid'] in native.HISTORICAL_NAME_UIDS:p['name']='Copy '+str(p['uid'])
            result=native.rebase_sports_copy(plan,actual,names)
            self.assertEqual(result['baseline'],actual['players']);self.assertEqual(result['changes'],plan['changes'])
            self.assertNotEqual(result['plan_sha'],plan['plan_sha']);self.assertNotEqual(result['expected_sha'],plan['expected_sha'])
            native.check_sports_plan(result)
            actual['players'][0]['clubUid']+=1
            with self.assertRaisesRegex(ValueError,'Poblacion de la copia distinta'):native.rebase_sports_copy(plan,actual,names)
            actual=copy.deepcopy(snap);actual['saves_loaded']=3
            with self.assertRaises(ValueError):native.rebase_sports_copy(plan,actual,names)

    def test_registry_state_requires_unique_exact_enabled_career(self):
        import sqlite3
        snap,ref,names=self.alias_fixture()
        with sqlite3.connect(':memory:') as reg:
            reg.row_factory=sqlite3.Row
            reg.executescript('CREATE TABLE career(id,enabled); CREATE TABLE checkpoint(sha,career,provenance,population,date,build,count);')
            date,build,digest,count=native.w.snapshot_state(snap)
            reg.execute('INSERT INTO career VALUES(?,1)',(native.w.pf.CAREER,))
            reg.execute('INSERT INTO checkpoint VALUES(?,?,?,?,?,?,?)',(native.w.pf.CURRENT,native.w.pf.CAREER,'test',digest,date,build,count))
            self.assertEqual(native.registered_state(reg,snap)['checkpoint'],native.w.pf.CURRENT)
            reg.execute('UPDATE career SET enabled=0')
            with self.assertRaisesRegex(ValueError,'no habilitada'):native.registered_state(reg,snap)
            reg.execute('UPDATE career SET enabled=1')
            reg.execute('INSERT INTO checkpoint VALUES(?,?,?,?,?,?,?)',('a'*64,native.w.pf.CAREER,'test',digest,date,build,count))
            with self.assertRaisesRegex(ValueError,'ambiguo'):native.registered_state(reg,snap)

    def test_feature_does_not_replace_old_gate(self):
        root=native.w.pf.MOTOR/'native_source/crates/wdp-annual-preflight'
        source=(root/'src/disposable_trial.rs').read_text()
        self.assertIn(native.TARGET_SHA,source)
        self.assertIn(native.HISTORICAL_AFTER_SHA,source)
        self.assertIn('sports-copy-trial = ["disposable-trial"]',(root/'Cargo.toml').read_text())
        self.assertIn('trial_plan(&raw,m,before)?',source)
        self.assertIn('registered_gate(m,&original,&copy,&journal_parent,&root)?',source)
        self.assertIn('beta_deportiva_nativa',source)

class SportsDiskGate(unittest.TestCase):
    """Exercise the real file gate with the real bounded runner and fake disk children."""
    def setUp(self):
        import tempfile
        from registro import create, register, new_career, set_enabled, sha_file, snapshot_state
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.saves = root/'saves'; self.saves.mkdir()
        self.old = self.saves/'old.fm'; self.old.write_bytes(b'old')
        self.current = self.saves/'current.fm'; self.current.write_bytes(b'current')
        self.reg = create(root/'reg.sqlite3'); self.addCleanup(self.reg.close)
        self.snap = dict(schema=1,build=BUILD,game_date=20280621,saves_loaded=1,players=[dict(
            uid=1,name='Test',fullName=None,dateOfBirth=dict(year=2000,month=1,day=1),age=28,
            clubUid=1,nationUid=1,positions=['st'],contractExpires=None,currentAbility=110,potentialAbility=130)])
        date,build,digest,count = snapshot_state(self.snap)
        cid = new_career(self.reg,'test'); old = sha_file(self.old)[0]
        register(self.reg,old,cid,None,20270621,build,'old','explicit_new_root','0'*64,1)
        register(self.reg,sha_file(self.current)[0],cid,old,date,build,'current','explicit_descendant',digest,count)
        set_enabled(self.reg,cid,True)
        self.calls = []; self.report = {}; self.reads = 0

    def read(self):
        self.reads += 1
        return copy.deepcopy(self.snap)

    def child(self,args,**kw):
        from types import SimpleNamespace
        from registro import sha_file
        op,path = args[3],Path(args[4]); self.calls.append((op,path.name))
        self.assertGreater(kw['timeout'],0)
        self.assertLessEqual(kw['timeout'],30 if op=='header' else 120)
        result = (20270621 if path==self.old else 20280621) if op=='header' else dict(
            sha=sha_file(path)[0],date=20280621,build='27.1.1+2511875',
            rows=[dict(index=1,uid=1,birth=20000101,ca=110,pa=130,name='Test')])
        Path(args[-1]).write_text(json.dumps(result),encoding='utf-8')
        return SimpleNamespace(returncode=0)

    def gate(self,runner=None,read=None):
        import io
        from contextlib import redirect_stdout
        from wdp_read_guard_0978 import BoundedDisk
        with redirect_stdout(io.StringIO()) as output:
            result = native.match_sports_disk(self.reg,self.saves,read or self.read,self.report,
                disk_factory=lambda trace: BoundedDisk(trace,runner=runner or self.child))
        self.output = output.getvalue()
        self.assertFalse(result['write_authorized'])
        self.assertEqual(self.report['disk_gate_result']['status'],result['status'])
        return result

    def test_complete_gate_and_progress(self):
        result=self.gate()
        self.assertEqual(result['status'],'REGISTERED_POPULATION_CANDIDATE')
        self.assertEqual(self.reads,2)
        self.assertCountEqual(self.calls,[('header','old.fm'),('header','current.fm'),('decode','current.fm')])
        self.assertEqual(sum(e['stage']=='inventory_ok' for e in self.report['disk_gate_trace']),2)
        self.assertIn('disk_decode_start',self.output); self.assertIn('current.fm',self.output)

    def test_timeout_remains_uncertain(self):
        import subprocess
        def run(args,**kw):
            if args[3]=='decode': raise subprocess.TimeoutExpired(args,kw['timeout'])
            return self.child(args,**kw)
        result=self.gate(run)
        self.assertEqual(result['status'],'UNRESOLVED_FILES')
        self.assertIn('current.fm',result['uncertain'][0]['error'])
        self.assertIn('disk_decode_timeout',self.output)

    def test_second_matching_file_still_blocks(self):
        (self.saves/'other.fm').write_bytes(b'different')
        self.assertEqual(self.gate()['status'],'AMBIGUOUS_SAVED_POPULATION')
        self.assertIn(('decode','other.fm'),self.calls)

    def test_inventory_change_still_blocks(self):
        def run(args,**kw):
            result=self.child(args,**kw)
            if args[3]=='decode':self.old.write_bytes(b'changed')
            return result
        self.assertEqual(self.gate(run)['status'],'STATE_OR_FILES_CHANGED')

    def test_live_change_still_blocks(self):
        def read():
            result=self.read()
            if self.reads==2:result['saves_loaded']=2
            return result
        self.assertEqual(self.gate(read=read)['status'],'STATE_OR_FILES_CHANGED')

class AbortedCopy(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        folder=Path(self.tmp.name).resolve();self.root=folder/'wdp';self.work=self.root/'ensayo_2028';self.work.mkdir(parents=True)
        self.saves=folder/'games';self.saves.mkdir()
        for name,value in [('GIRONA_TEST_2028v086.fm',b'a'),('GIRONA_TEST_MUNDIAL_v086.fm',b'b'),('WDP_BETA_COPY.fm',b'a')]:
            (self.saves/name).write_bytes(value)
        self.plan=dict(career='career',checkpoint='sha',changes=[1]*13)
        for name,value in [('source_plan.json',self.plan),('sports_preview.json',{}),('historical_names.json',{})]:
            (self.work/name).write_text(json.dumps(value))
        self.report=dict(tool='WDP native sports copy trial',status='BLOCKED_BEFORE_WRITE',stage='copy_prepare',writer_started=False,game_writes=0,write_authorized=False,error='[WinError 2] missing',copy=str(self.work/'WDP_BETA_COPY.fm'),career='career',checkpoint='sha',targets=13)
        self.path=folder/'report.json'
    def archive(self):
        import hashlib
        self.path.write_text(json.dumps(self.report))
        with patch.object(native,'check_sports_plan',lambda p:p), patch.object(native.w.pf,'CURRENT',hashlib.sha256(b'a').hexdigest()), patch.object(native.w.pf,'BASE',hashlib.sha256(b'b').hexdigest()):
            return native.archive_aborted_copy(self.root,self.saves,self.path)
    def test_archive_only_prewrite_evidence(self):
        archive=self.archive()
        self.assertFalse(self.work.exists());self.assertTrue((archive/'aborted_report.json').is_file())
        self.assertEqual((self.saves/'WDP_BETA_COPY.fm').read_bytes(),b'a')
        self.assertEqual((self.saves/'GIRONA_TEST_2028v086.fm').read_bytes(),b'a')
    def test_archive_blocks_writer_or_unknown_state(self):
        self.report['writer_started']=True
        with self.assertRaises(ValueError):self.archive()
        self.assertTrue(self.work.exists())
    def test_archive_blocks_ledger_or_extra_evidence(self):
        for p in (self.root/'registered_copy_cycles.sqlite3-wal',self.work/'reservation.json'):
            p.touch()
            with self.assertRaises(ValueError):self.archive()
            self.assertTrue(self.work.exists());p.unlink()
    def test_archive_blocks_changed_moved_copy(self):
        (self.saves/'WDP_BETA_COPY.fm').write_bytes(b'changed')
        with self.assertRaises(ValueError):self.archive()
        self.assertTrue(self.work.exists())

if __name__=='__main__':unittest.main()
