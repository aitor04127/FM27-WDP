import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import subprocess
import identificar_carrera_automatica as cli
from identidad_carrera import classify, registered_reference, short_name_fingerprint, group_anchors, FLAGS
from registro import snapshot_state, BUILD, create, new_career, register, sha_file
from lectura_guardado import FLAGS as DISK_FLAGS, SAVE_BUILD, identity_metadata, PREFIX, BETWEEN
from wdp_read_guard_0978 import BoundedDisk


def player(uid=1):
    return dict(uid=uid,name='Corto',fullName='Nombre completo',dateOfBirth=dict(year=2000,month=1,day=1),age=28,clubUid=1,nationUid=1,positions=['ST'],contractExpires=None,currentAbility=110,potentialAbility=130)


def snapshot():
    return dict(schema=1,build=BUILD,game_date=20280621,saves_loaded=1,players=[player()])


def row(sha,career,s):
    d,b,p,n=snapshot_state(s)
    return dict(sha=sha,career=career,date=d,build=b,population=p,count=n)


def metadata(r,word):
    return dict(sha=r['sha'],date=r['date'],build=SAVE_BUILD,words=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=word,word_at_46=1,**DISK_FLAGS))


def gate(s,sha='a'*64,word=123,status='REGISTERED_POPULATION_CANDIDATE',career='A'):
    d,b,p,n=snapshot_state(s)
    return dict(status=status,uncertain=[],date=d,population=p,players=n,loads=s['saves_loaded'],checkpoint=sha,career=career,
                candidates=[dict(sha=sha,matched=n,undecoded=0,disk_identity_candidate=word)],write_authorized=False,native_save_identity_verified=False,registration_authorized=False,native_lineage_verified=False)


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.s=snapshot();self.a=row('a'*64,'A',self.s);self.old=copy.deepcopy(self.s);self.old['game_date']=20270621
        self.b=row('b'*64,'B',self.old);self.rows=[self.a,self.b];self.meta={self.a['sha']:metadata(self.a,123),self.b['sha']:metadata(self.b,456)}
    def classify(self,g=None,s=None,rows=None,meta=None,refs=()):
        r=classify(g or gate(self.s),s or self.s,self.rows if rows is None else rows,self.meta if meta is None else meta,refs)
        for k,v in FLAGS.items():self.assertIs(r[k],v)
        return r
    def test_exact_checkpoint(self):
        r=self.classify();self.assertEqual((r['status'],r['career_candidate'],r['checkpoint_candidate']),('EXACT_REGISTERED_POPULATION_CANDIDATE','A',self.a['sha']))
    def test_reference_name_only_general(self):
        ref=registered_reference(self.a,self.s);s=copy.deepcopy(self.s);s['players'][0]['name']='Otro corto'
        self.assertNotEqual(snapshot_state(s),snapshot_state(self.s));self.assertEqual(short_name_fingerprint(s),short_name_fingerprint(self.s))
        r=self.classify(gate(s,status='REGISTRY_CONFLICT'),s,refs=[ref]);self.assertEqual(r['status'],'NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE')
    def test_all_other_fields_remain_strict(self):
        ref=registered_reference(self.a,self.s)
        for field,value in [('fullName','Otro'),('dateOfBirth',dict(year=2001,month=1,day=1)),('clubUid',2),('nationUid',2),('age',29),('positions',['GK']),('contractExpires',{}),('currentAbility',111),('potentialAbility',131),('uid',2),('extra','dato')]:
            with self.subTest(field=field):
                s=copy.deepcopy(self.s);s['players'][0][field]=value
                self.assertNotEqual(short_name_fingerprint(s),ref['fingerprint'])
                self.assertNotEqual(self.classify(gate(s,status='REGISTRY_CONFLICT'),s,refs=[ref])['status'],'NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE')
    def test_reference_must_match_old_digest(self):
        s=copy.deepcopy(self.s);s['players'][0]['name']='Otro'
        with self.assertRaises(ValueError):registered_reference(self.a,s)
    def test_order_and_load_counter_not_identity(self):
        s=copy.deepcopy(self.s);s['players'].append(player(2));t=copy.deepcopy(s);t['players'].reverse();t['saves_loaded']=9
        self.assertEqual(short_name_fingerprint(s),short_name_fingerprint(t))
    def test_date_still_strict(self):
        self.assertNotEqual(short_name_fingerprint(self.s),short_name_fingerprint(self.old))
    def test_duplicate_uid_rejected(self):
        s=copy.deepcopy(self.s);s['players'].append(player())
        with self.assertRaises(ValueError):short_name_fingerprint(s)
    def test_new_save_same_word(self):
        r=self.classify(gate(self.s,'c'*64,status='UNREGISTERED_POPULATION_CANDIDATE'));self.assertEqual(r['status'],'CAREER_CANDIDATE_ONLY');self.assertEqual(r['career_candidate'],'A');self.assertNotIn('checkpoint_candidate',r);self.assertNotIn('parent',r)
    def test_same_career_multiple_files_not_checkpoint(self):
        g=gate(self.s,'c'*64,status='AMBIGUOUS_SAVED_POPULATION');g['candidates'].append(dict(g['candidates'][0],sha='d'*64))
        r=self.classify(g);self.assertEqual(r['status'],'CAREER_CANDIDATE_ONLY');self.assertNotIn('checkpoint_candidate',r)
    def test_cross_career_word_collision(self):
        self.meta[self.b['sha']]=metadata(self.b,123)
        self.assertEqual(self.classify(gate(self.s,'c'*64,status='UNREGISTERED_POPULATION_CANDIDATE'))['status'],'AMBIGUOUS_CAREER_CANDIDATE')
    def test_same_career_multiple_words(self):
        self.b['career']='A'
        self.assertEqual(self.classify(gate(self.s,'c'*64,status='UNREGISTERED_POPULATION_CANDIDATE'))['status'],'AMBIGUOUS_CAREER_CANDIDATE')
    def test_distinct_matching_words(self):
        g=gate(self.s,'c'*64,status='AMBIGUOUS_SAVED_POPULATION');g['candidates'].append(dict(g['candidates'][0],sha='d'*64,disk_identity_candidate=456))
        self.assertEqual(self.classify(g)['status'],'AMBIGUOUS_OR_UNSUPPORTED_DISK_WORD')
    def test_missing_word(self):
        for word in (None,0,True,2**32):
            self.assertEqual(self.classify(gate(self.s,'c'*64,word,status='UNREGISTERED_POPULATION_CANDIDATE'))['status'],'AMBIGUOUS_OR_UNSUPPORTED_DISK_WORD')
    def test_unknown_word(self):
        r=self.classify(gate(self.s,'c'*64,789,status='UNREGISTERED_POPULATION_CANDIDATE'));self.assertEqual(r['status'],'UNKNOWN_CAREER_CANDIDATE');self.assertEqual(r['disk_word_candidate'],789);self.assertNotIn('career_candidate',r)
    def test_removed_anchor_reported(self):
        del self.meta[self.a['sha']];r=self.classify(gate(self.s,'c'*64,status='UNREGISTERED_POPULATION_CANDIDATE'));self.assertEqual(r['status'],'UNKNOWN_CAREER_CANDIDATE');self.assertIn(self.a['sha'],r['registered_anchors_missing'])
    def test_invalid_anchor_blocks_word(self):
        self.meta[self.b['sha']]['date']=20270101
        self.assertEqual(self.classify(gate(self.s,'c'*64,status='UNREGISTERED_POPULATION_CANDIDATE'))['status'],'BLOCKED_UNUSABLE_REGISTERED_ANCHOR')
    def test_hidden_registry_collision(self):
        self.rows.append(row('d'*64,'C',self.s));self.assertEqual(self.classify()['status'],'AMBIGUOUS_CAREER_CANDIDATE')
    def test_incomplete_coverage(self):
        g=gate(self.s);g['candidates'][0].update(matched=0,undecoded=1);self.assertEqual(self.classify(g)['status'],'BLOCKED_COVERAGE')
    def test_uncertain_inventory(self):
        g=gate(self.s);g['uncertain']=[{'sha':'c'*64}];self.assertEqual(self.classify(g)['status'],'BLOCKED_FILE_GATE')
    def test_unsafe_flags(self):
        g=gate(self.s);g['write_authorized']=True;self.assertEqual(self.classify(g)['status'],'BLOCKED_GATE_FLAGS')
    def test_session_change(self):
        g=gate(self.s);self.s['saves_loaded']=2;r=self.classify(g);self.assertEqual(r['status'],'BLOCKED_SNAPSHOT_CHANGED');self.assertEqual(r['snapshot_mismatch'],{'loads':{'expected':1,'observed':2}})
    def test_population_mismatch_detail(self):
        g=gate(self.s);g['population']='0'*64
        r=self.classify(g);self.assertEqual(r['status'],'BLOCKED_SNAPSHOT_CHANGED');self.assertEqual(r['snapshot_mismatch'],{'population':{'expected':'0'*64,'observed':snapshot_state(self.s)[2]}})
        self.assertNotIn('career_candidate',r)
    def test_bad_reference_binding(self):
        ref=registered_reference(self.a,self.s);ref['career']='C';self.assertEqual(self.classify(gate(self.s,status='REGISTRY_CONFLICT'),refs=[ref])['status'],'BLOCKED_REFERENCE_BINDING')
    def test_conflicting_registered_candidate_word(self):
        g=gate(self.s,self.b['sha'],123,status='REGISTRY_CONFLICT');self.assertEqual(self.classify(g)['status'],'AMBIGUOUS_CAREER_CANDIDATE')
    def test_unrecognized_old_population_remains_advisory(self):
        s=copy.deepcopy(self.s);s['players'][0]['clubUid']=8;g=gate(s,status='REGISTRY_CONFLICT')
        self.assertEqual(self.classify(g,s)['status'],'CAREER_CANDIDATE_ONLY')


