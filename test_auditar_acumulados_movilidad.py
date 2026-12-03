import copy
import unittest
from auditar_acumulados_movilidad import audit, bucket, window_candidate, profile_calendar, CATALOG
from auditar_partidos_fechados import BASE, CALENDAR, PREVIEW, MAPPING, load
from test_diagnosticar_oficiales import row


class MoverBuckets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old,cls.cur,cls.os,cls.cs=(load(BASE/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats'))
        cls.cal=load(CALENDAR);cls.preview=load(PREVIEW);cls.sel=cls.preview['seleccion'];cls.catalog=load(CATALOG);cls.mapping=load(MAPPING)
        cls.result=audit(cls.old,cls.cur,cls.os,cls.cs,cls.cal,cls.sel,catalog=cls.catalog,mapping=cls.mapping,preview=cls.preview)

    def test_real_archived(self):
        r=self.result
        self.assertEqual((r['movers'],r['movers_with_buckets'],r['reader_id_changes'],r['club_team_groups']),(456,446,1,959))
        self.assertEqual(r['archive_bucket_states'],{'BUCKET_CANDIDATE_ONLY':292,'UNRESOLVED_ARCHIVE_REFERENCE':12,'DUPLICATE_CATEGORY':2})
        self.assertEqual(r['club_window_states'],{'MISSING_OR_INVALID_ACTIVE_BUCKET':585,'CLUB_OUTSIDE_SELECTED_CALENDAR':323,'CLUB_WINDOW_COUNTERS_CANDIDATE_ONLY':49,'ZERO_COUNTERS_NOT_INACTIVITY_PROOF':2})
        self.assertEqual(r['movers_with_multiple_candidate_clubs'],11)
        self.assertEqual(r['movers_with_positive_window_candidate'],38)
        self.assertEqual(r['calendar_origins'],{'DECLARED_SELECTION':356,'NO_CALENDAR':323,'EXACT_ARCHIVED_TABLE_PROFILE':47,'EXACT_ARCHIVED_PROFILE_NO_DB_ID':233})
        self.assertEqual(r['annual_stints_verified'],0)
        self.assertTrue(all(x['annual_total'] is None and not x['write_authorized'] for x in r['rows']))
        self.assertFalse(r['complete_annual_coverage']);self.assertEqual(r['game_writes'],0)

    def test_catalog_extension_without_id(self):
        from diagnosticar_ventana_liga import plan_calendar
        with self.assertRaises(ValueError):plan_calendar(self.cal,6026)
        plan=profile_calendar(self.cal,6026)
        self.assertEqual(plan['identity_scope'],'EXACT_ARCHIVED_TABLE_PROFILE_ONLY')
        self.assertEqual(plan['seasons'],[2027]);self.assertFalse(plan['period_verified'])
        bad=copy.deepcopy(self.cal)
        next(g for g in bad['groups'] if g['competition']==6026 and g['season']==2027)['played_on_end']=1
        self.assertIsNone(profile_calendar(bad,6026))

    def test_wrong_catalog_pair(self):
        bad=dict(self.catalog,extraction=dict(self.catalog['extraction'],baseline='wrong'))
        with self.assertRaisesRegex(ValueError,'CATALOG_BASELINE'):
            audit(self.old,self.cur,self.os,self.cs,self.cal,self.sel,catalog=bad,mapping=self.mapping,preview=self.preview)

    def test_no_catalog_does_not_expand_selection(self):
        r=audit(self.old,self.cur,self.os,self.cs,self.cal,self.sel)
        self.assertEqual(r['calendar_origins'],{'DECLARED_SELECTION':356,'NO_CALENDAR':603})
        self.assertEqual(r['movers_with_positive_window_candidate'],16)
        self.assertEqual(r['movers_with_multiple_candidate_clubs'],0)

    def test_checkpoint_and_write_gate(self):
        for change in (dict(sha='wrong'),dict(write_authorized=True),dict(game_writes=1)):
            with self.assertRaisesRegex(ValueError,'CHECKPOINT'):
                audit(self.old,self.cur,self.os,dict(self.cs,**change),self.cal,self.sel)

    def test_missing_not_zero(self):
        self.assertIsNone(bucket([],True)['by_kind'])
        self.assertEqual(bucket([row('league')],True)['status'],'OVERALL_MISMATCH_OR_MISSING')
        self.assertEqual(bucket([row('overall',0)],True)['combined']['minutes'],0)

    def test_duplicate_and_sentinel_archive(self):
        a=row('league',season_year=2027,competition_reference=51)
        self.assertEqual(bucket([a,a],False)['status'],'DUPLICATE_CATEGORY')
        self.assertEqual(bucket([dict(a,competition_reference=65535)],False)['status'],'UNRESOLVED_ARCHIVE_REFERENCE')

    def test_rollover(self):
        a=bucket([row('league',2),row('overall',2)],True)
        b=bucket([row('league',3),row('overall',3)],True)
        h=bucket([row('league',5,season_year=2027,competition_reference=51)],False)
        plan=dict(mode='ROLLOVER_BUCKET_CANDIDATE',seasons=[2027,2028],reference=51)
        self.assertEqual(window_candidate(a,b,[(2027,51,h)],plan)['combined']['minutes'],540)
        with self.assertRaisesRegex(ValueError,'INVALID_TOTALS'):window_candidate(b,a,[(2027,51,bucket([row('league',1,season_year=2027,competition_reference=51)],False))],plan)
        with self.assertRaisesRegex(ValueError,'MISSING_OR_INVALID'):window_candidate(bucket([],True),b,[(2027,51,h)],plan)

    def test_complete_overlap(self):
        a=bucket([row('overall',0)],True);b=bucket([row('league'),row('overall')],True)
        h=bucket([row('league',season_year=2027,competition_reference=51)],False)
        plan=dict(mode='COMPLETE_SEASON_BUCKET_CANDIDATE',seasons=[2027],reference=51)
        with self.assertRaisesRegex(ValueError,'OVERLAP'):window_candidate(a,b,[(2027,51,h)],plan)
        with self.assertRaisesRegex(ValueError,'OTHER_ARCHIVE'):window_candidate(a,a,[(2027,52,h)],plan)
        self.assertEqual(window_candidate(a,a,[(2027,51,h)],plan)['combined']['minutes'],180)

    def test_reader_local_binding(self):
        # The real example with changed reader ID must not be joined by reader number.
        changed=[x for x in self.result['rows'] if x['reader_id_changed']]
        self.assertEqual(len(changed),1)
        uid=changed[0]['uid'];a=next(x for x in self.old['players'] if x['uid']==uid);b=next(x for x in self.cur['players'] if x['uid']==uid)
        self.assertNotEqual(a['reader'],b['reader'])
        self.assertEqual((changed[0]['old_team'],changed[0]['current_team']),(a['team'],b['team']))

    def test_synthetic_two_clubs_not_combined(self):
        p=dict(uid=1,reader=10,birth='2000-01-01',name='Sample',team=3)
        q=dict(p,reader=20,team=4)
        old=dict(self.old,players=[p]);cur=dict(self.cur,players=[q]);c=self.sel[0][0];d=self.sel[1][0]
        def rows(reader):
            return [dict(row(kind,n),player_uid=reader,club_uid=club,team_id=t) for club,t in ((c,3),(d,4)) for kind,n in (('league',2),('overall',2))]
        os=dict(self.os,current=rows(10),history=[]);cs=dict(self.cs,current=rows(20),history=[])
        r=audit(old,cur,os,cs,self.cal,self.sel)
        self.assertEqual(r['movers'],1);self.assertEqual(len(r['rows'][0]['clubs']),2)
        self.assertIsNone(r['rows'][0]['annual_total']);self.assertEqual(r['annual_stints_verified'],0)
        self.assertTrue(all(x['before']['combined']['minutes']==180 and x['after']['combined']['minutes']==180 for x in r['rows'][0]['clubs']))

if __name__=='__main__':unittest.main()
