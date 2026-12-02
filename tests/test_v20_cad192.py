from pathlib import Path
import json
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cad192_mpc import (
    CAD_ROOT, TARGET_MODEL_ID, load_cad_assets, validate_parameter_document,
    validate_actuator_map, run_synthetic_qa, run_open_loop, run_closed_loop_mpc, summarize_192,
    _slice_inputs,
)


class V20CAD192Tests(unittest.TestCase):
    def setUp(self):
        self.top, self.pcm_model = load_cad_assets(CAD_ROOT)
        self.params = {
            "target_model_id": TARGET_MODEL_ID,
            "C_cell_J_K": [5000.0] * 144,
            "G_cell_pcm_W_K_by_edge": [0.2] * 168,
            "G_cell_cell_air_W_K_by_edge": [0.01] * 204,
            "M_pcm_kg": [1.0] * 24,
            "G_pcm_air_W_K_by_region": [0.05] * 24,
            "cp_pcm_J_kgK": 1000.0,
            "mapping_status": "CAD_mapping_confirmed_in_native_SW",
            "provenance": {
                k: {"source": "synthetic QA only", "status": "literature_candidate", "evidence_id": "QA"}
                for k in ("C_cell_J_K", "G_cell_pcm_W_K_by_edge", "G_cell_cell_air_W_K_by_edge",
                          "M_pcm_kg", "G_pcm_air_W_K_by_region", "cp_pcm_J_kgK")
            },
        }
        self.actuator = {
            "target_model_id": TARGET_MODEL_ID,
            "fan_map": [
                {"rpm": 0, "G_multiplier": 1.0, "power_kW": 0.0},
                {"rpm": 900, "G_multiplier": 1.4, "power_kW": 0.05},
            ],
            "valve_map": [
                {"opening_pct": 50, "region_G_multipliers": [0.8] * 24, "power_kW": 0.005},
                {"opening_pct": 100, "region_G_multipliers": [1.2] * 24, "power_kW": 0.01},
            ],
            "ac_map": [
                {"load_pct": 0, "supply_air_delta_C": 0.0, "power_kW": 0.0},
                {"load_pct": 100, "supply_air_delta_C": -8.0, "power_kW": 0.2},
            ],
            "auxiliary_power_kW": 0.018,
        }

    def make_inputs(self, times):
        heat = pd.DataFrame(
            [(t, cid, 1.0 + 0.1 * np.sin(t / 60.0)) for t in times for cid in self.top["cell_ids"]],
            columns=["time_s", "cell_id", "Q_net_cell_W"],
        )
        air = pd.DataFrame({"time_s": times, "ambient_temperature_C": [30.0 + 0.2 * i for i, _ in enumerate(times)],
                            "fan_state": [0] * len(times)})
        gscale = pd.DataFrame({"time_s": times, **{pid: [1.0] * len(times) for pid in self.top["pcm_ids"]}})
        return heat, air, gscale

    def test_topology_exact_counts(self):
        self.assertEqual(len(self.top["cell_ids"]), 144)
        self.assertEqual(len(self.top["pcm_ids"]), 24)
        self.assertEqual(len(self.top["cp_i"]), 168)
        self.assertEqual(len(self.top["cc_i"]), 204)
        self.assertEqual(len(self.top["inter_pack_gaps"]), 5)

    def test_synthetic_qa_one_step(self):
        report = run_synthetic_qa(CAD_ROOT)
        self.assertEqual(report["state_count"], 192)
        self.assertEqual(report["one_step_closed_loop_integration"], "PASS")
        self.assertLess(report["sparse_jacobian_nnz"], 192 * 192)

    def test_production_gate_rejects_unconfirmed_mapping(self):
        payload = json.loads(json.dumps(self.params))
        payload["mapping_status"] = "NOT_CONFIRMED_IN_NATIVE_SOLIDWORKS"
        with self.assertRaises(ValueError):
            validate_parameter_document(payload, self.top, allow_synthetic_qa=False)

    def test_production_gate_requires_traceable_evidence_id(self):
        payload = json.loads(json.dumps(self.params))
        payload["provenance"]["C_cell_J_K"] = {
            "source": "candidate source", "status": "literature_candidate", "evidence_id": ""
        }
        with self.assertRaises(ValueError):
            validate_parameter_document(payload, self.top, allow_synthetic_qa=False)

    def test_actuator_map_gate_and_monotonicity(self):
        validate_actuator_map(self.actuator, allow_synthetic_qa=True)
        bad = json.loads(json.dumps(self.actuator))
        bad["fan_map"][1]["power_kW"] = -0.1
        with self.assertRaises(ValueError):
            validate_actuator_map(bad, allow_synthetic_qa=True)
        bad = json.loads(json.dumps(self.actuator))
        bad["valve_map"][0]["region_G_multipliers"] = [1.0] * 23
        with self.assertRaises(ValueError):
            validate_actuator_map(bad, allow_synthetic_qa=True)

    def test_input_slicer_preserves_all_samples(self):
        heat, air, gscale = self.make_inputs([0.0, 30.0, 60.0])
        hs, aa, gg = _slice_inputs(heat, air, gscale, self.top, 0.0, 60.0)
        self.assertEqual(sorted(hs.time_s.unique().tolist()), [0.0, 30.0, 60.0])
        self.assertEqual(aa.time_s.tolist(), [0.0, 30.0, 60.0])
        self.assertEqual(gg.time_s.tolist(), [0.0, 30.0, 60.0])
        self.assertEqual(len(hs), 3 * 144)

    def test_open_loop_192_state_prediction(self):
        heat, air, gscale = self.make_inputs([0.0, 30.0, 60.0])
        result = run_open_loop(CAD_ROOT, self.params, heat, air, gscale,
                               T0=30.0, allow_synthetic_qa=True)
        self.assertEqual(len(result), 3)
        self.assertEqual(result.shape[1] >= 192, True)
        self.assertTrue(np.isfinite(result.select_dtypes("number").to_numpy()).all())
        self.assertAlmostEqual(float(result.time_s.iloc[-1]), 60.0, places=6)

    def test_short_closed_loop_mpc(self):
        heat, air, gscale = self.make_inputs([0.0, 30.0, 60.0])
        with tempfile.TemporaryDirectory() as tmp:
            result = run_closed_loop_mpc(
                CAD_ROOT, self.params, heat, air, gscale, self.actuator,
                T0=30.0, target_temp_C=38.0, target_spread_C=3.0,
                control_interval_s=30, prediction_horizon_s=60,
                max_fan_levels=2, max_valve_levels=2, max_ac_levels=2,
                allow_synthetic_qa=True,
            )
            self.assertEqual(len(result), 3)
            self.assertAlmostEqual(float(result.time_s.iloc[-1]), 60.0, places=6)
            self.assertTrue(np.isfinite(result.select_dtypes("number").to_numpy()).all())
            self.assertTrue((result.total_energy_kWh.diff().fillna(0.0) >= -1e-12).all())
            last = result.iloc[-1]
            self.assertAlmostEqual(
                float(last.total_energy_kWh),
                float(last.fan_energy_kWh + last.ac_energy_kWh + last.valve_energy_kWh + last.aux_energy_kWh),
                places=10,
            )
            summary = summarize_192(result, 38.0, 3.0)
            self.assertEqual(summary["控制周期数"], 2)
            self.assertGreaterEqual(summary["系统总能耗_kWh"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