class HistoricalReplay(unittest.TestCase):
    def test_real_metadata_groups(self):
        # Replay authentic metadata only; registered rows below are synthetic anchors
        # associated with the known independent test groups, not a live SQLite export.
        data=json.loads((Path(__file__).parent/'evidencia/guardados_reales_20261202/metadata.json').read_text())
        bysha={r['sha']:r for r in data};self.assertEqual(len(bysha),9)
        rows=[];meta={}
        for sha,x in bysha.items():
            name=x['file']
            label=('Girona' if name.startswith(('GIRONA_', 'WDP_BETA_')) else
                   'A' if name.startswith(('WDP_DIAG_EVENTOS_A','WDP_MODO_A')) else
                   'B' if name.startswith('WDP_MODO_B') else
                   'C' if name.startswith('WDP_MODO_C') else self.fail('Unexpected historical file'))
            s=snapshot();s['game_date']=int(x['game_date'].replace('-',''))
            rows.append(row(sha,label,s));meta[sha]=dict(sha=sha,date=s['game_date'],build=x['build'],words=x['words'])
        groups,missing,unusable,conflicts=group_anchors(rows,meta)
        self.assertEqual({w:sorted(v) for w,v in groups.items()},{7180255:['Girona'],9694864:['A'],8212930:['B'],2019353:['C']})
        self.assertEqual((missing,unusable,conflicts),([],[],[]))
        self.assertEqual(sum(len(x) for x in groups[7180255].values()),4)


