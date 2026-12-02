import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import diagnosticar_poblacion_historica as d

class HistoricalPopulation(unittest.TestCase):
    def test_exact(self):
        a={1:{'uid':1,'name':'A','currentAbility':12}}
        self.assertEqual(d.compare_rows(a,a)['fields'],{})
        self.assertEqual(d.compare_rows(a,a)['changed_players'],0)

    def test_field_difference_and_missing_value(self):
        a={1:{'uid':1,'name':'A','clubUid':None},2:{'uid':2}}
        b={1:{'uid':1,'name':'B'},3:{'uid':3}}
        r=d.compare_rows(a,b)
        self.assertEqual(r['fields'],{'name':1,'clubUid':1})
        self.assertEqual(r['changed_players'],1)
        self.assertEqual((r['missing_uids'],r['added_uids']),(1,1))
        self.assertEqual(r['example_uids']['name'],[1])

    def test_bounded_examples_and_ability_difference(self):
        a={u:{'uid':u,'potentialAbility':100} for u in range(1,11)}
        b={u:{'uid':u,'potentialAbility':101} for u in a}
        r=d.compare_rows(a,b)
        self.assertEqual(r['fields'],{'potentialAbility':10})
        self.assertEqual(r['example_uids']['potentialAbility'],list(range(1,6)))

    def test_no_reference_blocks(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'No se conserva'):
                d.reference_plan(Path(tmp))

    def test_wrong_plan_hash_blocks_before_validation(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp);(path/'plan.json').write_text('{"plan_sha":"wrong"}',encoding='utf-8')
            with patch.object(d,'checked_plan',side_effect=AssertionError('unexpected')):
                with self.assertRaisesRegex(ValueError,'Huella del plan'):
                    d.reference_plan(path)

if __name__=='__main__':unittest.main()
