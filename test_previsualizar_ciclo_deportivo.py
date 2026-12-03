import copy
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from previsualizar_ciclo_deportivo import assess_pair,preview_pair,ro
from registro import create, new_career, register, BUILD
from beta_deportiva import CALENDAR,SAMPLE,load,build_report
from capturar_beta_deportiva import automatic_references,automatic_selection

A,B,C='a'*64,'b'*64,'c'*64

class AnnualSports(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.p=Path(temp.name)
        self.db=self.p/'reg.sqlite3';self.reg=create(self.db);self.addCleanup(self.reg.close)
        self.career=new_career(self.reg,'unrelated test career')
        self.settings=self.p/'fecha_anual.json';self.ledger=self.p/'registered_copy_cycles.sqlite3'
        self.register(A,None,20270621);self.register(B,A,20280621)
        with closing(sqlite3.connect(self.ledger)) as c, c:
            c.execute('CREATE TABLE registered_copy_cycles(career,cycle_year,state,plan_sha,checkpoint,result_sha,receipt)')
    def register(self,h,parent,date,cid=None):
        register(self.reg,h,cid or self.career,parent,date,BUILD,h[:4]+'.fm','explicit_descendant' if parent else 'explicit_new_root','f'*64,100)
    def gate(self,a=A,b=B):return assess_pair(self.reg,self.ledger,self.settings,a,b)
    def test_due_pair_no_writes(self):
        before=[p.read_bytes() for p in (self.db,self.ledger)]
        c=ro(self.db)
        try:r=assess_pair(c,self.ledger,self.settings,A,B)
        finally:c.close()
        self.assertEqual(r['status'],'REGISTERED_PAIR_PREVIEW_CANDIDATE')
        self.assertFalse(r['native_lineage_verified']);self.assertFalse(r['write_authorized']);self.assertFalse(r['applied_ledger_verified']);self.assertEqual(r['game_writes'],0)
        self.assertEqual(before,[p.read_bytes() for p in (self.db,self.ledger)])
    def test_unknown_and_other_branch(self):
        self.assertEqual(self.gate(b=C)['status'],'BLOCKED_REGISTERED_PAIR')
        self.register(C,A,20280621)
        self.assertEqual(self.gate(C,B)['status'],'BLOCKED_BASELINE_NOT_REGISTERED_ANCESTOR')
    def test_wrong_window_and_not_due(self):
        self.register(C,A,20280720)
        self.assertEqual(self.gate(b=C)['status'],'BLOCKED_ANNUAL_WINDOW')
        self.settings.write_text('{"schema":1,"month":8,"day":1}')
        # The due date is now August 2027, but the pair begins before that date;
        # use a separate short first-season checkpoint to test no due cycle.
        self.register('d'*64,A,20270720)
        self.assertEqual(self.gate(b='d'*64)['status'],'WAITING_ANNUAL_DATE')
    def test_missing_ledger_does_not_infer_empty(self):
        self.ledger.unlink();self.assertEqual(self.gate()['status'],'BLOCKED_EXPERIMENTAL_HISTORY');self.assertFalse(self.ledger.exists())
    def test_pending_reservation_blocks_before_engine(self):
        with closing(sqlite3.connect(self.ledger)) as c, c:c.execute('INSERT INTO registered_copy_cycles VALUES(?,?,?,?,?,?,?)',(self.career,2028,'HELD_PENDING_PERSISTENCE','e'*64,B,None,None))
        self.assertEqual(self.gate()['experimental_cycle']['status'],'CANDIDATE_EXPERIMENTAL_UNRESOLVED')
        self.assertEqual(self.gate()['status'],'BLOCKED_EXPERIMENTAL_HISTORY')
    def verified(self):
        r=dict(schema=1,status='COPY_VERIFIED',career=self.career,cycle_year=2028,plan_sha='e'*64,checkpoint=B,result_sha=C,applied=False,production_eligible=False,write_authorized=False,native_save_identity_verified=False,loaded_filename_operator_confirmed=True,game_writes_by_ledger=0,disk=dict(matched=100,native_players=100,native_not_decoded=0,changed=1,ca_changes=0,up=1,down=0,net_pa=3))
        with closing(sqlite3.connect(self.ledger)) as c, c:c.execute('INSERT INTO registered_copy_cycles VALUES(?,?,?,?,?,?,?)',(self.career,2028,'COPY_VERIFIED','e'*64,B,C,json.dumps(r)))
    def test_experimental_result_and_other_file_not_repeated(self):
        self.verified();self.register(C,B,20280621)
        for h,expected in ((B,'EXPERIMENTAL_CYCLE_EXISTS_OTHER_FILE'),(C,'EXACT_EXPERIMENTAL_RESULT_VERIFIED')):
            r=self.gate(b=h);self.assertEqual(r['status'],'BLOCKED_EXPERIMENTAL_HISTORY');self.assertEqual(r['experimental_cycle']['status'],expected)
    def test_future_without_link_stays_blocked(self):
        self.verified();self.register(C,B,20280621);self.register('d'*64,C,20290621)
        r=self.gate(C,'d'*64);self.assertEqual(r['status'],'BLOCKED_EXPERIMENTAL_HISTORY');self.assertEqual(r['registered_copy_gate']['status'],'BLOCKED_COPY_LINK_REQUIRED')
    def test_future_link_requires_baseline_on_result_branch(self):
        self.verified();self.register(C,B,20280621);self.register('d'*64,C,20290621)
        from confirmar_resultado_anual import LINK_SCHEMA
        with closing(sqlite3.connect(self.ledger)) as c:
            raw=json.loads(c.execute('SELECT receipt FROM registered_copy_cycles').fetchone()[0])
        digest=hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
        evidence=dict(schema=1,status='VERIFIED_COPY_LINKED_READ_ONLY',career=self.career,cycle_year=2028,checkpoint=B,result_sha=C,plan_sha='e'*64,receipt_sha=digest,user_declared=True,game_writes=0,applied=False,production_eligible=False,write_authorized=False,permanent_write_authorized=False,native_save_identity_verified=False,native_lineage_verified=False)
        with self.reg:
            self.reg.execute(LINK_SCHEMA)
            self.reg.execute('INSERT INTO verified_copy_link VALUES(?,?,?,?,?,?)',(self.career,2028,B,C,'e'*64,json.dumps(evidence)))
        self.assertEqual(self.gate(C,'d'*64)['status'],'REGISTERED_PAIR_PREVIEW_CANDIDATE')
        self.assertEqual(self.gate(B,'d'*64)['status'],'BLOCKED_BASELINE_BEFORE_VERIFIED_COPY')
    def test_unregistered_files_never_dispatch_engine(self):
        first,last=self.p/'a.fm',self.p/'b.fm';first.write_bytes(b'a');last.write_bytes(b'b')
        with patch('previsualizar_ciclo_deportivo.from_saves') as f:
            r=preview_pair(self.reg,self.ledger,self.settings,first,last,None,True)
            self.assertEqual(r['status'],'BLOCKED_REGISTERED_PAIR');f.assert_not_called()
    def test_engine_dispatch_and_hash_change(self):
        first,last=self.p/'a.fm',self.p/'b.fm';first.write_bytes(b'a');last.write_bytes(b'b')
        a,b=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (first,last)]
        cid=new_career(self.reg,'another');self.register(a,None,20270621,cid);self.register(b,a,20280621,cid)
        result=dict(estado='PREVISUALIZACION_SUPERVISADA',origen=a,final=b,ventana=['2027-06-21','2028-06-21'],write_authorized=False,game_writes=0)
        with patch('previsualizar_ciclo_deportivo.from_saves',return_value=result) as f:
            self.assertEqual(preview_pair(self.reg,self.ledger,self.settings,first,last,[987])['status'],'ANNUAL_OFFICIAL_PREVIEW_ONLY');f.assert_called_once()
        with patch('previsualizar_ciclo_deportivo.from_saves',side_effect=lambda *a,**k: (last.write_bytes(b'changed'),result)[1]):
            with self.assertRaisesRegex(ValueError,'cambiado'):preview_pair(self.reg,self.ledger,self.settings,first,last,[987])
    def test_real_archived_engine_replay_not_live(self):
        old,cur,before,after,selection=(load(SAMPLE/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats','selection'))
        r=build_report(old,cur,before,after,load(CALENDAR),selection)
        self.assertEqual((r['evaluados'],r['reparto']['up'],r['reparto']['down']),(230,13,0));self.assertFalse(r['write_authorized']);self.assertEqual(r['game_writes'],0)

class Scope(unittest.TestCase):
    def test_real_calendar_shortlist(self):
        refs,held=automatic_references(load(CALENDAR))
        self.assertEqual(refs,[7,22,51,124]);self.assertEqual(held[293],'NON_SIMPLE_ROUND_ROBIN');self.assertNotIn(4635,refs)
    def test_automatic_structural_filter_no_specific_ids(self):
        cal=copy.deepcopy(load(CALENDAR));g=next(g for g in cal['groups'] if g['competition']==51 and g['season']==2027);g['competition']=123456;cal['groups']=[g]
        self.assertEqual(automatic_references(cal)[0],[123456]);g['exact_table_memberships']=2
        self.assertEqual(automatic_references(cal)[0],[])
    def test_overlap_withdraws_both_and_incomplete_withdraws(self):
        cal=copy.deepcopy(load(CALENDAR));g=next(g for g in cal['groups'] if g['competition']==51 and g['season']==2027);g['competition']=900;g['teams']=4;g['fixtures']=g['played']=g['played_strictly_inside']=12
        h=copy.deepcopy(g);h['competition']=901;cal['groups']=[g,h]
        def fixtures(ref):
            return [SimpleNamespace(competition_id=ref,season_start_year=2027,home_team_id=x,away_team_id=y,home_club_uid=x+100,away_club_uid=y+100,home_team_slot=0,away_team_slot=0) for x in range(1,5) for y in range(1,5) if x!=y]
        a,b=fixtures(900),fixtures(901)
        selection,scope=automatic_selection(cal,iter(a+b));self.assertEqual(selection,[]);self.assertEqual(set(scope['held'].values()),{'CLUB_IN_MULTIPLE_CANDIDATE_DIVISIONS'})
        selection,scope=automatic_selection(cal,a+b[:1]);self.assertEqual(scope['references'],[900]);self.assertEqual(scope['held'][901],'FIXTURE_CLUB_COUNT_OR_IDENTITY_MISMATCH')

class ScopeCoverage(unittest.TestCase):
    def small_calendar(self, refs=(900,)):
        cal=copy.deepcopy(load(CALENDAR))
        g=next(g for g in cal['groups'] if g['competition']==51 and g['season']==2027)
        g.update(teams=4,fixtures=12,played=12,played_strictly_inside=12)
        cal['groups']=[dict(g,competition=ref,database_id_candidate=ref+1000) for ref in refs]
        return cal

    def fixtures(self,ref,offset=0):
        return [SimpleNamespace(competition_id=ref,season_start_year=2027,home_team_id=x+offset,away_team_id=y+offset,home_club_uid=x+100+offset,away_club_uid=y+100+offset,home_team_slot=0,away_team_slot=0) for x in range(1,5) for y in range(1,5) if x!=y]

    def test_missing_fixture_despite_all_clubs(self):
        selection,scope=automatic_selection(self.small_calendar(),self.fixtures(900)[:-1])
        self.assertEqual(selection,[])
        self.assertEqual(scope['held'][900],'FIXTURE_ROUND_ROBIN_INCOMPLETE_OR_DUPLICATED')

    def test_duplicate_pair_preserves_count_but_is_held(self):
        fs=self.fixtures(900)
        selection,scope=automatic_selection(self.small_calendar(),fs[:-1]+fs[:1])
        self.assertEqual(selection,[])
        self.assertEqual(scope['held'][900],'FIXTURE_ROUND_ROBIN_INCOMPLETE_OR_DUPLICATED')

    def test_duplicate_database_id_different_clubs(self):
        cal=self.small_calendar((900,901));cal['groups'][1]['database_id_candidate']=1900
        selection,scope=automatic_selection(cal,self.fixtures(900)+self.fixtures(901,1000))
        self.assertEqual(selection,[])
        self.assertEqual(set(scope['held'].values()),{'AMBIGUOUS_DATABASE_COMPETITION_REFERENCE'})

    def test_partial_scope_from_real_saved_metadata(self):
        from capturar_beta_deportiva import scope_coverage
        cal=load(CALENDAR)
        raw=load(CALENDAR.parents[1]/'configuracion_ligas_girona.json')[cal['sha']]
        settings={r['nation_code']:r for r in raw if r['sex']=='MALE'}
        for row in cal['selected_male_settings']:
            row['raw_values']=settings[row['nation_code']]['raw_values']
        refs,held=automatic_references(cal)
        result=scope_coverage(cal,refs,held)
        self.assertEqual(result['status'],'STRUCTURAL_SCOPE_PARTIAL')
        self.assertEqual((result['configured_countries'],result['countries_with_candidates']),(13,4))
        self.assertEqual(sum(r['minimum_levels_candidate'] for r in result['countries']),17)
        self.assertEqual(sum(r['missing_minimum'] for r in result['countries']),13)
        self.assertEqual(result['split_formats_held'],[dict(reference=293,season=2027,nation_code=755,main_fixtures=132,split_fixtures=60,other_fixtures=3)])
        self.assertFalse(result['division_scope_verified']);self.assertFalse(result['write_authorized'])

    def test_unknown_depth_never_verified(self):
        from capturar_beta_deportiva import scope_coverage
        cal=self.small_calendar();cal['selected_male_settings']=[{'nation_code':796,'division_label':'Example'}]
        r=scope_coverage(cal,[900],{})
        self.assertEqual(r['status'],'STRUCTURAL_SCOPE_NOT_VERIFIED');self.assertIsNone(r['countries'][0]['missing_minimum'])
        self.assertFalse(r['division_scope_verified'])

    def test_incomplete_depth_even_when_all_countries_present(self):
        from capturar_beta_deportiva import scope_coverage
        cal=self.small_calendar();cal['selected_male_settings']=[{'nation_code':796,'division_label':'Example','raw_values':[2,0]}]
        r=scope_coverage(cal,[900],{})
        self.assertEqual(r['status'],'STRUCTURAL_SCOPE_PARTIAL');self.assertEqual(r['countries'][0]['missing_minimum'],2)


class LocalAnnualSports(unittest.TestCase):
    """Temporary observed graph/UUID store; never live saves or production."""
    def setUp(self):
        from auditar_identidad_local import NAME,open_store
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name);self.settings=self.p/'fecha_anual.json'
        self.db_path=self.p/NAME;self.db=open_store(self.db_path);self.addCleanup(self.db.close)
        self.first=self.p/'a.fm';self.last=self.p/'b.fm'
        self.first.write_bytes(b'local-test-start');self.last.write_bytes(b'local-test-end')
        self.a,self.b=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.first,self.last)]

    def graph(self,a=None,b=None,start=20270621,end=20280621):
        from test_auditar_continuidad_residente import entry,P
        a,b=a or self.a,b or self.b
        return dict(components=[dict(files=[a,b],issues=[],career_candidate=None,parent_candidates={b:[a]})],
            context_references=[dict(sha=s,digest=P,first_utc=1,last_utc=1000) for s in (a,b)],
            capture_receipts=[entry(a,'LOAD',3),entry(b,'SAVE',5,time=200),entry(b,'LOAD',3,run='2'*32,pid=20,nonce='b'*32,time=300)],
            edge_evidence=[dict(source=a,destination=b,run='1'*32,seq=5)],
            node_metadata={a:[1,start],b:[1,end]})

    def bind(self,g,a=None,b=None):
        from auditar_identidad_local import reconcile
        return [reconcile(self.db,g,s,self.settings) for s in (a or self.a,b or self.b)]

    def gate(self,g,a=None,b=None):
        from previsualizar_ciclo_deportivo import assess_local_pair
        with closing(ro(self.db_path)) as db:
            return assess_local_pair(db,g,self.settings,a or self.a,b or self.b)

    def test_not_due_never_dispatches(self):
        from previsualizar_ciclo_deportivo import preview_local_pair
        g=self.graph(start=20260713,end=20260713);self.bind(g)
        with patch('previsualizar_ciclo_deportivo.from_saves') as engine:
            r=preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)
            engine.assert_not_called()
        self.assertEqual(r['status'],'WAITING_ANNUAL_DATE')
        self.assertEqual(r['next_due_date'],'2027-06-20')

    def test_due_reuses_existing_local_queue_read_only(self):
        g=self.graph();self.bind(g)
        before=self.db_path.read_bytes();r=self.gate(g)
        self.assertEqual(r['status'],'LOCAL_ANNUAL_SPORTS_PREVIEW_CANDIDATE')
        self.assertEqual(r['cycle_year'],2028)
        self.assertFalse(r['applied_ledger_verified']);self.assertFalse(r['write_authorized'])
        self.assertFalse(r['production_eligible']);self.assertIsNone(r['selected_checkpoint'])
        self.assertEqual(before,self.db_path.read_bytes())

    def test_candidate_missing_or_different_blocks(self):
        g=self.graph();self.bind(g)
        with self.db:self.db.execute('UPDATE local_annual_candidate SET sha=?',(self.a,))
        self.assertEqual(self.gate(g)['status'],'BLOCKED_LOCAL_ANNUAL_CANDIDATE_MISMATCH')
        with self.db:self.db.execute('DELETE FROM local_annual_candidate')
        self.assertEqual(self.gate(g)['status'],'WAITING_LOCAL_ANNUAL_CANDIDATE')

    def test_no_path_or_reverse_pair(self):
        g=self.graph();self.bind(g)
        self.assertEqual(self.gate(g,self.b,self.a)['status'],'BLOCKED_LOCAL_BASELINE_NOT_ANCESTOR')
        g['edge_evidence'].clear()
        self.assertEqual(self.gate(g)['status'],'BLOCKED_LOCAL_PATH')

    def test_short_first_cycle_is_explicit(self):
        g=self.graph(start=20260713,end=20270620);self.bind(g)
        r=self.gate(g)
        self.assertEqual(r['status'],'LOCAL_ANNUAL_SPORTS_PREVIEW_CANDIDATE')
        self.assertEqual(r['window_days'],342)
        self.assertEqual(r['initial_window']['reference_date'],'2026-07-13')
        self.assertEqual(r['initial_window']['due_date'],'2027-06-20')
        self.assertFalse(r['write_authorized'])

    def test_later_short_window_stays_blocked(self):
        g=self.graph(start=20270713,end=20280620);self.bind(g)
        with self.db:
            self.db.execute('UPDATE local_identity SET first_reference_date=20260713')
        self.assertEqual(self.gate(g)['status'],'BLOCKED_ANNUAL_WINDOW')

    def test_short_first_window_dispatched_and_contract_required(self):
        from previsualizar_ciclo_deportivo import preview_local_pair
        g=self.graph(start=20260713,end=20270620);self.bind(g)
        r=dict(estado='PREVISUALIZACION_SUPERVISADA',origen=self.a,final=self.b,ventana=['2026-07-13','2027-06-20'],write_authorized=False,game_writes=0)
        with patch('previsualizar_ciclo_deportivo.from_saves',return_value=r):
            with self.assertRaisesRegex(ValueError,'primera temporada'):
                preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)
        r['initial_window']=self.gate(g)['initial_window']
        with patch('previsualizar_ciclo_deportivo.from_saves',return_value=r) as engine:
            result=preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)
            self.assertEqual(engine.call_args.kwargs['initial_window'],r['initial_window'])
            self.assertEqual(result['status'],'LOCAL_ANNUAL_OFFICIAL_PREVIEW_ONLY')

    def test_engine_dispatch_and_revalidation(self):
        from previsualizar_ciclo_deportivo import preview_local_pair
        g=self.graph();self.bind(g)
        result=dict(estado='PREVISUALIZACION_SUPERVISADA',origen=self.a,final=self.b,ventana=['2027-06-21','2028-06-21'],write_authorized=False,game_writes=0)
        with patch('previsualizar_ciclo_deportivo.from_saves',return_value=result) as engine:
            r=preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)
            self.assertEqual(r['status'],'LOCAL_ANNUAL_OFFICIAL_PREVIEW_ONLY');engine.assert_called_once()
            self.assertTrue(engine.call_args.kwargs['automatic'])
        with patch('previsualizar_ciclo_deportivo.from_saves',side_effect=lambda *a,**k:(self.last.write_bytes(b'changed'),result)[1]):
            with self.assertRaisesRegex(ValueError,'cambiado'):preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)

    def test_queue_changed_during_engine(self):
        from previsualizar_ciclo_deportivo import preview_local_pair
        g=self.graph();self.bind(g)
        def change(*a,**k):
            with self.db:self.db.execute('DELETE FROM local_annual_candidate')
            return dict(write_authorized=False,game_writes=0)
        with patch('previsualizar_ciclo_deportivo.from_saves',side_effect=change):
            with self.assertRaisesRegex(ValueError,'Registro local cambiado'):preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)

    def test_real_archived_motor_through_local_queue(self):
        # The observations are a synthetic fixture; the sports input is the exact
        # archived Girona captures. This is not a new game or native lineage proof.
        from previsualizar_ciclo_deportivo import preview_local_pair
        old,cur,before,after,selection=(load(SAMPLE/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats','selection'))
        a,b=old['sha'],cur['sha'];g=self.graph(a,b);self.bind(g,a,b)
        def replay(first,last,refs,builder,*,automatic):
            return builder(old,cur,before,after,load(CALENDAR),selection)
        with patch('previsualizar_ciclo_deportivo.sha_file',side_effect=lambda p:(a if p==self.first else b,None)),patch('previsualizar_ciclo_deportivo.from_saves',side_effect=replay):
            r=preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)
        self.assertEqual(r['status'],'LOCAL_ANNUAL_OFFICIAL_PREVIEW_ONLY')
        s=r['sports_preview'];self.assertEqual((s['evaluados'],s['reparto']['up'],s['reparto']['down']),(230,13,0))
        targets=s['pa_targets_candidate'];self.assertEqual(targets['count'],13)
        self.assertEqual(sum(t['new_pa']-t['pa'] for t in targets['targets']),37)
        self.assertTrue(all(t['ca']==t['new_ca'] for t in targets['targets']))
        self.assertFalse(targets['write_authorized'])
        self.assertFalse(r['write_authorized']);self.assertFalse(r['applied_ledger_verified']);self.assertEqual(r['game_writes'],0)

    def test_select_known_baseline_and_reject_overwritten_alias(self):
        from previsualizar_ciclo_deportivo import choose_local_baseline
        g=self.graph();self.bind(g)
        g['path_index']={'path':{'versions':[dict(sha=self.a,path=str(self.first))]}}
        with closing(ro(self.db_path)) as db:
            selected,error=choose_local_baseline(db,g,self.settings,self.last,self.b)
            self.assertEqual(selected,self.first);self.assertIsNone(error)
            self.first.write_bytes(b'other content')
            selected,error=choose_local_baseline(db,g,self.settings,self.last,self.b)
            self.assertIsNone(selected);self.assertEqual(error['status'],'WAITING_LOCAL_BASELINE_FILE')

    def test_local_engine_refuses_wrong_report(self):
        from previsualizar_ciclo_deportivo import preview_local_pair
        g=self.graph();self.bind(g)
        r=dict(estado='PREVISUALIZACION_SUPERVISADA',origen=self.b,final=self.a,ventana=['2027-06-21','2028-06-21'],write_authorized=False,game_writes=0)
        with patch('previsualizar_ciclo_deportivo.from_saves',return_value=r):
            with self.assertRaisesRegex(ValueError,'otro par'):preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)

    def test_disjoint_uuid_or_path_does_not_dispatch(self):
        from test_auditar_continuidad_residente import entry,P
        g=self.graph();self.bind(g)
        c='e'*64
        g['components'].append(dict(files=[c],issues=[],career_candidate=None,parent_candidates={}))
        g['node_metadata'][c]=[2,20280621]
        g['context_references'].append(dict(sha=c,digest=P,first_utc=1,last_utc=1000))
        g['capture_receipts'].append(entry(c,'LOAD',3,run='3'*32,pid=30,nonce='c'*32,time=400))
        from auditar_identidad_local import reconcile
        reconcile(self.db,g,c,self.settings)
        self.assertEqual(self.gate(g,self.a,c)['status'],'BLOCKED_LOCAL_BASELINE_NOT_ANCESTOR')

    def test_local_engine_rejects_write_flags(self):
        from previsualizar_ciclo_deportivo import preview_local_pair
        g=self.graph();self.bind(g)
        with patch('previsualizar_ciclo_deportivo.from_saves',return_value=dict(write_authorized=True,game_writes=0)):
            with self.assertRaisesRegex(ValueError,'inseguro'):preview_local_pair(lambda a,b:self.gate(g,a,b),self.first,self.last)
