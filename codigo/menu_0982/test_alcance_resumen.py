import struct
import unittest
from alcance_resumen import BUILD, HEADER, parse_summary


def text(value):
    data = value.encode("utf-8")
    return struct.pack("<I", len(data)) + data


def sample(fields="755,MALE,0,0,796,FEMALE,0,0", build=BUILD):
    return HEADER + text(fields) + text(build) + struct.pack("<I", 2) + text("Bundesliga") + text("Liga F")


class ScopeSummary(unittest.TestCase):
    def test_equal_values_leave_both_modes_unknown(self):
        rows = parse_summary(sample())
        self.assertEqual([r["sex"] for r in rows], ["MALE", "FEMALE"])
        self.assertEqual([r["playable_mode"] for r in rows], ["UNKNOWN", "UNKNOWN"])
        self.assertEqual(rows[1]["division_label"], "Liga F")

    def test_reject_incomplete_or_unknown(self):
        for data in (sample()[:-1], sample(build="other"), sample()[1:],
                     sample("755,MALE,0,0"), sample("755,MALE,0,0,755,MALE,1,1"),
                     sample("755,OTHER,0,0,796,MALE,0,0")):
            with self.subTest(data=data), self.assertRaises(ValueError):
                parse_summary(data)

class WaitingScope(unittest.TestCase):
    def test_summary_cannot_enable_preview(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import Mock, patch
        from wdp_menu_adapter import Worker

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for effect in (None, ValueError("invalid summary")):
                with self.subTest(effect=effect), patch(
                    "wdp_menu_adapter.registered_path", return_value=root / "current.fm"
                ), patch("wdp_menu_adapter.choose_baseline", return_value=("base", root / "base.fm")), patch(
                    "alcance_resumen.read_summary", return_value=parse_summary(sample()), side_effect=effect
                ), patch("wdp_menu_adapter.subprocess.run") as engine:
                    state = Worker(root)(None, root, Mock(), None, {"checkpoint": "new", "count": 1, "career": "00000000-0000-4000-8000-000000000001"})
                    self.assertEqual(state["status"], "WAITING_MANUAL_SCOPE")
                    self.assertFalse(state["write_authorized"])
                    self.assertIn("league_settings_error" if effect else "league_settings", state)
                    engine.assert_not_called()
