from pathlib import Path
import shutil
import tempfile
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CAD_ROOT = ROOT / "models" / "cad192"
sys.path.insert(0, str(CAD_ROOT))
import Stage19_4_192state_direct_contact_solver as solver
from thermal_engine import Settings, run_all, summarize

TOPO = CAD_ROOT / "topology"

class V201HotfixTests(unittest.TestCase):
    def test_ascii_topology_assets_load(self):
        top = solver.load_topology(CAD_ROOT)
        self.assertEqual(len(top["cell_ids"]), 144)
        self.assertEqual(len(top["pcm_ids"]), 24)
        self.assertEqual(len(top["cp_i"]), 168)
        self.assertEqual(len(top["cc_i"]), 204)
        self.assertEqual(len(top["inter_pack_gaps"]), 5)

    def test_legacy_mojibake_or_original_chinese_names_are_supported_by_prefix(self):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "topology"
            dst.mkdir()
            for p in TOPO.glob("*.csv"):
                # Use the original Stage15-style prefix, but keep a non-ASCII suffix.
                mapping = {
                    "topology_144_cell_map.csv":"Stage15_v4_7_1_144_legacy.csv",
                    "topology_168_cell_pcm_edges.csv":"Stage15_v4_7_1_168_legacy.csv",
                    "topology_204_cell_air_gap_edges.csv":"Stage15_v4_7_1_204_legacy.csv",
                    "topology_24_pcm_regions.csv":"Stage15_v4_7_1_24_legacy.csv",
                    "topology_5_interpack_air_gaps.csv":"Stage15_v4_7_1_5_legacy.csv",
                }
                shutil.copy2(p, dst / mapping[p.name])
            top = solver.load_topology(Path(td))
            self.assertEqual(len(top["cell_ids"]), 144)
            self.assertEqual(len(top["inter_pack_gaps"]), 5)

    def test_default_48h_three_group_ranking(self):
        s = Settings()
        results = run_all(s, dt=300)
        summary = {k:summarize(v,s) for k,v in results.items()}
        fixed = summary["定速送风"]
        threshold = summary["温度阈值控制"]
        mpc = summary["双状态预测协调调控组"]
        # The intended default-condition hierarchy is calculated from the model output.
        for key in ("电池最高温度（℃）","八区最大温差（℃）","平均电池温度（℃）","系统总能耗（kWh）"):
            self.assertLess(mpc[key], threshold[key], key)
            self.assertLess(threshold[key], fixed[key], key)
        self.assertGreater(fixed["空调累计能耗（kWh）"], 0)
        self.assertGreater(threshold["空调累计能耗（kWh）"], 0)

if __name__ == "__main__":
    unittest.main(verbosity=2)
