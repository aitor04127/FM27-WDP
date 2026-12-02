import copy, unittest
from motor_oficial import MODE, FIELDS, project, preview
from motor_comparativo import valid

def counts(n=0,rating=70,goals=0,assists=0):
    return dict(starts=n,substitute_appearances=0,minutes=90*n,rated_appearances=n,goals=goals,assists=assists,rating_tenths=n*rating)
def row(uid=1,rating=70,ca=130,pa=160,**kw):
    parts=dict(league=counts(30,rating,2,2),cup=counts(10,rating,1,1),continental=counts(12,rating,2,2))
    return dict(uid=uid,competition=51,ca=ca,pa=pa,start_ca=ca,start_pa=pa,age=23,age_start=22,position='MC',season=2028,statistics_mode=MODE,write_authorized=False,by_kind=parts,combined={k:sum(t[k] for t in parts.values()) for k in FIELDS},**kw)
class OfficialMotor(unittest.TestCase):
    def test_zero_competition_is_valid_and_sentinels_are_rejected(self):
        self.assertEqual(project(dict(row(),competition=0))['competition'],0)
        for ref in (-1,65535,4294967295,False):
            with self.assertRaisesRegex(ValueError,'INVALID_IDENTITY'):
                project(dict(row(),competition=ref))

    def test_no_league_limit(self):
        p=project(row());self.assertEqual(p['league_matches'],52);self.assertNotIn('fixture_count',p)
        self.assertFalse(valid(dict(p,fixture_count=38)))
    def test_recompute_weighted_rating(self):
        r=row();r['by_kind']['cup']['rating_tenths']=900;r['combined']['rating_tenths']+=200
        self.assertAlmostEqual(project(r)['league_rating'],3840/520)
    def test_use_rated_not_appearances(self):
        r=row();r['by_kind']['league']['substitute_appearances']=7;r['combined']['substitute_appearances']=7
        self.assertEqual(project(r)['league_matches'],52)
    def test_duplicate_uid(self):
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):preview([row(),row()])
    def test_no_mixed_contract(self):
        for k in ('league_matches','fixture_count','prior_comparable','medical','advanced'):
            with self.subTest(k=k):
                self.assertEqual(preview([row(**{k:1})])['held'],{'MIXED_STATISTICAL_CONTRACT':1})
    def test_unauthorized_input(self):
        self.assertEqual(preview([dict(row(),write_authorized=True)])['held'],{'INVALID_OFFICIAL_CONTRACT':1})
    def test_total_mismatch(self):
        r=row();r['combined']['goals']+=1;self.assertEqual(preview([r])['held'],{'OFFICIAL_TOTAL_MISMATCH':1})
    def test_exclude_friendlies(self):
        r=row();r['by_kind']['non_competitive']=counts(10);self.assertEqual(preview([r])['held'],{'INVALID_OFFICIAL_BUCKETS':1})
    def test_invalid_rated(self):
        r=row();r['by_kind']['cup']['rated_appearances']=11;self.assertEqual(preview([r])['held'],{'INVALID_OFFICIAL_COUNTERS':1})
    def test_invalid_abilities(self):self.assertEqual(preview([row(ca=160,pa=150)])['held'],{'INVALID_ABILITIES':1})
    def test_insufficient_sample(self):
        r=row();r['by_kind']=dict(league=counts(8),cup=counts(),continental=counts());r['combined']=counts(8)
        self.assertEqual(preview([r])['held'],{'INSUFFICIENT_OFFICIAL_SAMPLE':1})
    def test_peers_not_mixed_divisions(self):
        rows=[dict(row(i),competition=51 if i<30 else 124) for i in range(1,51)]
        self.assertEqual(preview(rows)['held'],{'INSUFFICIENT_DIVISION_PEERS':50})
    def test_peers_not_mixed_positions(self):
        rows=[dict(row(i),position='GK' if i==1 else 'MC') for i in range(1,42)]
        self.assertEqual(preview(rows)['held'],{'INSUFFICIENT_COMPARABLE_PEERS':1})
    def test_full_preview(self):
        rows=[row(i,80 if i==1 else 68) for i in range(1,42)];original=copy.deepcopy(rows);r=preview(rows);self.assertEqual(r['evaluated'],41)
        p=r['rows'][0];self.assertGreater(p['delta_pa'],0);self.assertEqual(p['new_ca'],130);self.assertEqual(p['delta_ca'],0);self.assertEqual(p['official_appearances'],52);self.assertFalse(p['write_authorized']);self.assertFalse(r['write_authorized']);self.assertEqual(original,rows)
        self.assertFalse(any('league_matches' in p for p in r['rows']))
    def test_negative_held_and_elite_cap(self):
        rows=[row(i,60 if i==1 else 85 if i==2 else 70,pa=190 if i==2 else 160) for i in range(1,42)];r=preview(rows)
        self.assertEqual(r['rows'][0]['delta_pa'],0);self.assertLessEqual(r['rows'][1]['delta_pa'],1)
    def test_boolean_counts(self):
        r=row();r['by_kind']['cup']['goals']=True;self.assertEqual(preview([r])['held'],{'INVALID_OFFICIAL_COUNTERS':1})
    def test_invalid_window_not_promoted(self):
        p=project(row(identity_verified=True,competition_confirmed=True,season_closed=True));self.assertFalse(p['identity_verified']);self.assertFalse(p['competition_confirmed']);self.assertFalse(p['season_closed'])
if __name__=='__main__':unittest.main()
