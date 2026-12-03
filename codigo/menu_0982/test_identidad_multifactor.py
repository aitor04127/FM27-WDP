import copy
import json
import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from identidad_carrera import FLAGS, result, publishable_advice
from identidad_multifactor import combine, collect_profiles, event_hint, context_record, preferred_name, profile_key
from eventos_guardado import candidate_hint
from lectura_guardado import FLAGS as DISK_FLAGS, SAVE_BUILD, context_metadata
import test_event_name_candidate as event_fixture
from wdp_read_guard_0978 import BoundedDisk


class MultifactorTests(unittest.TestCase):
    def setUp(self):
        self.f=event_fixture.EventNameCandidate();self.f.setUp();self.g=copy.deepcopy(self.f.g)
        self.g.update(status='AMBIGUOUS_SAVED_POPULATION',date=20260713)
        self.g['candidates'][0]['disk_identity_candidate']=123
        self.other='a'*64
        self.g['candidates'].append(dict(self.g['candidates'][0],sha=self.other,aliases=['other.fm']))
        self.g['inventory'][self.other]=['other.fm']
        self.advice=result('CAREER_CANDIDATE_ONLY',career_candidate='A')
        self.ch=self.f.correlated_challenge()
        self.hint=candidate_hint(self.f.rows,self.g,self.ch,self.f.t)
        self.rows=[dict(sha=self.other,career='A',date=20260713)]
    def check(self,r):
        for k,v in FLAGS.items():self.assertIs(r[k],v)
        self.assertIsNone(r['selected_checkpoint']);self.assertIsNone(r['selected_parent'])
        return r
    def profile(self,sha):
        return dict(sha=sha,date=20260713,build=SAVE_BUILD,words=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=123,word_at_46=1,**DISK_FLAGS),settings=[dict(nation_code=755,sex='MALE',division_label='Bundesliga',raw_values=[0,0],playable_mode='UNKNOWN')],clubs=[dict(uid=1,name='Club')])
    def profiles(self):
        return {sha:context_record(sha,self.profile(sha),20260713,123) for sha in (self.f.b,self.other)}
    def test_real_name_trace_selects_file_advisory_only(self):
        r=self.check(combine(self.advice,self.g,self.rows,self.profiles(),[],self.hint))
        self.assertEqual(r['status'],'MULTIFACTOR_FILE_CANDIDATE_ONLY');self.assertEqual(r['file_candidate'],self.f.b)
        self.assertEqual(len(r['candidates']),2)
    def test_no_name_preserves_ambiguity_even_equal_profiles(self):
        r=self.check(combine(self.advice,self.g,self.rows,self.profiles(),[]))
        self.assertEqual(r['status'],'MULTIFACTOR_AMBIGUOUS_FILE');self.assertIsNone(r['file_candidate'])
    def test_changed_leagues_and_club_are_context_not_veto(self):
        p=self.profiles();p[self.other]['settings'][0]['raw_values']=[1,2];p[self.other]['clubs'][0]['uid']=9
        r=self.check(combine(self.advice,self.g,self.rows,p,[],self.hint));c=r['candidates'][0]['anchor_comparisons'][0]
        self.assertFalse(c['same_configuration']);self.assertFalse(c['same_clubs']);self.assertEqual(r['file_candidate'],self.f.b)
    def test_unknown_mode_is_not_playable(self):
        p=self.profiles();self.assertFalse(p[self.f.b]['playable_modes_verified'])
        self.assertFalse(combine(self.advice,self.g,self.rows,p,[])['live_league_configuration_verified'])
    def test_base_conflict_not_overridden(self):
        r=self.check(combine(result('AMBIGUOUS_CAREER_CANDIDATE'),self.g,self.rows,self.profiles(),[],self.hint))
        self.assertEqual(r['status'],'BASE_IDENTITY_UNRESOLVED');self.assertIsNone(r['file_candidate'])
    def test_partial_population_not_selected(self):
        self.g['candidates'][0]['undecoded']=1;self.g['candidates'][0]['matched']-=1
        self.assertIsNone(self.check(combine(self.advice,self.g,self.rows,self.profiles(),[],self.hint))['file_candidate'])
    def partial_gate(self):
        g=copy.deepcopy(self.g)
        n=g['players'];g['candidates'][0].update(matched=n-201,undecoded=201)
        return g
    def partial_hint(self,g,ch=None,now=None,rows=None):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'events.jsonl';path.write_text('\n'.join(map(json.dumps,self.f.rows if rows is None else rows))+'\n')
            return event_hint(path,g,lambda:self.ch if ch is None else ch,lambda:self.f.t if now is None else now)
    def test_partial_load_is_separate_and_never_promoted_to_full(self):
        g=self.partial_gate();h=self.partial_hint(g)
        self.assertIsNone(candidate_hint(self.f.rows,g,self.ch,self.f.t))
        self.assertEqual(h['status'],'EVENT_NAME_PARTIAL_POPULATION_CANDIDATE_ONLY');self.assertNotIn('checkpoint_candidate',h)
        r=self.check(combine(self.advice,g,self.rows,self.profiles(),[],h))
        self.assertEqual(r['status'],'MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY');self.assertIsNone(r['file_candidate'])
        self.assertEqual(r['partial_file_candidate'],self.f.b);self.assertEqual(r['partial_coverage']['undecoded'],201)
    def test_partial_name_collision_never_selected(self):
        g=self.partial_gate();g['inventory'][self.other].append(r'D:\other\WDP_MODO_B.fm')
        self.assertIsNone(self.partial_hint(g))
    def test_partial_coverage_and_flags_fail_closed(self):
        for change in (dict(uncertain=[{}]),dict(write_authorized=True),dict(loads=3)):
            with self.subTest(change=change):self.assertIsNone(self.partial_hint(dict(self.partial_gate(),**change)))
        for m,u in ((100,15838),(15937,201),(True,15937),(-1,15939)):
            g=self.partial_gate();g['candidates'][0].update(matched=m,undecoded=u)
            with self.subTest(m=m,u=u):self.assertIsNone(self.partial_hint(g))
    def test_partial_requires_current_correlated_event(self):
        g=self.partial_gate()
        self.assertIsNone(self.partial_hint(g,ch=self.f.ch))
        self.assertIsNone(self.partial_hint(g,ch=dict(self.ch,utc=self.f.t+181),now=self.f.t+181))
        self.assertIsNone(self.partial_hint(g,ch=dict(self.ch,observer_cursor=dict(self.ch['observer_cursor'],seq=8))))
    def test_partial_requires_context_and_unambiguous_base_career(self):
        g=self.partial_gate();h=self.partial_hint(g)
        self.assertIsNone(self.check(combine(self.advice,g,self.rows,{},[],h))['partial_file_candidate'])
        self.assertIsNone(self.check(combine(result('AMBIGUOUS_CAREER_CANDIDATE'),g,self.rows,self.profiles(),[],h))['partial_file_candidate'])
        p=self.profiles();p[self.f.b]['date']+=1
        self.assertIsNone(self.check(combine(self.advice,g,self.rows,p,[],h))['partial_file_candidate'])
    def test_partial_hint_cannot_outlive_event(self):
        g=self.partial_gate();multi=combine(self.advice,g,self.rows,self.profiles(),[],self.partial_hint(g))
        advice=dict(self.advice,file_gate=g['status'],multifactor=multi,observed_utc=self.f.t,**{k:self.ch[k] for k in ('pid','nonce','loads','observer_cursor')})
        self.assertTrue(publishable_advice(advice,g['status'],self.ch,self.f.t))
        t=self.f.t+181
        self.assertFalse(publishable_advice(dict(advice,observed_utc=t),g['status'],dict(self.ch,utc=t),t))
    def partial_capture_fixture(self,td):
        from registro_observado import capture_multifactor
        folder=Path(td)/'local';trace=Path(td)/'events.jsonl';trace.write_text('\n'.join(map(json.dumps,self.f.rows))+'\n')
        g=self.partial_gate();h=self.partial_hint(g)
        advice=dict(self.advice,multifactor=combine(self.advice,g,self.rows,self.profiles(),[],h))
        def capture(a=advice,ch=self.ch,now=self.f.t):
            return capture_multifactor(folder,None,g,a,trace,lambda:ch,self.ch,lambda:now,lambda:None)
        return folder,trace,g,advice,capture
    def test_partial_receipt_persistent_and_idempotent(self):
        import sqlite3
        from contextlib import closing
        from registro_observado import NAME,PARTIAL_NAME
        with tempfile.TemporaryDirectory() as td:
            folder,trace,g,a,capture=self.partial_capture_fixture(td)
            r=capture();self.assertEqual(r['status'],'PARTIAL_OBSERVATION_RECORDED')
            self.assertEqual(capture()['status'],'PARTIAL_OBSERVATION_ALREADY_RECORDED')
            self.assertFalse((folder/NAME).exists());self.assertFalse((folder/'WDP_DIAGNOSTICO.zip').exists())
            with closing(sqlite3.connect(folder/PARTIAL_NAME)) as db:
                rows=db.execute('SELECT digest,sha,receipt_json FROM partial_load').fetchall()
            self.assertEqual(len(rows),1);digest,sha,raw=rows[0];receipt=json.loads(raw)
            self.assertEqual((digest,sha),(r['receipt_digest'],self.f.b));self.assertEqual(receipt['coverage']['undecoded'],201)
            self.assertEqual(receipt['origin'],'CLI_MULTIFACTOR_READ_ONLY')
            for k,v in FLAGS.items():self.assertIs(receipt[k],v)
    def test_partial_receipt_rejects_modified_context_or_event(self):
        with tempfile.TemporaryDirectory() as td:
            folder,trace,g,a,capture=self.partial_capture_fixture(td)
            for change in ('flag','sha','event','profile','coverage','parent','career'):
                b=copy.deepcopy(a);m=b['multifactor']
                if change=='flag':m['write_authorized']=True
                elif change=='sha':m['partial_file_candidate']=self.other
                elif change=='event':m['event']['request_seq']+=1
                elif change=='profile':m['candidates'][0]['profile']['configuration_hash']='f'*64
                elif change=='coverage':m['partial_coverage']['undecoded']+=1
                elif change=='parent':m['selected_parent']=self.other
                else:m['career_candidate']='wrong'
                with self.subTest(change=change):self.assertEqual(capture(b)['status'],'OBSERVATION_NOT_RECORDED')
            self.assertFalse(folder.exists())
    def test_partial_receipt_preserves_existing_graph_and_bundle(self):
        from registro_observado import NAME,PARTIAL_NAME
        with tempfile.TemporaryDirectory() as td:
            folder,trace,g,a,capture=self.partial_capture_fixture(td)
            folder.mkdir();(folder/NAME).write_bytes(b'existing graph');(folder/'WDP_DIAGNOSTICO.zip').write_bytes(b'existing bundle')
            self.assertEqual(capture()['status'],'PARTIAL_OBSERVATION_RECORDED')
            self.assertEqual((folder/NAME).read_bytes(),b'existing graph')
            self.assertEqual((folder/'WDP_DIAGNOSTICO.zip').read_bytes(),b'existing bundle')
            self.assertTrue((folder/PARTIAL_NAME).exists())

    def test_partial_receipt_refuses_stale_or_changed_cursor(self):
        with tempfile.TemporaryDirectory() as td:
            folder,trace,g,a,capture=self.partial_capture_fixture(td)
            t=self.f.t+181
            self.assertEqual(capture(ch=dict(self.ch,utc=t),now=t)['status'],'OBSERVATION_NOT_RECORDED')
            self.assertEqual(capture(ch=dict(self.ch,observer_cursor=dict(self.ch['observer_cursor'],seq=100)))['status'],'OBSERVATION_NOT_RECORDED')
            self.assertFalse(folder.exists())
    def test_partial_automatic_load_uses_separate_store(self):
        from registro_observado import AutomaticObservationRecorder,AUTO_FLAG,AUTO_TOKEN,NAME,PARTIAL_NAME
        with tempfile.TemporaryDirectory() as td:
            folder,trace,g,a,capture=self.partial_capture_fixture(td)
            observer=AutomaticObservationRecorder(folder,Path(td)/'plugin',Path(td)/'saves',trace,lambda:self.ch,lambda:self.f.t,lambda *a,**k:None)
            self.assertFalse(observer.wants(g,self.ch));folder.mkdir();(folder/AUTO_FLAG).write_text(AUTO_TOKEN)
            self.assertTrue(observer.wants(g,self.ch))
            self.assertEqual(observer.record(None,g,a,self.ch,lambda:None)['status'],'PARTIAL_OBSERVATION_RECORDED')
            self.assertFalse(observer.wants(g,self.ch));self.assertTrue((folder/PARTIAL_NAME).exists());self.assertFalse((folder/NAME).exists())

    def test_missing_context_not_equivalent(self):
        r=self.check(combine(self.advice,self.g,self.rows,{},[{'error':'unavailable'}]))
        self.assertIsNone(r['candidates'][0]['profile']);self.assertEqual(r['candidates'][0]['anchor_comparisons'],[])
    def test_context_hash_date_and_word_bound(self):
        for change in (dict(sha='b'*64),dict(date=20260714),dict(build='wrong'),dict(words=dict(self.profile(self.f.b)['words'],word_at_36=42))):
            with self.subTest(change=change),self.assertRaises(ValueError):context_record(self.f.b,dict(self.profile(self.f.b),**change),20260713,123)
    def test_bounded_context_and_cache(self):
        calls=[]
        def read(path):
            calls.append(path);return self.profile(self.f.b if str(path)==self.f.path else self.other)
        # On POSIX, Windows paths are kept as literal path strings.
        disk=SimpleNamespace(context=read);cache=OrderedDict()
        p,e=collect_profiles(self.g,self.rows,disk,limit=1,cache=cache)
        self.assertEqual(len(p),1);self.assertEqual(len(e),1)
        collect_profiles(self.g,self.rows,disk,limit=1,cache=cache);self.assertEqual(len(calls),1)
    def test_event_requires_cursor_stability(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'events.jsonl';path.write_text('\n'.join(map(json.dumps,self.f.rows))+'\n')
            self.assertIsNotNone(event_hint(path,self.g,lambda:self.ch,lambda:self.f.t))
            self.assertIsNone(event_hint(path,self.g,lambda:self.f.ch,lambda:self.f.t))
            states=iter([self.ch,dict(self.ch,observer_cursor=dict(self.ch['observer_cursor'],seq=10))])
            self.assertIsNone(event_hint(path,self.g,lambda:next(states),lambda:self.f.t))
            self.assertIsNone(event_hint(path,self.g,lambda:dict(self.ch,utc=self.f.t+181),lambda:self.f.t+181))
    def test_registered_name_correlation_does_not_change_original_gate(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'events.jsonl';path.write_text('\n'.join(map(json.dumps,self.f.rows))+'\n')
            gate=dict(self.g,status='REGISTERED_POPULATION_CANDIDATE',checkpoint=self.f.b,candidates=[self.g['candidates'][0]])
            before=copy.deepcopy(gate)
            self.assertIsNotNone(event_hint(path,gate,lambda:self.ch,lambda:self.f.t))
            self.assertEqual(gate,before)
            self.assertIsNone(event_hint(path,dict(gate,candidates=self.g['candidates']),lambda:self.ch,lambda:self.f.t))
            self.assertIsNone(event_hint(path,dict(gate,status='REGISTRY_CONFLICT'),lambda:self.ch,lambda:self.f.t))
    def test_missing_selected_profile_does_not_promote_name(self):
        p=self.profiles();del p[self.f.b]
        r=self.check(combine(self.advice,self.g,self.rows,p,[],self.hint))
        self.assertIsNone(r['file_candidate']);self.assertEqual(r['name_observation'],'NOT_CORROBORATED_BY_FULL_CONTEXT')
    def test_nested_hint_cannot_outlive_event(self):
        multi=combine(self.advice,self.g,self.rows,self.profiles(),[],self.hint)
        advice=dict(self.advice,file_gate=self.g['status'],multifactor=multi,observed_utc=self.f.t,**{k:self.ch[k] for k in ('pid','nonce','loads','observer_cursor')})
        self.assertTrue(publishable_advice(advice,self.g['status'],self.ch,self.f.t))
        newtime=self.hint['event_utc']+181
        self.assertFalse(publishable_advice(dict(advice,observed_utc=newtime),self.g['status'],dict(self.ch,utc=newtime),newtime))
    def test_preferred_order_uses_only_correlated_name(self):
        from eventos_guardado import name_hash
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'events.jsonl';path.write_text('\n'.join(map(json.dumps,self.f.rows))+'\n')
            self.assertEqual(preferred_name(path,lambda:self.ch,lambda:self.f.t),name_hash(self.f.path))
            self.assertIsNone(preferred_name(path,lambda:self.f.ch,lambda:self.f.t))
    def test_historical_profiles_are_context_not_live_proof(self):
        data=json.loads((Path(__file__).resolve().parents[2]/'evidencia/registro_observado_20261202/perfiles_reales.json').read_text())
        profiles=data['profiles'];self.assertEqual(len(profiles),13)
        self.assertTrue(all(not p['playable_modes_verified'] for p in profiles))
        self.assertGreater(len({json.dumps(profile_key(p),ensure_ascii=False) for p in profiles}),1)
    def test_isolated_context_reader(self):
        def runner(args,**kw):
            self.assertEqual(args[2:4],['--child','context']);self.assertLessEqual(kw['timeout'],30)
            Path(args[-1]).write_text('{}');return SimpleNamespace(returncode=0)
        self.assertEqual(BoundedDisk(lambda *a,**k:None,runner=runner).context('a.fm'),{})

if __name__=='__main__':unittest.main()
