# -*- coding: utf-8 -*-
"""Stage15 v4.7.1 192-state CAD predictor and receding-horizon MPC.

This module keeps the original 8-zone demonstration model separate from the
144-cell / 24-PCM target-CAD model. Synthetic data is accepted only by explicit
software QA calls; the Streamlit UI always uses production gates.
"""
from __future__ import annotations

import json
import sys
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

TARGET_MODEL_ID = "280Ah_144cell_6pack_WT-CPCM_v1"
APPROVED_SOURCE_TYPES = {"measured", "manufacturer", "calibrated", "validated_simulation", "engineering_calculation", "literature_candidate"}
REJECTED_SOURCE_TOKENS = ("synthetic", "mock", "dummy", "test", "合成", "虚构", "测试数据")

CAD_ROOT = Path(__file__).resolve().parent / "models" / "cad192"
if str(CAD_ROOT) not in sys.path:
    sys.path.insert(0, str(CAD_ROOT))

import Stage19_4_192state_direct_contact_solver as solver
import reference_Stage13_v4_1_solver as pcm


def _fail(message: str) -> None:
    raise ValueError(message)


def load_cad_assets(root: str | Path = CAD_ROOT) -> tuple[dict, dict]:
    root = Path(root)
    topology = solver.load_topology(root)
    config = json.loads((root / "reference_Stage13_v4_1_config.json").read_text(encoding="utf-8"))
    return topology, config["pcm_model"]


def validate_parameter_document(payload: dict, topology: dict, allow_synthetic_qa: bool = False) -> dict:
    """Validate target identity, physical arrays, provenance, and CAD mapping."""
    solver.validate_parameters(payload, topology)
    if payload.get("target_model_id", TARGET_MODEL_ID) != TARGET_MODEL_ID:
        _fail("参数文件target_model_id与目标280Ah电池柜不一致")
    if payload.get("mapping_status") != "CAD_mapping_confirmed_in_native_SW" and not allow_synthetic_qa:
        _fail("原生SolidWorks中的A/B与SG方向映射尚未确认，正式预测被拦截")
    required = (
        "C_cell_J_K", "G_cell_pcm_W_K_by_edge", "G_cell_cell_air_W_K_by_edge",
        "M_pcm_kg", "G_pcm_air_W_K_by_region", "cp_pcm_J_kgK"
    )
    provenance = payload.get("provenance", {})
    candidate_groups = []
    for key in required:
        rec = provenance.get(key, {})
        if allow_synthetic_qa:
            continue
        for field in ("source", "status", "evidence_id"):
            if not str(rec.get(field, "")).strip():
                _fail(f"参数{key}缺少provenance.{field}")
        if rec["status"] not in {"measured", "manufacturer", "calibrated", "literature_candidate"}:
            _fail(f"参数{key}来源状态不接受：{rec['status']}")
        source = str(rec["source"]).lower()
        if any(token in source for token in REJECTED_SOURCE_TOKENS):
            _fail(f"参数{key}来源标记为合成/测试数据，不能用于正式预测")
        if rec["status"] == "literature_candidate":
            candidate_groups.append(key)
    return {
        "target_model_id": TARGET_MODEL_ID,
        "cell_states": 144,
        "pcm_enthalpy_states": 24,
        "pcm_tmax_states": 24,
        "total_states": 192,
        "candidate_parameter_groups": candidate_groups,
        "mapping_confirmed": payload.get("mapping_status") == "CAD_mapping_confirmed_in_native_SW",
    }


def _validate_series_metadata(df: pd.DataFrame, name: str, allow_synthetic_qa: bool = False) -> None:
    if allow_synthetic_qa:
        return
    required = {"dataset_id", "source_type", "target_model_id"}
    missing = required - set(df.columns)
    if missing:
        _fail(f"{name}缺少来源追溯字段：{sorted(missing)}")
    if df.dataset_id.isna().any() or not df.dataset_id.astype(str).str.strip().all():
        _fail(f"{name}.dataset_id存在空值")
    if not (df.target_model_id.astype(str) == TARGET_MODEL_ID).all():
        _fail(f"{name}target_model_id与目标柜不一致")
    sources = df.source_type.astype(str).str.lower()
    if not sources.isin(APPROVED_SOURCE_TYPES).all():
        _fail(f"{name}.source_type必须为可追溯的实测/厂家/标定/验证仿真/工程计算/文献候选来源")
    if sources.str.contains("synthetic|mock|dummy|test|合成|虚构|测试数据", regex=True).any():
        _fail(f"{name}含合成/测试数据来源，不能用于正式预测")


