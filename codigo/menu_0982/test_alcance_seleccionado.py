import unittest
from alcance_seleccionado import selected_male_settings, classify_group, inventory, POLICY

ROWS = [dict(nation_code=755, sex='MALE', division_label='Bundesliga', playable_mode='UNKNOWN'),
        dict(nation_code=796, sex='FEMALE', division_label='Liga F', playable_mode='UNKNOWN')]


def club(nation=755, gender='MEN', slot=0):
    return dict(nation=nation, gender=gender, slot=slot, name='test')


class SelectedScope(unittest.TestCase):
    def test_mode_never_filters(self):
        for mode in ('UNKNOWN', 'PLAYABLE', 'VIEW_ONLY'):
            with self.subTest(mode=mode):
                result = selected_male_settings([dict(ROWS[0], playable_mode=mode), ROWS[1]])
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0]['policy'], POLICY)
                self.assertEqual(result[0]['playable_mode'], 'UNKNOWN')

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            selected_male_settings(ROWS + ROWS)

    def test_invalid_gender_rejected(self):
        with self.assertRaises(ValueError):
            selected_male_settings([dict(ROWS[0], sex='OTHER')])

    def test_groups(self):
        for c, expected in [(club(), 'CANDIDATE_DIVISION_UNVERIFIED'),
                            (club(gender='WOMEN'), 'EXCLUDED_FEMALE'),
                            (club(gender=None), 'HOLD_UNKNOWN_OR_MIXED_GENDER'),
                            (club(nation=796), 'EXCLUDED_UNSELECTED_NATION'),
                            (club(nation=None), 'HOLD_UNKNOWN_OR_MIXED_NATION'),
                            (club(slot=1), 'HOLD_NON_PRIMARY_TEAM_SLOT')]:
            with self.subTest(c=c):
                self.assertEqual(classify_group({1, 2}, {1:[c],2:[c]}, {755})[0], expected)

    def test_ambiguous_team(self):
        self.assertEqual(classify_group({1,2}, {1:[club(),club()],2:[club()]}, {755})[0], 'HOLD_AMBIGUOUS_TEAM')
        self.assertEqual(classify_group({1,2}, {1:[club()]}, {755})[0], 'HOLD_AMBIGUOUS_TEAM')

    def test_mixed_nations(self):
        self.assertEqual(classify_group({1,2}, {1:[club()],2:[club(nation=796)]}, {755,796})[0], 'HOLD_UNKNOWN_OR_MIXED_NATION')

    def test_mixed_gender(self):
        self.assertEqual(classify_group({1,2}, {1:[club()],2:[club(gender='WOMEN')]}, {755})[0], 'HOLD_UNKNOWN_OR_MIXED_GENDER')

    def test_inventory_never_authorizes(self):
        teams = {i:[club()] for i in range(4)}
        fs = [dict(comp=1, season=2027, home=0, away=i, played=True) for i in (1,2,3)]
        for tables, status in [([], 'HOLD_TABLE_NOT_EXACT'), ([dict(comp=1,teams=[0,1,2,3])], 'CANDIDATE_DIVISION_UNVERIFIED')]:
            r = inventory(ROWS, teams, fs, tables)
            self.assertEqual(r['groups'][0]['status'], status)
            self.assertFalse(r['groups'][0]['division_verified'])
            self.assertFalse(r['write_authorized'])
            self.assertFalse(r['automatic_division_detection'])
            self.assertEqual(r['game_writes'], 0)


class RealEvidence(unittest.TestCase):
    def test_controlled_saves_have_equal_male_selection(self):
        import json
        from pathlib import Path
        evidence = Path(__file__).resolve().parents[2] / 'evidencia'
        original = json.loads((evidence/'modalidad_resultado.json').read_text(encoding='utf-8-sig'))
        settings = []
        for suffix, capture in zip('ABC', original['captures']):
            data = json.loads((evidence/f'alcance_seleccionado_WDP_MODO_{suffix}.json').read_text(encoding='utf-8'))
            self.assertEqual(data['checkpoint'], capture['sha'])
            settings.append(data['selected_male_settings'])
            self.assertEqual(data['female_settings_excluded'], 1)
            self.assertFalse(data['write_authorized'])
            self.assertEqual(data['game_writes'], 0)
            austria = [g for g in data['groups'] if g['competition'] == 293 and g['season'] == 2026]
            self.assertEqual(len(austria), 1)
            self.assertEqual((austria[0]['nation_code'], austria[0]['teams'], austria[0]['fixtures']), (755,12,132))
        self.assertEqual(settings[0], settings[1])
        self.assertEqual(settings[1], settings[2])

    def test_girona_scope_and_unknown_depth(self):
        import json
        from pathlib import Path
        data = json.loads((Path(__file__).resolve().parents[2]/'evidencia/alcance_seleccionado_WDP_ORIGEN_0976_2026120.json').read_text(encoding='utf-8'))
        self.assertEqual(len(data['selected_male_settings']), 13)
        self.assertEqual(data['female_settings_excluded'], 5)
        self.assertEqual(data['counts']['EXCLUDED_FEMALE'], 49)
        self.assertFalse(data['automatic_division_detection'])
        self.assertTrue(all(not g['division_verified'] and not g['write_authorized'] for g in data['groups']))
