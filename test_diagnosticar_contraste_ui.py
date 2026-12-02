import copy,json,unittest
from pathlib import Path
from diagnosticar_contraste_ui import build,calendar_candidate,compare_sample,single,audit_runs,FLAGS
ROOT=Path(__file__).parent/'evidencia'
class UIContrast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
        p=ROOT/'contraste_ui_20261202';q=ROOT/'reinicio_real_20261202'
        cls.old=read(q/'estadisticas_girona_2027.json');cls.cur=read(q/'estadisticas_girona_2028.json');cls.ui=read(p/'ui.json');cls.rows=[json.loads(l) for l in (p/'eventos.jsonl').read_text(encoding='utf-8-sig').splitlines()];cls.conf=read(ROOT/'configuracion_ligas_girona.json')
    def report(self):return build(self.old,self.cur,self.ui,self.rows,self.conf)
    def source(self):
        uid=19270227;return tuple(copy.deepcopy(r) for r in (single(self.old['current']['examples'],uid),single(self.cur['history']['examples'],uid,2027),single(self.cur['current']['examples'],uid)))
    def candidate(self,rows):return calendar_candidate(*rows,prior_year=2027,current_year=2028)
    def test_ui_four_records(self):self.assertEqual([x['match'] for x in self.report()['checks']],[True]*4)
    def test_settings(self):
        s=self.report()['settings'];self.assertEqual(len(s),18);self.assertEqual(sum(r['levels'] for r in s if r['sex']=='MALE'),17);self.assertEqual(sum(r['mode']=='PLAYABLE' for r in s),8)
    def test_wrong_depth(self):
        ui=copy.deepcopy(self.ui);ui['settings'][0]['levels']=2
        with self.assertRaises(ValueError):build(self.old,self.cur,ui,self.rows,self.conf)
    def test_duplicate_setting(self):
        ui=copy.deepcopy(self.ui);ui['settings'][1]=ui['settings'][0]
        with self.assertRaises(ValueError):build(self.old,self.cur,ui,self.rows,self.conf)
    def test_wrong_checkpoint(self):
        ui=dict(self.ui,checkpoint_sha='a'*64)
        with self.assertRaises(ValueError):build(self.old,self.cur,ui,self.rows,self.conf)
    def test_calendar_hugo(self):
        d=self.candidate(self.source());self.assertEqual(d['appearances'],46);self.assertEqual(d['combined']['minutes'],4140);self.assertEqual(d['combined']['rating_tenths'],3205);self.assertAlmostEqual(d['average_rating'],6.967391304347826);self.assertFalse(d['period_verified']);self.assertFalse(d['division_verified'])
    def test_calendar_samples(self):
        r=self.report()['flamengo_samples'];self.assertEqual(len(r['rows']),12);self.assertFalse(r['complete_population']);self.assertFalse(r['write_authorized'])
    def test_club_change(self):
        rows=self.source();rows[2]['club_uid']+=1
        with self.assertRaises(ValueError):self.candidate(rows)
    def test_counter_decrease(self):
        rows=self.source();rows[0]['minutes']=9999
        with self.assertRaises(ValueError):self.candidate(rows)
    def test_rating_impossible(self):
        rows=self.source();rows[0]['average_rating']=1
        with self.assertRaises(ValueError):self.candidate(rows)
    def test_rating_not_exact(self):
        rows=self.source();rows[0]['average_rating']=7.07081
        with self.assertRaises(ValueError):self.candidate(rows)
    def test_wrong_year(self):
        rows=self.source();rows[1]['season_year']=2026
        with self.assertRaises(ValueError):self.candidate(rows)
    def test_ambiguous_sample(self):
        a,_,_=self.source()
        with self.assertRaises(ValueError):single([a,a],a['player_uid'])
    def test_trace_counts(self):
        t=self.report()['trace'];self.assertEqual((t['events'],len(t['runs']),t['completed_operations'],t['mirrors']),(49,7,16,10));self.assertEqual(sum(r['blocked'] for r in t['runs']),1)
    def test_trace_restarts(self):
        runs=self.report()['trace']['runs'][-4:];self.assertTrue(all(r['complete'] and r['operations'][0]['known_name_candidate']=='WDP_DIAG_EVENTOS_A2.fm' for r in runs));self.assertTrue(all(o['known_name_candidate'] is None for r in runs for o in r['operations'][1:]))
    def test_trace_alias_ambiguous(self):
        t=audit_runs(self.rows,['WDP_DIAG_EVENTOS_A2.fm','wdp_diag_eventos_a2.fm']);self.assertIsNone(t['runs'][-1]['operations'][0]['known_name_candidate'])
    def test_trace_invalid_flags(self):
        rows=copy.deepcopy(self.rows);rows[1]['game_writes']=1
        with self.assertRaises(ValueError):audit_runs(rows,self.ui['known_names'])
    def test_non_authorizing(self):self.assertTrue(all(self.report()[k]==v for k,v in FLAGS.items()))

class StructuralEvidence(unittest.TestCase):
    def row(self):
        from eventos_guardado import name_hash
        return {'detail':{'status':'RECORD_OBSERVED','count':6,'fields':[{'key':k,'index':i,'value':{'type':'System.String','evidence':e}} for i,(k,e) in enumerate([(1818715758,{'kind':'fm_structural_name_hash','sha256':name_hash('NewSave.fm')}),(1129214285,{'kind':'fm_extension_only'}),(1718052462,{}),(2037395809,{}),(1094201376,{}),(1131498817,{})])]}}
    def test_isolated_structural(self):
        from eventos_guardado import structural_name_hashes,hashes,name_key_hashes,name_hash
        row=self.row();self.assertEqual(structural_name_hashes(row),{name_hash('NewSave.fm')});self.assertEqual(hashes(row),set());self.assertEqual(name_key_hashes(row),set())
    def test_requires_exact_extension(self):
        from eventos_guardado import structural_name_hashes
        row=self.row();row['detail']['fields'][1]['value']['evidence']={};self.assertEqual(structural_name_hashes(row),set())
    def test_requires_exact_schema(self):
        from eventos_guardado import structural_name_hashes
        row=self.row();row['detail']['fields'][2]['key']=99;self.assertEqual(structural_name_hashes(row),set())
    def test_requires_protocol_flag(self):
        from eventos_guardado import parse_operations
        r=self.row();g=[{'kind':'OBSERVER_ATTACHED','detail':{'hooks':4,'name_evidence_version':2}},dict(r,kind='SAVE_REQUEST',seq=2,utc=1),{'kind':'SAVE_COMPLETED_EVENT','seq':3,'utc':2,'detail':{'id':15,'source':'save_handler','value':{}}}]
        self.assertEqual(parse_operations(g)[0][0]['structural_filename_hashes'],[]);g[0]['detail']['structural_name_evidence']=1;op=parse_operations(g)[0][0];self.assertEqual(len(op['structural_filename_hashes']),1);self.assertEqual(op['observed_name_hashes'],[])
if __name__=='__main__':unittest.main()