def validate_input_frames(heat: pd.DataFrame, air: pd.DataFrame, gair: pd.DataFrame,
                          topology: dict, allow_synthetic_qa: bool = False) -> tuple[float, float]:
    _validate_series_metadata(heat, "逐芯热源", allow_synthetic_qa)
    _validate_series_metadata(air, "空气边界", allow_synthetic_qa)
    _validate_series_metadata(gair, "PCM空气换热输入", allow_synthetic_qa)
    for frame, name in ((heat, "逐芯热源"), (air, "空气边界"), (gair, "PCM空气换热输入")):
        ts = pd.to_numeric(frame.time_s, errors="coerce").to_numpy(float)
        if not np.isfinite(ts).all():
            _fail(f"{name}time_s含非有限值")
        frame["time_s"] = ts
    heat["Q_net_cell_W"] = pd.to_numeric(heat.Q_net_cell_W, errors="coerce")
    if not np.isfinite(heat.Q_net_cell_W.to_numpy(float)).all():
        _fail("逐芯净热源Q_net_cell_W含非有限值")
    air["ambient_temperature_C"] = pd.to_numeric(air.ambient_temperature_C, errors="coerce")
    if not np.isfinite(air.ambient_temperature_C.to_numpy(float)).all():
        _fail("空气边界ambient_temperature_C含非有限值")
    fan_state = pd.to_numeric(air.fan_state, errors="coerce").to_numpy(float)
    if not np.isfinite(fan_state).all() or not set(np.unique(fan_state)).issubset({0.0, 1.0}):
        _fail("空气边界fan_state只能为0/1")
    region_columns = list(topology["pcm_ids"])
    for col in region_columns:
        gair[col] = pd.to_numeric(gair[col], errors="coerce")
    gvals = gair[region_columns].to_numpy(float)
    if not np.isfinite(gvals).all() or (gvals <= 0).any():
        _fail("24区PCM空气换热输入必须为有限正数")
    # np.interp requires ascending, unique time axes. Sorting is deterministic;
    # duplicate timestamps in single-valued boundary tables are rejected.
    for frame, name in ((air, "空气边界"), (gair, "PCM空气换热输入")):
        if frame.time_s.duplicated().any():
            _fail(f"{name}存在重复时间戳")
        frame.sort_values("time_s", inplace=True, ignore_index=True)
    heat.sort_values(["time_s", "cell_id"], inplace=True, ignore_index=True)
    return solver.validate_inputs(heat, air, gair, topology)


