import copy
import unittest
from continuidad_oficial import combine_stints, preview_participation
from motor_oficial import MODE, FIELDS, KINDS


def counts(n=0,minutes=None,rating=70):
    return dict(starts=n,substitute_appearances=0,minutes=90*n if minutes is None else minutes,
                rated_appearances=n,goals=n//3,assists=n//4,rating_tenths=n*rating)


def parts(n=0,minutes=None,rating=70):
    return dict(league=counts(n,minutes,rating),cup=counts(),continental=counts())


def stint(a,b,c,n=0,rating=70,**kw):
    return dict(uid=1,start=a,end=b,club_uid=c,source_id=f'{a}/{c}',by_kind=parts(n,rating=rating),
                identity_verified=True,period_verified=True,coverage_verified=True,write_authorized=False)|kw


def player(n=0,minutes=None,pa=160,ca=130):
    p=parts(n,minutes)
    return dict(uid=1,season=2028,pa=pa,ca=ca,by_kind=p,
                combined={k:sum(t[k] for t in p.values()) for k in FIELDS},
                statistics_mode=MODE,write_authorized=False)


def available(season=2028,**kw):
    return dict(uid=1,season=season,identity_verified=True,window_verified=True,coverage_verified=True,
                eligible_scope_verified=True,all_teams_covered=True,available_full_period=True,
                injury_status_known=True,major_injury=False,extra_official_minutes=0,
                extra_official_appearances=0,total_official_minutes=0)|kw


class ContinuidadOficial(unittest.TestCase):
    def setUp(self):
        self.a='2027-06-20';self.b='2028-01-15';self.c='2028-06-20'
        self.x=stint(self.a,self.b,10,20,71);self.y=stint(self.b,self.c,20,22,73)
    def merge(self,*s):return combine_stints(1,self.a,self.c,s)
    def test_transfer_sums_and_rating(self):
        old=copy.deepcopy([self.x,self.y]); r=self.merge(self.y,self.x)
        self.assertEqual(r['appearances'],42);self.assertEqual(r['combined']['minutes'],3780)
        self.assertAlmostEqual(r['average_rating'],(20*7.1+22*7.3)/42)
        self.assertEqual(r['clubs'],[10,20]);self.assertFalse(r['write_authorized']);self.assertFalse(r['period_verified'])
        self.assertEqual(old,[self.x,self.y])
    def test_loan_return(self):
        b='2028-03-01';r=self.merge(self.x,stint(self.b,b,20,10),stint(b,self.c,10,12))
        self.assertEqual(r['clubs'],[10,20]);self.assertEqual(r['appearances'],42)
    def test_duplicate_source(self):
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):self.merge(self.x,dict(self.y,source_id=self.x['source_id']))
    def test_overlap(self):
        with self.assertRaisesRegex(ValueError,'GAP_OR_OVERLAP'):self.merge(self.x,dict(self.y,start='2028-01-14'))
    def test_gap(self):
        with self.assertRaisesRegex(ValueError,'GAP_OR_OVERLAP'):self.merge(self.x,dict(self.y,start='2028-01-16'))
    def test_missing_tail(self):
        with self.assertRaisesRegex(ValueError,'GAP_OR_OVERLAP'):self.merge(self.x)
    def test_mixed_uid(self):
        for uid in (2,True):
            with self.subTest(uid=uid), self.assertRaisesRegex(ValueError,'IDENTITY'):self.merge(self.x,dict(self.y,uid=uid))
    def test_unverified(self):
        with self.assertRaisesRegex(ValueError,'UNVERIFIED'):self.merge(self.x,dict(self.y,period_verified=False))
    def test_unattached_explicit(self):
        r=self.merge(self.x,stint(self.b,self.c,0));self.assertEqual(r['appearances'],20)
    def test_unattached_nonzero(self):
        with self.assertRaisesRegex(ValueError,'UNATTACHED'):self.merge(self.x,dict(self.y,club_uid=0))
    def test_friendlies_excluded(self):
        p=dict(self.y['by_kind'],non_competitive=counts(10))
        with self.assertRaisesRegex(ValueError,'BUCKETS'):self.merge(self.x,dict(self.y,by_kind=p))
    def test_low_minutes_unknown(self):
        r=preview_participation(player(5));self.assertEqual(r['status'],'HELD_LOW_PARTICIPATION_UNVERIFIED');self.assertNotIn('new_pa',r)
    def test_low_minutes_preview(self):
        r=preview_participation(player(5),available());self.assertEqual(r['delta_pa'],-1);self.assertEqual(r['new_ca'],130);self.assertFalse(r['write_authorized'])
    def test_zero_preview(self):
        r=preview_participation(player(),available());self.assertEqual(r['delta_pa'],-2);self.assertTrue(r['zero_participation'])
    def test_zero_without_evidence(self):
        self.assertNotIn('new_pa',preview_participation(player()))
    def test_injury_and_missing_youth(self):
        for kw in [dict(major_injury=True),dict(injury_status_known=False),dict(all_teams_covered=False),dict(available_full_period=False),dict(window_verified=False)]:
            with self.subTest(kw=kw):self.assertNotIn('new_pa',preview_participation(player(),available(**kw)))
    def test_youth_minutes_protect(self):
        r=preview_participation(player(),available(extra_official_minutes=1200,extra_official_appearances=20));self.assertEqual(r['status'],'NOT_LOW_MINUTES_ALL_TEAMS')
    def test_no_penalty_missing_ratings_if_minutes_sufficient(self):
        self.assertEqual(preview_participation(player(5,900),available())['status'],'NOT_LOW_MINUTES')
    def test_streak_and_cap(self):
        r=preview_participation(player(),available(),[available(2027-i) for i in range(8)]);self.assertEqual((r['delta_pa'],r['streak']),(-6,5))
    def test_gap_in_history(self):
        self.assertEqual(preview_participation(player(),available(),[available(2026)])['delta_pa'],-2)
    def test_floor_ca(self):
        r=preview_participation(player(pa=131),available());self.assertEqual((r['new_pa'],r['new_ca']), (130,130))
    def test_mixed_counter(self):
        p=player();p['combined']['minutes']=1
        with self.assertRaises(ValueError):preview_participation(p,available())

if __name__=='__main__':unittest.main()