class MetadataReader(unittest.TestCase):
    def test_hash_bound_small_section_only(self):
        import datetime as dt
        raw=PREFIX+(123).to_bytes(4,'little')+BETWEEN+(1).to_bytes(4,'little')
        raw=raw.ljust(7359,b'\0')
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'test.fm';path.write_bytes(b'fake')
            info=SimpleNamespace(game='FM27',build=SAVE_BUILD,game_date=dt.date(2028,6,21))
            with patch('fmsave._container.read_index',return_value='index'),patch('fmsave._version.read_save_info',return_value=info),patch('fmsave._container.read_section',return_value=raw) as section:
                m=identity_metadata(path)
                section.assert_called_once_with('index','game_info')
            self.assertEqual(m['sha'],sha_file(path)[0]);self.assertEqual(m['date'],20280621);self.assertEqual(m['words']['word_at_36'],123)
    def test_file_changed_during_read_rejected(self):
        import datetime as dt
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'test.fm';path.write_bytes(b'fake')
            info=SimpleNamespace(game='FM27',build=SAVE_BUILD,game_date=dt.date(2028,6,21))
            def section(*args):path.write_bytes(b'changed');return b''
            with patch('fmsave._container.read_index',return_value='index'),patch('fmsave._version.read_save_info',return_value=info),patch('fmsave._container.read_section',side_effect=section):
                with self.assertRaisesRegex(ValueError,'cambiado'):identity_metadata(path)


