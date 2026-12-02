import copy,json,unittest
from pathlib import Path
from previsualizar_rendimiento_oficial import bind,run
ROOT=Path(__file__).parent/'evidencia'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
class RealOfficialMotor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base=ROOT/'motor_oficial_20261202';stats=ROOT/'oficiales_20261202'
        cls.old=load(base/'jugadores_2027.json');cls.cur=load(base/'jugadores_2028.json');cls.a=load(stats/'clubes_2027.json');cls.b=load(stats/'clubes_2028.json');cls.report=load(stats/'resultado.json');cls.cal=load(ROOT/'fases_periodos_20261202/Girona_2028.json')
    def test_real_join_and_replay(self):
        r=run(self.old,self.cur,self.a,self.b,self.cal,[(814087,51),(158,293),(322,124)])
        self.assertEqual(r,load(ROOT/'motor_oficial_20261202/resultado.json'))
        self.assertEqual((r['statistical_candidates'],len(r['bound_rows']),r['preview']['eligible'],r['preview']['evaluated']),(58,58,46,0))
        self.assertFalse(r['write_authorized']);self.assertEqual(r['game_writes'],0)
    def test_real_divisions_replay(self):
        base=ROOT/'motor_oficial_20261202/divisiones'
        r=run(*(load(base/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats')),self.cal,load(base/'selection.json'))
        self.assertEqual(r,load(base/'resultado.json'))
        self.assertEqual((r['statistical_candidates'],len(r['bound_rows']),r['preview']['eligible'],r['preview']['evaluated']),(502,500,395,230))
        self.assertEqual(r['preview']['summary']['delta_pa']['distribution'],{'up':13,'same':217,'down':0})
        self.assertEqual(sum(p['official_appearances']>38 for p in r['preview']['rows']),105)
        self.assertTrue(all(p['new_ca']==p['ca_before'] and not p['write_authorized'] for p in r['preview']['rows']))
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