def validate_actuator_map(payload: dict, allow_synthetic_qa: bool = False) -> dict:
    if payload.get("target_model_id") != TARGET_MODEL_ID:
        _fail("执行器映射target_model_id与目标CAD模型不一致")
    for name in ("fan_map", "valve_map", "ac_map"):
        if not isinstance(payload.get(name), list) or len(payload[name]) < 2:
            _fail(f"{name}至少需要两个标定点")
    fan = pd.DataFrame(payload["fan_map"])
    valve = pd.DataFrame(payload["valve_map"])
    ac = pd.DataFrame(payload["ac_map"])
    specs = [
        (fan, {"rpm", "G_multiplier", "power_kW"}, "fan_map"),
        (valve, {"opening_pct", "region_G_multipliers", "power_kW"}, "valve_map"),
        (ac, {"load_pct", "supply_air_delta_C", "power_kW"}, "ac_map"),
    ]
    for frame, cols, name in specs:
        missing = cols - set(frame.columns)
        if missing:
            _fail(f"{name}缺少字段：{sorted(missing)}")
    for frame, key, low, high, name in [
        (fan, "rpm", 0, 10000, "fan_map"),
        (valve, "opening_pct", 0, 100, "valve_map"),
        (ac, "load_pct", 0, 100, "ac_map"),
    ]:
        x = pd.to_numeric(frame[key], errors="coerce").to_numpy(float)
        if not np.isfinite(x).all() or (x < low).any() or (x > high).any() or len(np.unique(x)) != len(x):
            _fail(f"{name}.{key}必须为范围内唯一有限数值")
        if np.any(np.diff(x) <= 0):
            _fail(f"{name}.{key}必须严格递增")
    fan_g = pd.to_numeric(fan.G_multiplier, errors="coerce").to_numpy(float)
    fan_p = pd.to_numeric(fan.power_kW, errors="coerce").to_numpy(float)
    if not np.isfinite(fan_g).all() or (fan_g <= 0).any() or not np.isfinite(fan_p).all() or (fan_p < 0).any():
        _fail("风机换热倍率和功率必须为有限非负数，换热倍率必须为正")
    if float(fan.rpm.iloc[0]) != 0.0 or abs(float(fan_g[0]) - 1.0) > 1e-8 or abs(float(fan_p[0])) > 1e-8:
        _fail("风机映射必须以0 rpm、1.0自然对流倍率、0 kW作为基准点")
    if (np.diff(fan_g) < -1e-9).any() or (np.diff(fan_p) < -1e-9).any():
        _fail("风机换热倍率与功率应随转速不下降")
    valve_p = pd.to_numeric(valve.power_kW, errors="coerce").to_numpy(float)
    if not np.isfinite(valve_p).all() or (valve_p < 0).any() or (np.diff(valve_p) < -1e-9).any():
        _fail("风阀辅助功率必须有限非负，并随开度档位不下降")
    for row in valve.itertuples(index=False):
        mult = np.asarray(row.region_G_multipliers, dtype=float).reshape(-1)
        if len(mult) != 24 or not np.isfinite(mult).all() or (mult <= 0).any():
            _fail("每个风阀标定点必须提供24个有限正数区域换热倍率")
    ac_drop = pd.to_numeric(ac.supply_air_delta_C, errors="coerce").to_numpy(float)
    ac_p = pd.to_numeric(ac.power_kW, errors="coerce").to_numpy(float)
    if not np.isfinite(ac_drop).all() or (ac_drop > 1e-9).any() or not np.isfinite(ac_p).all() or (ac_p < 0).any():
        _fail("空调送风温降应为非正数，功率必须为有限非负数")
    if float(ac.load_pct.iloc[0]) != 0.0 or abs(float(ac_drop[0])) > 1e-8 or abs(float(ac_p[0])) > 1e-8:
        _fail("空调映射必须以0%负荷、0℃送风温降、0 kW作为基准点")
    if (np.diff(ac_drop) > 1e-9).any() or (np.diff(ac_p) < -1e-9).any():
        _fail("空调送风温降/输入功率曲线单调性检查未通过")
    try:
        auxiliary_kw = float(payload.get("auxiliary_power_kW"))
    except (TypeError, ValueError):
        _fail("执行器映射必须提供auxiliary_power_kW辅助设备功率")
    if not np.isfinite(auxiliary_kw) or auxiliary_kw < 0:
        _fail("auxiliary_power_kW必须为有限非负数")
    if not allow_synthetic_qa:
        prov = payload.get("provenance", {})
        for name in ("fan_map", "valve_map", "ac_map", "auxiliary_power"):
            rec = prov.get(name, {})
            for field in ("source", "status", "evidence_id"):
                if not str(rec.get(field, "")).strip():
                    _fail(f"{name}缺少来源证据字段{field}")
            if rec["status"] not in {"measured", "manufacturer", "calibrated"}:
                _fail(f"{name}来源状态必须为measured/manufacturer/calibrated")
            if any(token in str(rec["source"]).lower() for token in REJECTED_SOURCE_TOKENS):
                _fail(f"{name}来源被标记为合成/测试数据")
    return {"fan_points": len(fan), "valve_points": len(valve), "ac_points": len(ac),
            "auxiliary_power_kW": auxiliary_kw}


def _interp(x: float, xs, ys) -> float:
    return float(np.interp(float(x), np.asarray(xs, float), np.asarray(ys, float)))


def _select_levels(values, max_levels: int):
    values = np.asarray(values, dtype=float)
    if len(values) <= max_levels:
        return values.tolist()
    indices = np.unique(np.round(np.linspace(0, len(values) - 1, max_levels)).astype(int))
    return values[indices].tolist()


def _union_times(dfs: list[pd.DataFrame], t0: float, t1: float) -> np.ndarray:
    values = [float(t0), float(t1)]
    for df in dfs:
        ts = pd.to_numeric(df.time_s, errors="coerce").to_numpy(float)
        values.extend(ts[(ts > t0 + 1e-9) & (ts < t1 - 1e-9)].tolist())
    return np.asarray(sorted(set(values)), dtype=float)


def _slice_inputs(heat, air, gair, topology, t0, t1):
    times = _union_times([heat, air, gair], t0, t1)
    heat_rows = []
    groups = {str(cid): g.sort_values("time_s") for cid, g in heat.groupby(heat.cell_id.astype(str))}
    for tt in times:
        for cid in topology["cell_ids"]:
            g = groups[str(cid)]
            q = _interp(tt, g.time_s.to_numpy(float), pd.to_numeric(g.Q_net_cell_W).to_numpy(float))
            heat_rows.append((float(tt), str(cid), q))
    heat_out = pd.DataFrame(heat_rows, columns=["time_s", "cell_id", "Q_net_cell_W"])
    air_out = pd.DataFrame({
        "time_s": times,
        "ambient_temperature_C": np.interp(times, air.time_s.to_numpy(float), air.ambient_temperature_C.to_numpy(float)),
        "fan_state": np.interp(times, air.time_s.to_numpy(float), air.fan_state.to_numpy(float)),
    })
    gair_out = pd.DataFrame({"time_s": times})
    for pid in topology["pcm_ids"]:
        gair_out[pid] = np.interp(times, gair.time_s.to_numpy(float), pd.to_numeric(gair[pid]).to_numpy(float))
    return heat_out, air_out, gair_out