class BoundedMetadata(unittest.TestCase):
    def test_isolated_identity_with_header_limit(self):
        def runner(args,**kw):
            self.assertEqual(args[2:4],['--child','identity']);self.assertLessEqual(kw['timeout'],30)
            Path(args[-1]).write_text('{}');return SimpleNamespace(returncode=0)
        self.assertEqual(BoundedDisk(lambda *a,**k:None,runner=runner).identity('x.fm'),{})
    def test_timeout(self):
        def runner(args,**kw):raise subprocess.TimeoutExpired(args,kw['timeout'])
        with self.assertRaises(TimeoutError):BoundedDisk(lambda *a,**k:None,runner=runner).identity('x.fm')


class LiveWrapper(unittest.TestCase):
    def test_real_gate_with_fake_reader_no_disk_or_db_change(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td);saves=folder/'games';saves.mkdir();exe=folder/'fmlibre-probe.exe';exe.write_bytes(b'fake reader')
            a=saves/'old.fm';a.write_bytes(b'old');new=saves/'renamed.fm';new.write_bytes(b'new')
            old=snapshot();old['game_date']=20270621;cur=snapshot();ah=sha_file(a)[0];nh=sha_file(new)[0]
            dbpath=folder/'carreras.sqlite3';db=create(dbpath);cid=new_career(db,'arbitrary');d,b,p,n=snapshot_state(old);register(db,ah,cid,None,d,b,a.name,'explicit_new_root',p,n);db.close()
            (folder/'menu_config.json').write_text(json.dumps(dict(probe=str(exe),saves=str(saves))))
            (folder/'menu_sesion.json').write_text(json.dumps(dict(pid=12,loads=1,nonce='n')))
            def head(p):return 20270621 if p==a else 20280621
            def decode(p):return dict(sha=sha_file(p)[0],date=20280621,build=SAVE_BUILD,rows=[dict(index=1,uid=1,birth=20000101,ca=110,pa=130,name='Corto')],words=metadata(row(nh,cid,cur),123)['words'])
            def context(p):
                is_old=p==a;sha=ah if is_old else nh
                return dict(metadata(row(sha,cid,old if is_old else cur),123),settings=[dict(nation_code=755,sex='MALE',division_label='Bundesliga',raw_values=[0,0],playable_mode='UNKNOWN')],clubs=[dict(uid=1,name='Club')])
            disk=SimpleNamespace(header=head,decode=decode,identity=lambda p:metadata(row(ah,cid,old),123),context=context)
            before={p:sha_file(p)[0] for p in (dbpath,a,new)}
            with patch.object(cli,'os',SimpleNamespace(name='nt')),patch.object(cli.w.pf,'READER_SHA',sha_file(exe)[0]),patch.object(cli.w,'challenge_valid',return_value=True),patch.object(cli.w,'single_game',return_value=True),patch.object(cli.w,'probe',side_effect=lambda *a:copy.deepcopy(cur)),patch.object(cli,'BoundedDisk',return_value=disk):
                r=cli.inspect(folder)
            self.assertEqual(r['status'],'CAREER_CANDIDATE_ONLY');self.assertEqual(r['career_candidate'],cid);self.assertFalse(r['write_authorized']);self.assertEqual(before,{p:sha_file(p)[0] for p in before})
            self.assertEqual(r['multifactor']['status'],'MULTIFACTOR_CONTEXT_ONLY');self.assertEqual(r['multifactor']['candidates'][0]['profile']['sha'],nh);self.assertIsNone(r['multifactor']['file_candidate']);self.assertFalse(r['multifactor']['live_league_configuration_verified']);self.assertTrue(r['multifactor']['candidates'][0]['anchor_comparisons'][0]['same_configuration'])


