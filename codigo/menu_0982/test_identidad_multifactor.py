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