def _build_action_inputs(heat, air, gscale, topology, params, actuator_map, action):
    rpm, valve_pct, ac_pct = action
    fan = pd.DataFrame(actuator_map["fan_map"])
    valve = pd.DataFrame(actuator_map["valve_map"])
    ac = pd.DataFrame(actuator_map["ac_map"])
    fan_mult = _interp(rpm, fan.rpm, fan.G_multiplier)
    fan_kw = _interp(rpm, fan.rpm, fan.power_kW)
    valve_x = pd.to_numeric(valve.opening_pct).to_numpy(float)
    valve_matrix = np.vstack([np.asarray(v, dtype=float) for v in valve.region_G_multipliers])
    valve_mult = np.array([np.interp(valve_pct, valve_x, valve_matrix[:, j]) for j in range(24)])
    valve_kw = _interp(valve_pct, valve.opening_pct, valve.power_kW)
    ac_drop = _interp(ac_pct, ac.load_pct, ac.supply_air_delta_C)
    ac_kw = _interp(ac_pct, ac.load_pct, ac.power_kW)
    times = _union_times([heat, air, gscale], float(heat.time_s.min()), float(heat.time_s.max()))
    _, air_slice, scale_slice = _slice_inputs(heat, air, gscale, topology, times[0], times[-1])
    air_slice["ambient_temperature_C"] = air_slice.ambient_temperature_C - ac_drop
    air_slice["fan_state"] = 1.0 if rpm > 0 else 0.0
    base_G = np.asarray(params["G_pcm_air_W_K_by_region"], dtype=float)
    g_eff = pd.DataFrame({"time_s": scale_slice.time_s})
    for j, pid in enumerate(topology["pcm_ids"]):
        g_eff[pid] = base_G[j] * scale_slice[pid].to_numpy(float) * fan_mult * valve_mult[j]
    power = {"fan_power_kW": fan_kw, "valve_power_kW": valve_kw,
             "ac_power_kW": ac_kw, "fan_G_multiplier": fan_mult,
             "ac_supply_air_delta_C": ac_drop}
    return air_slice, g_eff, power


def _initial_state(params: dict, pcm_model: dict, T0: float) -> np.ndarray:
    mass = np.asarray(params["M_pcm_kg"], dtype=float)
    cp = float(params["cp_pcm_J_kgK"])
    H0 = np.array([mass[j] * pcm.wt_cpcm_specific_enthalpy_J_kg(T0, T0, cp, pcm_model) for j in range(24)])
    return np.concatenate([np.full(144, float(T0)), H0, np.full(24, float(T0))])


def _integrate(topology, params, pcm_model, heat, air, gair, y0, t0, t1,
               rtol=1e-4, atol=1e-6):
    if t1 <= t0:
        return np.asarray(y0, dtype=float).copy()
    rhs = solver.make_rhs(topology, params, heat, air, gair, pcm_model)
    sol = solve_ivp(
        rhs, (float(t0), float(t1)), np.asarray(y0, dtype=float),
        method="BDF", t_eval=[float(t1)], rtol=rtol, atol=atol,
        jac_sparsity=build_jac_sparsity(topology),
        max_step=max(1.0, min(300.0, (float(t1) - float(t0)) / 2.0)),
    )
    if not sol.success or sol.y.shape[1] != 1 or not np.isfinite(sol.y).all():
        _fail(f"192状态BDF积分失败：{sol.message}")
    return sol.y[:, -1]


def build_jac_sparsity(topology):
    """Sparse dependency structure of 144 cell T + 24 H + 24 Tmax ODE."""
    from scipy.sparse import lil_matrix, csr_matrix
    pattern = lil_matrix((192, 192), dtype=bool)
    for i in range(192):
        pattern[i, i] = True
    for ci, pj in zip(topology["cp_i"], topology["cp_j"]):
        c, h, tm = int(ci), 144 + int(pj), 168 + int(pj)
        pattern[c, h] = True; pattern[c, tm] = True
        pattern[h, c] = True; pattern[h, tm] = True
        pattern[tm, c] = True; pattern[tm, h] = True
    for i, j in zip(topology["cc_i"], topology["cc_j"]):
        i, j = int(i), int(j)
        pattern[i, j] = True; pattern[j, i] = True
    return csr_matrix(pattern)


