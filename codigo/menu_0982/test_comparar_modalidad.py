"""Regression tests for the controlled mode investigation (no FM writes)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import sys
import types
from comparar_modalidad import (compare_rows, classify, byte_candidates, compare,
                                compare_sections, sha, MAX_EXAMPLES, FLAGS)

def rows(value=0):
    return [dict(nation_code=755, sex="MALE", division_label="Bundesliga",
                 raw_values=[0, value], playable_mode="UNKNOWN"),
            dict(nation_code=771, sex="MALE", division_label="Bundesliga",
                 raw_values=[0, 0], playable_mode="UNKNOWN")]

class Comparison(unittest.TestCase):
    def test_equal_rows_never_authorize(self):
        r=compare_rows(rows(), rows(), rows(), 755)
        self.assertFalse(r["target_row_changed"])
        self.assertEqual(r["playable_mode"], "UNKNOWN")

    def test_one_candidate_change(self):
        r=compare_rows(rows(), rows(), rows(1), 755)
        self.assertTrue(r["target_row_changed"])
        self.assertEqual(r["changes"][0]["nation_code"], 755)

    def test_other_country_changed(self):
        with self.assertRaises(ValueError):
            compare_rows(rows(), rows(), rows(1), 771)

    def test_controls_different(self):
        with self.assertRaises(ValueError):
            compare_rows(rows(), rows(1), rows(1), 755)

    def test_depth_and_keys(self):
        c=rows()
        c[0]["division_label"]="Other"
        with self.assertRaises(ValueError):
            compare_rows(rows(), rows(), c, 755)
        with self.assertRaises(ValueError):
            compare_rows(rows(), rows(), rows()[:1], 755)

    def test_duplicate_and_claimed_mode(self):
        for c in (rows()+rows(), [dict(x, playable_mode="PLAYABLE") for x in rows()]):
            with self.assertRaises(ValueError):
                compare_rows(rows(), rows(), c, 755)

    def test_classes(self):
        self.assertEqual(classify("a","a","b"),"CONTROL_STABLE_VARIANT_CHANGED")
        self.assertEqual(classify("a","a","a"),"IDENTICAL")
        self.assertEqual(classify("a","b","a"),"CONTROL_VARIES_VARIANT_MATCHES_ONE")
        self.assertEqual(classify("a","b","c"),"CONTROL_AND_VARIANT_VARY")
        self.assertEqual(classify(None,"a","a"),"SECTION_MISSING")

    def test_offset_candidates(self):
        r=byte_candidates(b"abc", b"axc", b"aby")
        self.assertEqual((r["stable_changed"],r["control_changed"],r["offsets"]),(1,1,[2]))
        self.assertEqual(byte_candidates(b"a",b"a",b"aa")["status"],"LENGTH_DIFFERS_NO_ALIGNMENT")
        r=byte_candidates(b"a"*100,b"a"*100,b"b"*100)
        self.assertEqual(len(r["offsets"]),MAX_EXAMPLES)
        self.assertTrue(r["offsets_truncated"])

    def test_real_archived_summary_still_ambiguous(self):
        path=Path(__file__).resolve().parents[2]/"evidencia"/"configuracion_ligas_girona.json"
        data=json.loads(path.read_text(encoding="utf-8-sig"))
        self.assertEqual(len(data),2)
        a,b=data.values()
        self.assertEqual(a,b)
        by={r["nation_code"]:r for r in a if r["sex"]=="MALE"}
        self.assertEqual(by[755]["raw_values"],by[771]["raw_values"])
        self.assertEqual(by[755]["playable_mode"],"UNKNOWN")

    def test_full_report_and_mutation_guard(self):
        with tempfile.TemporaryDirectory() as d:
            paths=[Path(d)/str(i) for i in range(3)]
            for i,p in enumerate(paths):p.write_bytes(bytes([i]))
            captures=[dict(path=p,sha=sha(p),rows=rows(i==2),context=("FM27","build","db","2026-07-01",0),
                           reader="0.14.10", warnings={}) for i,p in enumerate(paths)]
            with patch("comparar_modalidad.read_metadata",side_effect=captures), patch(
                    "comparar_modalidad.compare_sections",return_value=[]) as section:
                r=compare(paths,755)
                section.assert_called_once()
                self.assertEqual(r["status"],"CANDIDATES_ONLY")
                for k,v in FLAGS.items():self.assertIs(r[k],v)
            paths[1].write_bytes(b"changed")
            with patch("comparar_modalidad.read_metadata",side_effect=captures), patch(
                    "comparar_modalidad.compare_sections",return_value=[]):
                with self.assertRaisesRegex(ValueError,"cambio durante"):
                    compare(paths,755)

    def test_reject_duplicate_and_context(self):
        c=dict(path=Path("x"),sha="same",context=(1,),rows=rows())
        with patch("comparar_modalidad.read_metadata",return_value=c):
            with self.assertRaisesRegex(ValueError,"distintos"):compare(["a","b","c"],755)
        cs=[dict(c,sha=str(i),context=(i,)) for i in range(3)]
        with patch("comparar_modalidad.read_metadata",side_effect=cs):
            with self.assertRaisesRegex(ValueError,"Fecha"):compare(["a","b","c"],755)

    def test_section_budget_and_missing(self):
        from types import SimpleNamespace as N
        fake=types.ModuleType("fmsave._container")
        fake.read_section=Mock(side_effect=lambda i,n: i.raw[n])
        indexes=[]
        for i in range(3):
            raw={"save_game_summary":b"a" if i<2 else b"b","other":b"x"}
            entries={k:N(decompressed_size=len(v),compressed_size=len(v)) for k,v in raw.items()}
            entries["huge"]=N(decompressed_size=9*1024**2,compressed_size=1)
            if i==0:entries["only_a"]=N(decompressed_size=1,compressed_size=1)
            indexes.append(N(raw=raw,sections=entries))
        with patch.dict(sys.modules,{"fmsave._container":fake}), patch(
                "comparar_modalidad.compressed_hash",return_value="mock"):
            out={r["section"]:r for r in compare_sections([{"index":i} for i in indexes])}
        self.assertEqual(out["save_game_summary"]["decompressed_class"],"CONTROL_STABLE_VARIANT_CHANGED")
        self.assertEqual(out["huge"]["decompressed_status"],"NOT_READ")
        self.assertEqual(out["only_a"]["compressed_class"],"SECTION_MISSING")
        self.assertEqual(fake.read_section.call_count,6)

if __name__=="__main__":unittest.main()