class AdvisoryRetry(unittest.TestCase):
    def run_case(self, advice, gates=None, registry=None, guard=None):
        g=gate(snapshot());g['inventory']={'a'*64:['original.fm']}
        disk=SimpleNamespace(decode=lambda p:None,header=lambda p:None)
        with patch.object(cli,'check_rows',side_effect=registry or ([],[],[])),patch.object(cli.w,'match_registry',side_effect=gates or (g,g)) as match,patch.object(cli,'CareerAdvisor') as advisor:
            advisor.return_value.inspect.side_effect=advice
            r=cli.advise_with_retry(None,None,lambda:snapshot(),lambda:snapshot(),guard or (lambda:None),lambda *a,**k:None,lambda p:{},[],disk)
            return r,match.call_count,advisor.return_value.inspect.call_count
    def mismatch(self,field='population'):
        return cli.result('BLOCKED_SNAPSHOT_CHANGED',snapshot_mismatch={field:dict(expected='old',observed='new')})
    def test_full_retry_success(self):
        r,m,a=self.run_case([self.mismatch(),cli.result('UNKNOWN_CAREER_CANDIDATE')]);self.assertEqual((r['status'],m,a),('UNKNOWN_CAREER_CANDIDATE',2,2));self.assertEqual(len(r['attempts']),2);self.assertFalse(r['write_authorized'])
    def test_repeated_mismatch_stops(self):
        r,m,a=self.run_case([self.mismatch(),self.mismatch()]);self.assertEqual((r['status'],m,a),('BLOCKED_SNAPSHOT_CHANGED',2,2))
    def test_changed_load_not_retried(self):
        r,m,a=self.run_case([self.mismatch('loads')]);self.assertEqual((r['status'],m,a),('BLOCKED_SNAPSHOT_CHANGED',1,1))
    def test_other_block_not_retried(self):
        r,m,a=self.run_case([cli.result('BLOCKED_ADVISORY_CHANGED')]);self.assertEqual((r['status'],m,a),('BLOCKED_ADVISORY_CHANGED',1,1))
    def test_registry_change_blocks_retry(self):
        r,m,a=self.run_case([self.mismatch()],registry=[[],[],[{'sha':'a'*64}]]);self.assertEqual((r['status'],m,a),('BLOCKED_RETRY_REGISTRY_CHANGED',1,1))
    def test_file_change_blocks_retry(self):
        g=gate(snapshot());g['inventory']={'a'*64:['original.fm']};new=copy.deepcopy(g);new['inventory']['a'*64]=['renamed.fm']
        r,m,a=self.run_case([self.mismatch()],gates=[g,new]);self.assertEqual((r['status'],m,a),('BLOCKED_RETRY_FILES_CHANGED',2,1))
    def test_file_gate_details_preserved(self):
        r,m,a=self.run_case([],gates=[dict(status='STATE_OR_FILES_CHANGED',differences={'player_fields':{'name':2}})]);self.assertEqual((r['status'],m,a),('BLOCKED_FILE_GATE',1,0));self.assertEqual(r['differences'],{'player_fields':{'name':2}})


if __name__=='__main__':unittest.main()