def _state_columns(topology):
    return ([f"T_{cid}_C" for cid in topology["cell_ids"]]
            + [f"H_{pid}_J" for pid in topology["pcm_ids"]]
            + [f"Tmax_{pid}_C" for pid in topology["pcm_ids"]])


def _state_row(y, topology, params, pcm_model, time_s):
    tc = np.asarray(y[:144], dtype=float)
    H = np.asarray(y[144:168], dtype=float)
    Tmax = np.asarray(y[168:192], dtype=float)
    masses = np.asarray(params["M_pcm_kg"], dtype=float)
    cp = float(params["cp_pcm_J_kgK"])
    pcm_t = np.array([
        pcm.wt_cpcm_temperature_from_enthalpy(H[j], masses[j], max(Tmax[j], 0.0), cp, pcm_model)
        for j in range(24)
    ])
    row = {"time_s": float(time_s), "time_h": float(time_s) / 3600.0,
           "Tmax_C": float(tc.max()), "Tmin_C": float(tc.min()),
           "Tmean_C": float(tc.mean()), "dTmax_C": float(tc.max() - tc.min()),
           "PCM_Tmean_C": float(pcm_t.mean()), "PCM_Tmax_C": float(pcm_t.max()),
           "PCM_Tmin_C": float(pcm_t.min()), "PCM_H_total_MJ": float(H.sum()) / 1e6,
           "PCM_Tmax_history_C": float(Tmax.max())}
    row.update({f"T_{cid}_C": float(tc[i]) for i, cid in enumerate(topology["cell_ids"])})
    row.update({f"H_{pid}_J": float(H[i]) for i, pid in enumerate(topology["pcm_ids"])})
    row.update({f"Tmax_{pid}_C": float(Tmax[i]) for i, pid in enumerate(topology["pcm_ids"])})
    row.update({f"TP_{pid}_C": float(pcm_t[i]) for i, pid in enumerate(topology["pcm_ids"])})
    return row


def _validate_common(root, params, heat, air, gair, allow_synthetic_qa=False,
                     allow_stage2_stage3_proxy=False):
    topology, pcm_model = load_cad_assets(root)
    gate = validate_parameter_document(params, topology, allow_synthetic_qa=allow_synthetic_qa)
    t0, t1 = validate_input_frames(heat, air, gair, topology, allow_synthetic_qa=allow_synthetic_qa)
    if not allow_synthetic_qa:
        if pcm_model.get("allow_stage2_stage3_temperature_window_proxy") is not True and not allow_stage2_stage3_proxy:
            _fail("WT-CPCM Stage II/III Tmax温度窗口代理尚未明确批准；请完成材料动力学验证或在界面勾选探索性授权")
        if allow_stage2_stage3_proxy:
            pcm_model = dict(pcm_model)
            pcm_model["allow_stage2_stage3_temperature_window_proxy"] = True
    return topology, pcm_model, gate, t0, t1


def run_open_loop(root, params, heat, air, gair_scale, T0=30.0,
                  rtol=1e-4, atol=1e-6, allow_synthetic_qa=False,
                  allow_stage2_stage3_proxy=False):
    """Run 192-state open-loop prediction; G-air CSV is a dimensionless scale of parameter baseline."""
    topology, pcm_model, gate, t0, t1 = _validate_common(
        root, params, heat, air, gair_scale, allow_synthetic_qa=allow_synthetic_qa,
        allow_stage2_stage3_proxy=allow_stage2_stage3_proxy)
    heat_s, air_s, scale_s = _slice_inputs(heat, air, gair_scale, topology, t0, t1)
    base_G = np.asarray(params["G_pcm_air_W_K_by_region"], dtype=float)
    gair_s = pd.DataFrame({"time_s": scale_s.time_s})
    for j, pid in enumerate(topology["pcm_ids"]):
        gair_s[pid] = base_G[j] * scale_s[pid].to_numpy(float)
    y0 = _initial_state(params, pcm_model, T0)
    rhs = solver.make_rhs(topology, params, heat_s, air_s, gair_s, pcm_model)
    times = np.sort(np.unique(heat_s.time_s.to_numpy(float)))
    sol = solve_ivp(rhs, (t0, t1), y0, method="BDF", t_eval=times,
                    rtol=rtol, atol=atol, jac_sparsity=build_jac_sparsity(topology),
                    max_step=min(300.0, max(1.0, (t1 - t0) / 2.0)))
    if not sol.success or not np.isfinite(sol.y).all():
        _fail(f"192状态开环预测失败：{sol.message}")
    frame = pd.DataFrame([_state_row(sol.y[:, i], topology, params, pcm_model, sol.t[i])
                          for i in range(sol.y.shape[1])])
    frame.attrs["parameter_gate"] = gate
    frame.attrs["model_mode"] = "192-state open-loop"
    return frame


