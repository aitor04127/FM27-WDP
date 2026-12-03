import copy,json,math,unittest
from unittest.mock import patch
from pathlib import Path
from previsualizar_rendimiento_oficial import bind,run
ROOT=Path(__file__).parent/'evidencia'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
class RealOfficialMotor(unittest.TestCase):
    def assert_replay(self,actual,expected,path=()):
        # Only the unrounded diagnostic residual uses platform-dependent exp/sums.
        # Every other field, including integer PA/CA decisions, stays exact.
        if len(path)==4 and path[:2]==('preview','rows') and type(path[2]) is int and path[3]=='residual':
            self.assertIs(type(actual),float,msg=str(path));self.assertIs(type(expected),float,msg=str(path))
            self.assertTrue(math.isfinite(actual) and math.isfinite(expected) and math.isclose(actual,expected,rel_tol=0,abs_tol=1e-12),msg=f'{path}: {actual!r} != {expected!r}')
        elif isinstance(expected,dict):
            self.assertIs(type(actual),dict,msg=str(path));self.assertEqual(actual.keys(),expected.keys(),msg=str(path))
            for k in expected:self.assert_replay(actual[k],expected[k],path+(k,))
        elif isinstance(expected,list):
            self.assertIs(type(actual),list,msg=str(path));self.assertEqual(len(actual),len(expected),msg=str(path))
            for i,(a,b) in enumerate(zip(actual,expected)):self.assert_replay(a,b,path+(i,))
        else:
            self.assertIs(type(actual),type(expected),msg=str(path));self.assertEqual(actual,expected,msg=str(path))

    @classmethod
    def setUpClass(cls):
        base=ROOT/'motor_oficial_20261202';stats=ROOT/'oficiales_20261202'
        cls.old=load(base/'jugadores_2027.json');cls.cur=load(base/'jugadores_2028.json');cls.a=load(stats/'clubes_2027.json');cls.b=load(stats/'clubes_2028.json');cls.report=load(stats/'resultado.json');cls.cal=load(ROOT/'fases_periodos_20261202/Girona_2028.json')
    def test_real_join_and_replay(self):
        r=run(self.old,self.cur,self.a,self.b,self.cal,[(814087,51),(158,293),(322,124)])
        self.assert_replay(r,load(ROOT/'motor_oficial_20261202/resultado.json'))
        self.assertEqual((r['statistical_candidates'],len(r['bound_rows']),r['preview']['eligible'],r['preview']['evaluated']),(58,58,46,0))
        self.assertFalse(r['write_authorized']);self.assertEqual(r['game_writes'],0)
    def test_real_divisions_replay(self):
        base=ROOT/'motor_oficial_20261202/divisiones'
        r=run(*(load(base/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats')),self.cal,load(base/'selection.json'))
        self.assert_replay(r,load(base/'resultado.json'))
        self.assertEqual((r['statistical_candidates'],len(r['bound_rows']),r['preview']['eligible'],r['preview']['evaluated']),(502,500,395,230))
        self.assertEqual(r['preview']['summary']['delta_pa']['distribution'],{'up':13,'same':217,'down':0})
        self.assertEqual(sum(p['official_appearances']>38 for p in r['preview']['rows']),105)
        self.assertTrue(all(p['new_ca']==p['ca_before'] and not p['write_authorized'] for p in r['preview']['rows']))
    def test_replay_roundoff_only(self):
        base=ROOT/'motor_oficial_20261202/divisiones'
        expected=load(base/'resultado.json')
        exp=math.exp
        # Emulate a one-ULP variation in the platform's exponential function.
        with patch('motor_inteligencia.math.exp',side_effect=lambda x:math.nextafter(exp(x),math.inf)):
            actual=run(*(load(base/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats')),self.cal,load(base/'selection.json'))
        self.assertNotEqual(actual,expected)
        self.assert_replay(actual,expected)
    def test_replay_rejects_non_roundoff_and_changed_decisions(self):
        expected={'preview':{'rows':[{'residual':0.125,'new_pa':140,'new_ca':120,'write_authorized':False,'official_rating':7.1}]}}
        for field,value in [('residual',0.125+1e-9),('residual',float('nan')),('residual',float('inf')),('residual','0.125'),('new_pa',141),('new_ca',121),('write_authorized',True),('official_rating',7.1+1e-13)]:
            with self.subTest(field=field,value=value):
                actual=copy.deepcopy(expected);actual['preview']['rows'][0][field]=value
                with self.assertRaises(AssertionError):self.assert_replay(actual,expected)
        actual=copy.deepcopy(expected);actual['preview']['rows'].append(actual['preview']['rows'][0])
        with self.assertRaises(AssertionError):self.assert_replay(actual,expected)
    def test_wrong_checkpoint(self):
        with self.assertRaisesRegex(ValueError,'CHECKPOINT'):bind(self.report,dict(self.old,sha='wrong'),self.cur,self.a,self.b)
    def test_reader_id_not_native_uid(self):
        rows,_=bind(self.report,self.old,self.cur,self.a,self.b);r=next(x for x in rows if x['name']=='Luka Sučić')
        self.assertEqual((r['uid'],r['ca'],r['start_ca'],r['pa']),(16254093,157,149,164))
    def test_wrong_player(self):
        cur=copy.deepcopy(self.cur);cur['players'][0]['uid']+=1
        rows,held=bind(self.report,self.old,cur,self.a,self.b);self.assertEqual(len(rows),57);self.assertEqual(held,{'PLAYER_IDENTITY_MISMATCH':1})
    def test_missing_native_uid(self):
        old,cur=copy.deepcopy(self.old),copy.deepcopy(self.cur);old['players'][0]['uid']=None;cur['players'][0]['uid']=None
        rows,held=bind(self.report,old,cur,self.a,self.b);self.assertEqual(len(rows),57);self.assertEqual(held,{'MISSING_NATIVE_UID':1})
    def test_team_mismatch(self):
        cur=copy.deepcopy(self.cur);cur['players'][0]['team']+=1
        rows,held=bind(self.report,self.old,cur,self.a,self.b);self.assertEqual(len(rows),57);self.assertEqual(held,{'TEAM_MISMATCH':1})
    def test_ambiguous_reader(self):
        cur=copy.deepcopy(self.cur);cur['players'].append(cur['players'][0]);rows,held=bind(self.report,self.old,cur,self.a,self.b);self.assertEqual(len(rows),57);self.assertEqual(held,{'MISSING_OR_AMBIGUOUS_PLAYER':1})
if __name__=='__main__':unittest.main()