def run_closed_loop_mpc(root, params, heat, air, gair_scale, actuator_map,
                        T0=30.0, target_temp_C=38.0, target_spread_C=3.0,
                        control_interval_s=1800, prediction_horizon_s=3600,
                        max_fan_levels=2, max_valve_levels=2, max_ac_levels=2,
                        w_temp=120.0, w_mean=25.0, w_spread=100.0, w_energy=2.0,
                        rtol=1e-4, atol=1e-6, allow_synthetic_qa=False,
                        allow_stage2_stage3_proxy=False):
    """Receding-horizon 192-state MPC; controls fan, valve, and AC together."""
    topology, pcm_model, gate, t0, tend = _validate_common(
        root, params, heat, air, gair_scale, allow_synthetic_qa=allow_synthetic_qa,
        allow_stage2_stage3_proxy=allow_stage2_stage3_proxy)
    actuator_gate = validate_actuator_map(actuator_map, allow_synthetic_qa=allow_synthetic_qa)
    # In closed-loop mode the uploaded G-air series is a dimensionless scale (1.0=baseline).
    for pid in topology["pcm_ids"]:
        vals = pd.to_numeric(gair_scale[pid], errors="coerce").to_numpy(float)
        if not np.isfinite(vals).all() or (vals <= 0).any():
            _fail(f"PCM换热倍率{pid}必须为有限正数")
    if control_interval_s <= 0 or prediction_horizon_s < control_interval_s:
        _fail("预测时域必须大于等于正的控制周期")
    if not 0 < target_temp_C < 100 or not 0 < target_spread_C < 30:
        _fail("温度或温差目标超出有效范围")

    fan_df = pd.DataFrame(actuator_map["fan_map"])
    valve_df = pd.DataFrame(actuator_map["valve_map"])
    ac_df = pd.DataFrame(actuator_map["ac_map"])
    fan_levels = _select_levels(fan_df.rpm.to_numpy(float), max_fan_levels)
    valve_levels = _select_levels(valve_df.opening_pct.to_numpy(float), max_valve_levels)
    ac_levels = _select_levels(ac_df.load_pct.to_numpy(float), max_ac_levels)
    actions = list(product(fan_levels, valve_levels, ac_levels))
    if len(actions) > 64:
        _fail("候选动作超过64组，请减少执行器档位数")

    y = _initial_state(params, pcm_model, T0)
    initial_row = _state_row(y, topology, params, pcm_model, t0)
    initial_row.update({"fan_rpm": 0.0, "valve_pct": 0.0, "ac_load_pct": 0.0,
                        "fan_power_kW": 0.0, "ac_power_kW": 0.0, "valve_power_kW": 0.0,
                        "aux_power_kW": float(actuator_map.get("auxiliary_power_kW", 0.0)),
                        "fan_energy_kWh": 0.0, "ac_energy_kWh": 0.0, "valve_energy_kWh": 0.0,
                        "aux_energy_kWh": 0.0, "total_energy_kWh": 0.0,
                        "predicted_Tmax_C": initial_row["Tmax_C"],
                        "predicted_dTmax_C": initial_row["dTmax_C"], "objective": 0.0,
                        "candidate_count": 0})
    rows = [initial_row]
    cumulative = {"fan": 0.0, "ac": 0.0, "valve": 0.0, "aux": 0.0}
    last_action = (float(fan_levels[0]), float(valve_levels[0]), float(ac_levels[0]))
    t = float(t0)
    step_count = 0
    while t < tend - 1e-8:
        step_count += 1
        if step_count > 1000:
            _fail("MPC控制步数超过1000，请增大控制周期")
        t_next = min(t + float(control_interval_s), tend)
        t_forecast = min(t + float(prediction_horizon_s), tend)
        heat_fore, _, _ = _slice_inputs(heat, air, gair_scale, topology, t, t_forecast)
        scored = []
        for action in actions:
            air_c, gair_c, power = _build_action_inputs(
                heat, air, gair_scale, topology, params, actuator_map, action)
            # Crop candidate boundary data to the forecast window while preserving all samples.
            _, air_c, gair_c = _slice_inputs(heat_fore, air_c, gair_c, topology, t, t_forecast)
            yhat = _integrate(topology, params, pcm_model, heat_fore, air_c, gair_c,
                              y, t, t_forecast, rtol, atol)
            tc = yhat[:144]
            tmax, tmin, tmean = float(tc.max()), float(tc.min()), float(tc.mean())
            spread = tmax - tmin
            horizon_h = (t_forecast - t) / 3600.0
            auxiliary_kw = float(actuator_map["auxiliary_power_kW"])
            energy_kwh = (power["fan_power_kW"] + power["ac_power_kW"] + power["valve_power_kW"] + auxiliary_kw) * horizon_h
            temp_penalty = max(0.0, tmax - (target_temp_C - 0.3)) ** 2
            mean_penalty = max(0.0, tmean - (target_temp_C - 1.5)) ** 2
            spread_penalty = max(0.0, spread - max(0.5, target_spread_C - 0.2)) ** 2
            switch_penalty = (abs(action[0] - last_action[0]) / max(1.0, max(fan_levels))
                              + abs(action[1] - last_action[1]) / 100.0
                              + abs(action[2] - last_action[2]) / 100.0)
            objective = (w_temp * temp_penalty + w_mean * mean_penalty
                         + w_spread * spread_penalty + w_energy * energy_kwh
                         + 0.05 * switch_penalty)
            scored.append((objective, action, (tmax, tmin, tmean, spread), power))
        scored.sort(key=lambda x: x[0])
        best_obj, best_action, pred_metrics, _ = scored[0]

        # Execute the selected action over the next control interval.
        air_a, gair_a, power = _build_action_inputs(
            heat, air, gair_scale, topology, params, actuator_map, best_action)
        heat_actual, air_actual, gair_actual = _slice_inputs(
            heat, air_a, gair_a, topology, t, t_next)
        y = _integrate(topology, params, pcm_model, heat_actual, air_actual, gair_actual,
                       y, t, t_next, rtol, atol)
        dt_h = (t_next - t) / 3600.0
        cumulative["fan"] += power["fan_power_kW"] * dt_h
        cumulative["ac"] += power["ac_power_kW"] * dt_h
        cumulative["valve"] += power["valve_power_kW"] * dt_h
        cumulative["aux"] += float(actuator_map["auxiliary_power_kW"]) * dt_h
        row = _state_row(y, topology, params, pcm_model, t_next)
        row.update({
            "fan_rpm": float(best_action[0]), "valve_pct": float(best_action[1]),
            "ac_load_pct": float(best_action[2]),
            "fan_power_kW": power["fan_power_kW"], "ac_power_kW": power["ac_power_kW"],
            "valve_power_kW": power["valve_power_kW"],
            "aux_power_kW": float(actuator_map["auxiliary_power_kW"]),
            "fan_energy_kWh": cumulative["fan"], "ac_energy_kWh": cumulative["ac"],
            "valve_energy_kWh": cumulative["valve"], "aux_energy_kWh": cumulative["aux"],
            "total_energy_kWh": sum(cumulative.values()),
            "predicted_Tmax_C": pred_metrics[0], "predicted_dTmax_C": pred_metrics[3],
            "objective": float(best_obj), "candidate_count": len(actions),
        })
        rows.append(row)
        t = t_next
        last_action = tuple(map(float, best_action))
    result = pd.DataFrame(rows)
    result.attrs["parameter_gate"] = gate
    result.attrs["actuator_gate"] = actuator_gate
    result.attrs["model_mode"] = "192-state receding-horizon MPC"
    return result


def summarize_192(result: pd.DataFrame, target_temp_C=38.0, target_spread_C=3.0) -> dict:
    if result.empty:
        return {}
    times = result.time_h.to_numpy(float)
    tmax = result.Tmax_C.to_numpy(float)
    spread = result.dTmax_C.to_numpy(float)
    mean = result.Tmean_C.to_numpy(float)
    duration = float(times[-1] - times[0])
    mean_temp = float(np.sum((mean[1:] + mean[:-1]) * np.diff(times) * 0.5) / duration) if duration > 0 else float(mean[-1])
    def time_above(values, threshold):
        total = 0.0
        for i in range(len(times) - 1):
            dt = times[i + 1] - times[i]
            a, b = values[i] - threshold, values[i + 1] - threshold
            if a > 0 and b > 0: total += dt
            elif a <= 0 < b: total += dt * (b / (b - a))
            elif a > 0 >= b: total += dt * (a / (a - b))
        return float(total)
    out = {
        "最高电芯温度_C": float(np.max(tmax)),
        "最大芯间温差_C": float(np.max(spread)),
        "时间加权平均电芯温度_C": mean_temp,
        "超过温度目标累计时间_h": time_above(tmax, target_temp_C),
        "超过温差目标累计时间_h": time_above(spread, target_spread_C),
        "运行时长_h": duration,
        "控制周期数": max(0, len(result) - 1),
    }
    if "total_energy_kWh" in result:
        last = result.iloc[-1]
        out.update({
            "风机累计能耗_kWh": float(last.fan_energy_kWh),
            "空调累计能耗_kWh": float(last.ac_energy_kWh),
            "风阀累计能耗_kWh": float(last.valve_energy_kWh),
            "辅助累计能耗_kWh": float(last.aux_energy_kWh),
            "系统总能耗_kWh": float(last.total_energy_kWh),
        })
    return out


def run_synthetic_qa(root: str | Path = CAD_ROOT) -> dict:
    """Small synthetic software QA. Never a physical parameter or performance result."""
    topology, pcm_model = load_cad_assets(root)
    params = {
        "target_model_id": TARGET_MODEL_ID,
        "C_cell_J_K": [5000.0] * 144,
        "G_cell_pcm_W_K_by_edge": [0.2] * 168,
        "G_cell_cell_air_W_K_by_edge": [0.01] * 204,
        "M_pcm_kg": [1.0] * 24,
        "G_pcm_air_W_K_by_region": [0.05] * 24,
        "cp_pcm_J_kgK": 1000.0,
        "mapping_status": "CAD_mapping_confirmed_in_native_SW",
        "provenance": {k: {"source": "synthetic software QA only", "status": "literature_candidate", "evidence_id": "QA_ONLY"}
                       for k in ("C_cell_J_K", "G_cell_pcm_W_K_by_edge", "G_cell_cell_air_W_K_by_edge", "M_pcm_kg", "G_pcm_air_W_K_by_region", "cp_pcm_J_kgK")},
    }
    times = [0.0, 30.0, 60.0]
    heat = pd.DataFrame([(t, cid, 1.0) for t in times for cid in topology["cell_ids"]],
                        columns=["time_s", "cell_id", "Q_net_cell_W"])
    air = pd.DataFrame({"time_s": times, "ambient_temperature_C": [30.0] * 3, "fan_state": [0] * 3})
    gscale = pd.DataFrame({"time_s": times, **{pid: [1.0] * 3 for pid in topology["pcm_ids"]}})
    actuator = {
        "target_model_id": TARGET_MODEL_ID,
        "fan_map": [{"rpm": 0, "G_multiplier": 1.0, "power_kW": 0.0},
                    {"rpm": 900, "G_multiplier": 1.4, "power_kW": 0.05}],
        "valve_map": [{"opening_pct": 50, "region_G_multipliers": [0.8] * 24, "power_kW": 0.005},
                       {"opening_pct": 100, "region_G_multipliers": [1.2] * 24, "power_kW": 0.01}],
        "ac_map": [{"load_pct": 0, "supply_air_delta_C": 0.0, "power_kW": 0.0},
                   {"load_pct": 100, "supply_air_delta_C": -8.0, "power_kW": 0.2}],
        "auxiliary_power_kW": 0.018,
    }
    validate_parameter_document(params, topology, allow_synthetic_qa=True)
    validate_actuator_map(actuator, allow_synthetic_qa=True)
    # For QA only, enable the Stage II/III temperature-window proxy in memory.
    pcm_model = dict(pcm_model)
    pcm_model["allow_stage2_stage3_temperature_window_proxy"] = True
    y0 = _initial_state(params, pcm_model, 30.0)
    heat_s, air_s, gscale_s = _slice_inputs(heat, air, gscale, topology, 0.0, 60.0)
    air_a, g_a, _ = _build_action_inputs(heat, air, gscale, topology, params, actuator, (900, 100, 100))
    heat_a, air_a, g_a = _slice_inputs(heat_s, air_a, g_a, topology, 0.0, 60.0)
    y1 = _integrate(topology, params, pcm_model, heat_a, air_a, g_a, y0, 0.0, 60.0)
    assert y1.shape == (192,) and np.isfinite(y1).all()
    sparsity = build_jac_sparsity(topology)
    assert sparsity.shape == (192, 192) and sparsity.nnz < 192 * 192
    return {"topology": {"cells": len(topology["cell_ids"]), "pcm_regions": len(topology["pcm_ids"]),
                         "cell_pcm_edges": len(topology["cp_i"]), "cell_air_gap_edges": len(topology["cc_i"]),
                         "inter_pack_air_gaps": len(topology["inter_pack_gaps"])},
            "state_count": 192, "sparse_jacobian_nnz": int(sparsity.nnz),
            "one_step_closed_loop_integration": "PASS", "scope": "synthetic software QA only"}
