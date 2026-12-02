# -*- coding: utf-8 -*-
"""
Stage13 v4.1: 144 cell + 6 pack-case + 26 WT-CPCM lumped thermal network.
Direct pack-to-pack contact is represented by five effective case-to-case
thermal conductances between adjacent vertical stack slots.

Default: validation only. Numerical simulation is blocked until all unknown
physical parameters and the P01-P06 stack order are supplied.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
import numpy as np
import pandas as pd

SLOTS = ["Z1_BOTTOM", "Z2", "Z3", "Z4", "Z5", "Z6_TOP"]
EXPECTED_PACKS = {f"P{i:02d}" for i in range(1, 7)}

def load_config(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def validate_inputs(root, cfg):
    heat_path = root / cfg["input_heat_source_csv"]
    map_path = root / cfg["cell_mapping_xlsx"]
    if not heat_path.exists():
        raise FileNotFoundError(f"热源文件不存在：{heat_path}")
    if not map_path.exists():
        raise FileNotFoundError(f"Stage6空间映射不存在：{map_path}")

    heat = pd.read_csv(heat_path)
    mapping = pd.read_excel(map_path, sheet_name="144只电芯映射")
    required = {"time_s", "cell_id", "pack_id", "Q_net_cell_W", "Temperature_C", "SOC"}
    missing = required - set(heat.columns)
    if missing:
        raise ValueError(f"热源CSV缺少字段：{sorted(missing)}")
    if len(mapping) != 144 or mapping["Cell_ID"].nunique() != 144:
        raise ValueError("Stage6映射必须包含144个唯一电芯节点")
    if mapping["Pack_ID"].nunique() != 6:
        raise ValueError("Stage6映射必须包含6个电池包")
    if not (mapping.groupby("Pack_ID")["Cell_ID"].nunique() == 24).all():
        raise ValueError("每个电池包必须有24只电芯")
    if heat.duplicated(["time_s", "cell_id"]).any():
        raise ValueError("热源存在重复 time_s + cell_id")
    if heat["Q_net_cell_W"].isna().any() or not np.isfinite(heat["Q_net_cell_W"].to_numpy(float)).all():
        raise ValueError("电芯净热源存在空值或非有限数")
    cell_set = set(mapping["Cell_ID"].astype(str))
    heat_set = set(heat["cell_id"].astype(str))
    if cell_set != heat_set:
        raise ValueError("Stage6电芯编号与热源CSV中的cell_id不一致")
    pack_by_cell = mapping.set_index("Cell_ID")["Pack_ID"].astype(str)
    for r in heat[["cell_id", "pack_id"]].drop_duplicates().itertuples(index=False):
        if str(pack_by_cell.loc[str(r.cell_id)]) != str(r.pack_id):
            raise ValueError(f"热源包编号与Stage6映射不一致：{r.cell_id}")
    counts = heat.groupby("time_s")["cell_id"].nunique()
    times = np.sort(heat["time_s"].unique().astype(float))
    if len(times) != 289 or not (counts == 144).all():
        raise ValueError("当前基准热源预期289个时间点，每个时间点144只电芯")
    if np.any(np.diff(times) <= 0):
        raise ValueError("热源时间轴必须严格递增")
    if not np.allclose(pd.to_numeric(heat["Temperature_C"], errors="coerce"), 25.0):
        raise ValueError("输入热源不是Stage12固定25℃基准版本")
    return heat, mapping, times

def validate_topology(root, cfg, mapping):
    tf = cfg["topology_files"]
    cell_cell = pd.read_csv(root / tf["cell_cell_edges"])
    cell_case = pd.read_csv(root / tf["cell_case_edges"])
    case_nodes = pd.read_csv(root / tf["pack_case_nodes"])
    interfaces = pd.read_csv(root / tf["pack_pack_interfaces"])
    case_pcm = pd.read_csv(root / tf["case_pcm_edges"])
    pcm_nodes = pd.read_csv(root / tf["pcm_nodes"])
    slots = pd.read_csv(root / tf["stack_slots"])

    if len(cell_cell) != 204:
        raise ValueError(f"电芯间候选边应为204条，实际{len(cell_cell)}条")
    if len(cell_case) != 144 or cell_case["Cell_ID"].nunique() != 144:
        raise ValueError("电芯-包壳候选边应为144条且每只电芯唯一")
    if len(case_nodes) != 6 or case_nodes["Pack_ID"].nunique() != 6:
        raise ValueError("包壳节点应为6个")
    if len(interfaces) != 5:
        raise ValueError("垂直堆叠应有5个相邻包直接接触界面")
    if len(pcm_nodes) != 26 or len(case_pcm) != 26:
        raise ValueError("应有26个PCM节点及26条包壳-PCM候选连接")
    if len(slots) != 6:
        raise ValueError("垂直堆叠槽位应为6个")
    expected_pairs = list(zip(SLOTS[:-1], SLOTS[1:]))
    actual_pairs = list(zip(interfaces["Lower_Stack_Slot"], interfaces["Upper_Stack_Slot"]))
    if actual_pairs != expected_pairs:
        raise ValueError("5个包间界面必须严格连接相邻槽位Z1-Z2至Z5-Z6")
    if not (interfaces["Contact_Type"] == "直接接触（用户已确认）").all():
        raise ValueError("包间接触状态与已确认条件不一致")
    # Confirm one internal cell-to-case effective path for every mapped cell.
    expected = mapping[["Cell_ID", "Pack_ID"]].copy()
    expected["Case_Node_ID"] = expected["Pack_ID"].astype(str).map(lambda x: f"CASE_{x}")
    chk = cell_case.merge(expected, on=["Cell_ID", "Pack_ID", "Case_Node_ID"], how="outer", indicator=True)
    if not (chk["_merge"] == "both").all() or len(chk) != 144:
        raise ValueError("电芯到包壳的144条候选连接与电芯所属包不一致")
    # Ensure old direct cell-to-PCM edges are not active in v3 solver.
    return cell_cell, cell_case, case_nodes, interfaces, case_pcm, pcm_nodes, slots


def clip01(x):
    return max(0.0, min(1.0, float(x)))


def wt_cpcm_stage_fractions(temperature_C, maximum_temperature_C, pcm_model):
    """Stage I follows current T (reversible); Stages II/III follow Tmax history."""
    return {
        "alpha_stage1": clip01(
            (temperature_C - float(pcm_model["stage1_start_C"])) /
            (float(pcm_model["stage1_end_C"]) - float(pcm_model["stage1_start_C"]))
        ),
        "alpha_stage2": clip01(
            (maximum_temperature_C - float(pcm_model["stage2_start_C"])) /
            (float(pcm_model["stage2_end_C"]) - float(pcm_model["stage2_start_C"]))
        ),
        "alpha_stage3": clip01(
            (maximum_temperature_C - float(pcm_model["stage3_start_C"])) /
            (float(pcm_model["stage3_end_C"]) - float(pcm_model["stage3_start_C"]))
        )
    }


def wt_cpcm_specific_enthalpy_J_kg(temperature_C, maximum_temperature_C, cp_J_kgK, pcm_model):
    """Specific enthalpy relative to the configured reference temperature."""
    if cp_J_kgK is None or not np.isfinite(cp_J_kgK) or cp_J_kgK <= 0:
        raise ValueError("WT-CPCM显热比热容必须为正的实测/可靠来源值。")
    if maximum_temperature_C < temperature_C - 1e-8:
        raise ValueError("历史最高温度不能低于当前PCM温度。")
    f = wt_cpcm_stage_fractions(temperature_C, maximum_temperature_C, pcm_model)
    tref = float(pcm_model["reference_temperature_C"])
    return (
        cp_J_kgK * (temperature_C - tref)
        + float(pcm_model["stage1_enthalpy_J_kg"]) * f["alpha_stage1"]
        + float(pcm_model["stage2_enthalpy_J_kg"]) * f["alpha_stage2"]
        + float(pcm_model["stage3_enthalpy_J_kg"]) * f["alpha_stage3"]
    )


def wt_cpcm_temperature_from_enthalpy(total_enthalpy_J, mass_kg, maximum_temperature_C, cp_J_kgK, pcm_model):
    """Invert H(T,Tmax), with Stage II/III progress fixed by Tmax history."""
    if mass_kg <= 0 or cp_J_kgK <= 0:
        raise ValueError("PCM质量和比热容必须为正数。")
    tref = float(pcm_model["reference_temperature_C"])
    t1s = float(pcm_model["stage1_start_C"])
    t1e = float(pcm_model["stage1_end_C"])
    l1 = float(pcm_model["stage1_enthalpy_J_kg"])
    l2 = float(pcm_model["stage2_enthalpy_J_kg"])
    l3 = float(pcm_model["stage3_enthalpy_J_kg"])
    a2 = clip01(
        (maximum_temperature_C - float(pcm_model["stage2_start_C"])) /
        (float(pcm_model["stage2_end_C"]) - float(pcm_model["stage2_start_C"]))
    )
    a3 = clip01(
        (maximum_temperature_C - float(pcm_model["stage3_start_C"])) /
        (float(pcm_model["stage3_end_C"]) - float(pcm_model["stage3_start_C"]))
    )
    target = float(total_enthalpy_J) / float(mass_kg) - l2 * a2 - l3 * a3
    g_start = cp_J_kgK * (t1s - tref)
    g_end = cp_J_kgK * (t1e - tref) + l1
    if target <= g_start:
        return tref + target / cp_J_kgK
    if target <= g_end:
        cp_eff = cp_J_kgK + l1 / (t1e - t1s)
        return t1s + (target - g_start) / cp_eff
    return tref + (target - l1) / cp_J_kgK


def wt_cpcm_heating_apparent_cp(temperature_C, cp_J_kgK, pcm_model):
    """Heating-path apparent cp used only to evolve maximum-temperature history."""
    cp_eff = float(cp_J_kgK)
    for start_key, end_key, enthalpy_key in [
        ("stage1_start_C", "stage1_end_C", "stage1_enthalpy_J_kg"),
        ("stage2_start_C", "stage2_end_C", "stage2_enthalpy_J_kg"),
        ("stage3_start_C", "stage3_end_C", "stage3_enthalpy_J_kg")
    ]:
        ts = float(pcm_model[start_key])
        te = float(pcm_model[end_key])
        # Half-open intervals [start, end) avoid double-counting adjacent stages.
        if ts <= temperature_C < te:
            cp_eff += float(pcm_model[enthalpy_key]) / (te - ts)
    return cp_eff


def _check_positive_mapping(parameters, key, expected_keys, missing):
    values = parameters.get(key, {})
    if not isinstance(values, dict) or set(values) != set(expected_keys):
        missing.append(f"{key}（必须恰好包含{len(expected_keys)}个指定条目）")
        return
    bad = []
    for k, v in values.items():
        try:
            ok = v is not None and np.isfinite(float(v)) and float(v) > 0
        except (TypeError, ValueError):
            ok = False
        if not ok:
            bad.append(k)
    if bad:
        missing.append(f"{key}（缺失或非正数：{', '.join(bad[:5])}）")


def missing_run_parameters(cfg):
    p = cfg["thermal_parameters"]
    missing = []
    for key in [
        "cell_effective_heat_capacity_J_K",
        "cell_cell_conductance_W_K",
        "cell_to_case_conductance_W_K",
        "pcm_sensible_heat_capacity_J_kgK_WT_CPCM"
    ]:
        value = p.get(key)
        try:
            ok = value is not None and np.isfinite(float(value)) and float(value) > 0
        except (TypeError, ValueError):
            ok = False
        if not ok:
            missing.append(key)

    _check_positive_mapping(
        p, "case_effective_heat_capacity_J_K_by_pack",
        [f"P{i:02d}" for i in range(1, 7)], missing
    )
    _check_positive_mapping(
        p, "pack_contact_conductance_W_K_by_interface",
        [f"IF_{i:02d}" for i in range(1, 6)], missing
    )
    _check_positive_mapping(
        p, "pcm_mass_kg_by_region", pcm_ids_from_config(cfg), missing
    )
    pcm_ids = pcm_ids_from_config(cfg)
    _check_positive_mapping(p, "case_to_pcm_conductance_W_K_by_region", pcm_ids, missing)
    _check_positive_mapping(p, "pcm_to_air_conductance_W_K_by_region", pcm_ids, missing)

    # Do not activate the 204 geometric candidate edges until CAD/contact
    # evidence confirms that they are actual thermal paths.
    if not cfg.get("confirmed_structure", {}).get(
        "cell_cell_edges_verified_as_active_thermal_paths", False
    ):
        missing.append(
            "204条电芯间几何候选边尚未确认是真实有效导热路径（需CAD/接触结构核实）"
        )

    slots = cfg.get("stack_slot_to_pack", {})
    slot_values = [slots.get(s) for s in SLOTS]
    if any(v not in EXPECTED_PACKS for v in slot_values):
        missing.append("stack_slot_to_pack（Z1_BOTTOM至Z6_TOP的实际P01-P06顺序）")
    elif len(set(slot_values)) != 6:
        missing.append("stack_slot_to_pack（六个Pack_ID必须各出现一次）")
    if not cfg["confirmed_structure"].get("pack_orientation_and_contact_area_verified_by_CAD", False):
        missing.append("CAD确认包体方向、包间接触面积及接触界面结构")
    if not cfg.get("pcm_model", {}).get("allow_stage2_stage3_temperature_window_proxy", False):
        missing.append("明确确认Stage II/III暂用最高温度窗口代理（非动力学模型）")
    return missing


def pcm_ids_from_config(cfg):
    # The config contains the exact 26 PCM-region IDs in its mass map.
    return list(cfg["thermal_parameters"].get("pcm_mass_kg_by_region", {}).keys())


def run_self_test(cfg):
    pcm_model = cfg["pcm_model"]
    composition = cfg["pcm_composition"]
    comp_sum = sum(float(x["mass_fraction"]) for x in composition)
    if not math.isclose(comp_sum, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise AssertionError(f"配方质量分数合计不等于1：{comp_sum}")
    cp_test = 1500.0  # synthetic mathematical-test value only; not a WT-CPCM property
    mass_test = 1.0   # synthetic mathematical-test mass only; not a real PCM region
    expected = {25.0: 0.0, 55.0: 58730.0, 70.0: 163680.0, 150.0: 502240.0}
    for temp, expected_latent in expected.items():
        h_total = wt_cpcm_specific_enthalpy_J_kg(temp, temp, cp_test, pcm_model)
        h_latent = h_total - cp_test * (temp - float(pcm_model["reference_temperature_C"]))
        if not math.isclose(h_latent, expected_latent, abs_tol=1e-7):
            raise AssertionError(f"{temp}℃阶段吸热焓错误：{h_latent} != {expected_latent}")
    for tmax in [30.0, 55.0, 65.0, 70.0, 100.0, 150.0]:
        for temp in [25.0, 34.0, 35.0, 45.0, 55.0, 60.0, 70.0, 100.0, 150.0]:
            if temp > tmax:
                continue
            h = mass_test * wt_cpcm_specific_enthalpy_J_kg(temp, tmax, cp_test, pcm_model)
            t_back = wt_cpcm_temperature_from_enthalpy(h, mass_test, tmax, cp_test, pcm_model)
            if not math.isclose(t_back, temp, abs_tol=1e-8):
                raise AssertionError(f"焓温反算不一致：T={temp}, Tmax={tmax}, T_back={t_back}")

    expected_cp_at_boundaries = {
        35.0: cp_test + 58730.0 / 20.0,
        55.0: cp_test + 104950.0 / 15.0,
        70.0: cp_test + 338560.0 / 80.0,
        150.0: cp_test,
    }
    for temp, expected_cp in expected_cp_at_boundaries.items():
        actual_cp = wt_cpcm_heating_apparent_cp(temp, cp_test, pcm_model)
        if not math.isclose(actual_cp, expected_cp, rel_tol=0.0, abs_tol=1e-9):
            raise AssertionError(
                f"阶段边界表观比热重复计入：T={temp}, cp={actual_cp}, expected={expected_cp}"
            )

    cooled = wt_cpcm_specific_enthalpy_J_kg(25.0, 150.0, cp_test, pcm_model)
    retained = float(pcm_model["stage2_enthalpy_J_kg"]) + float(pcm_model["stage3_enthalpy_J_kg"])
    if not math.isclose(cooled, retained, abs_tol=1e-7):
        raise AssertionError("冷却后Stage II/III历史吸热状态保持逻辑错误")
    return {
        "self_test": "PASS",
        "composition_mass_fraction_sum": comp_sum,
        "stage1_latent_enthalpy_kJ_kg": 58.73,
        "stage2_endothermic_enthalpy_kJ_kg": 104.95,
        "stage3_endothermic_enthalpy_kJ_kg": 338.56,
        "total_endothermic_enthalpy_kJ_kg": 502.24,
        "retained_stage2_stage3_after_cooling_kJ_kg": retained / 1000.0,
        "synthetic_cp_for_math_test_only_J_kgK": cp_test,
        "synthetic_mass_for_math_test_only_kg": mass_test,
        "limitations": [
            "自检仅验证数学实现、配方求和及焓温反算，不是WT-CPCM实验验证。",
            "Stage II/III最高温度窗口代理不是反应动力学模型。",
            "WT-CPCM显热比热容、26个区域质量及网络热导仍须实测/辨识/CAD确认。"
        ]
    }



def run_solver(root, cfg, heat, mapping, times, topo):
    from scipy.integrate import solve_ivp
    missing = missing_run_parameters(cfg)
    if missing:
        raise ValueError("正式求解已阻止，以下物理参数/结构尚未确认：\n- " + "\n- ".join(missing))

    cell_cell, cell_case, case_nodes, interfaces, case_pcm, pcm_nodes, slots = topo
    p = cfg["thermal_parameters"]
    pcm_model = cfg["pcm_model"]

    pack_ids = sorted(mapping["Pack_ID"].astype(str).unique().tolist())
    pcm_ids = pcm_nodes["PCM_Region_ID"].astype(str).tolist()
    cell_ids = mapping["Cell_ID"].astype(str).tolist()
    cell_idx = {v: i for i, v in enumerate(cell_ids)}
    case_idx = {f"CASE_{pid}": i for i, pid in enumerate(pack_ids)}
    pcm_idx = {v: i for i, v in enumerate(pcm_ids)}

    ci = np.array([cell_idx[str(x)] for x in cell_cell["Cell_ID_1"]], dtype=int)
    cj = np.array([cell_idx[str(x)] for x in cell_cell["Cell_ID_2"]], dtype=int)
    cc_cell_i = np.array([cell_idx[str(x)] for x in cell_case["Cell_ID"]], dtype=int)
    cc_case_i = np.array([case_idx[str(x)] for x in cell_case["Case_Node_ID"]], dtype=int)

    slot_to_pack = cfg["stack_slot_to_pack"]
    pi, pj, g_pack = [], [], []
    for row in interfaces.itertuples(index=False):
        lower_pack = slot_to_pack[str(row.Lower_Stack_Slot)]
        upper_pack = slot_to_pack[str(row.Upper_Stack_Slot)]
        pi.append(case_idx[f"CASE_{lower_pack}"])
        pj.append(case_idx[f"CASE_{upper_pack}"])
        g_pack.append(float(p["pack_contact_conductance_W_K_by_interface"][str(row.Interface_ID)]))
    pi, pj, g_pack = np.asarray(pi, int), np.asarray(pj, int), np.asarray(g_pack, float)

    case_pcm_i, pcm_j, g_case_pcm = [], [], []
    for row in case_pcm.itertuples(index=False):
        case_name = str(row.Case_Node_ID_or_Slot_Placeholder)
        if case_name == "CASE_AT_Z1_BOTTOM":
            case_name = f"CASE_{slot_to_pack['Z1_BOTTOM']}"
        elif case_name == "CASE_AT_Z6_TOP":
            case_name = f"CASE_{slot_to_pack['Z6_TOP']}"
        case_pcm_i.append(case_idx[case_name])
        pcm_j.append(pcm_idx[str(row.PCM_Region_ID)])
        g_case_pcm.append(float(p["case_to_pcm_conductance_W_K_by_region"][str(row.PCM_Region_ID)]))
    case_pcm_i = np.asarray(case_pcm_i, int)
    pcm_j = np.asarray(pcm_j, int)
    g_case_pcm = np.asarray(g_case_pcm, float)

    pivot = heat.pivot(index="time_s", columns="cell_id", values="Q_net_cell_W").reindex(
        index=times, columns=cell_ids
    )
    Q = pivot.to_numpy(float)
    if not np.isfinite(Q).all():
        raise ValueError("热源矩阵存在缺失或非有限值")

    Ccell = float(p["cell_effective_heat_capacity_J_K"])
    Gcc = float(p["cell_cell_conductance_W_K"])
    Gcellcase = float(p["cell_to_case_conductance_W_K"])
    Ccase = np.array([float(p["case_effective_heat_capacity_J_K_by_pack"][pid]) for pid in pack_ids])
    Gpcm_air = np.array([float(p["pcm_to_air_conductance_W_K_by_region"][pid]) for pid in pcm_ids])
    Mpcm = np.array([float(p["pcm_mass_kg_by_region"][pid]) for pid in pcm_ids])
    cp_pcm = float(p["pcm_sensible_heat_capacity_J_kgK_WT_CPCM"])
    Tair = float(p["ambient_air_temperature_C_assumption"])

    Tcell0 = np.full(144, float(p["initial_cell_temperature_C_assumption"]))
    Tcase0 = np.full(6, float(p["initial_case_temperature_C_assumption"]))
    Tpcm0 = np.full(26, float(p["initial_pcm_temperature_C_assumption"]))
    Tmax0 = Tpcm0.copy()
    Hpcm0 = np.array([
        mass * wt_cpcm_specific_enthalpy_J_kg(temp, tmax, cp_pcm, pcm_model)
        for mass, temp, tmax in zip(Mpcm, Tpcm0, Tmax0)
    ])

    # 202 ODE state variables: 144 cell T + 6 case T + 26 PCM H + 26 PCM Tmax history.
    y0 = np.concatenate([Tcell0, Tcase0, Hpcm0, Tmax0])

    def rhs(t, y):
        Tc = y[:144]
        Tcase = y[144:150]
        Hp = y[150:176]
        Tmax = y[176:202]
        Tp = np.array([
            wt_cpcm_temperature_from_enthalpy(Hp[k], Mpcm[k], Tmax[k], cp_pcm, pcm_model)
            for k in range(26)
        ])

        k = np.searchsorted(times, t, side="right") - 1
        k = max(0, min(k, len(times) - 2))
        fraction = (t - times[k]) / (times[k + 1] - times[k])
        q_cell = Q[k] + fraction * (Q[k + 1] - Q[k])

        dTc = q_cell.copy()
        np.add.at(dTc, ci, Gcc * (Tc[cj] - Tc[ci]))
        np.add.at(dTc, cj, Gcc * (Tc[ci] - Tc[cj]))

        dTcase = np.zeros(6)
        q_cell_case = Gcellcase * (Tcase[cc_case_i] - Tc[cc_cell_i])
        np.add.at(dTc, cc_cell_i, q_cell_case)
        np.add.at(dTcase, cc_case_i, -q_cell_case)

        q_pack_contact = g_pack * (Tcase[pj] - Tcase[pi])
        np.add.at(dTcase, pi, q_pack_contact)
        np.add.at(dTcase, pj, -q_pack_contact)

        q_case_pcm = g_case_pcm * (Tp[pcm_j] - Tcase[case_pcm_i])
        np.add.at(dTcase, case_pcm_i, q_case_pcm)
        dHpcm = np.zeros(26)
        np.add.at(dHpcm, pcm_j, -q_case_pcm)
        q_pcm_air = Gpcm_air * (Tair - Tp)
        dHpcm += q_pcm_air

        dTmax = np.zeros(26)
        for j in range(26):
            # Tmax only advances while the PCM is being heated at its prior maximum.
            if dHpcm[j] > 0.0 and Tp[j] >= Tmax[j] - 1e-5:
                cp_app = wt_cpcm_heating_apparent_cp(Tmax[j], cp_pcm, pcm_model)
                dTmax[j] = dHpcm[j] / (Mpcm[j] * cp_app)

        dTc /= Ccell
        dTcase /= Ccase
        return np.concatenate([dTc, dTcase, dHpcm, dTmax])

    solution = solve_ivp(
        rhs, (float(times[0]), float(times[-1])), y0,
        t_eval=times, method="RK45", rtol=1e-6, atol=1e-8
    )
    if not solution.success:
        raise RuntimeError("热网络求解失败：" + solution.message)

    output_dir = root / "results_v4_1_WT_CPCM"
    output_dir.mkdir(exist_ok=True)
    cell_rows, case_rows, pcm_rows = [], [], []
    for k, time_s in enumerate(times):
        Tc = solution.y[:144, k]
        Tcase = solution.y[144:150, k]
        Hp = solution.y[150:176, k]
        Tmax = solution.y[176:202, k]
        for cell_id, temp, q_cell in zip(cell_ids, Tc, Q[k]):
            cell_rows.append({
                "time_s": time_s, "cell_id": cell_id,
                "Temperature_pred_C": temp, "Q_net_cell_W_input": q_cell
            })
        for pack_id, temp in zip(pack_ids, Tcase):
            case_rows.append({
                "time_s": time_s, "Pack_ID": pack_id,
                "Case_Temperature_pred_C": temp
            })
        for region_id, mass, enthalpy, tmax in zip(pcm_ids, Mpcm, Hp, Tmax):
            temp = wt_cpcm_temperature_from_enthalpy(enthalpy, mass, tmax, cp_pcm, pcm_model)
            fractions = wt_cpcm_stage_fractions(temp, tmax, pcm_model)
            pcm_rows.append({
                "time_s": time_s,
                "PCM_Region_ID": region_id,
                "Temperature_pred_C": temp,
                "Tmax_history_C": tmax,
                "Enthalpy_total_J": enthalpy,
                "Specific_enthalpy_J_kg": enthalpy / mass,
                "Mass_kg": mass,
                "Stage1_fraction_reversible": fractions["alpha_stage1"],
                "Stage2_progress_proxy": fractions["alpha_stage2"],
                "Stage3_progress_proxy_irreversible": fractions["alpha_stage3"]
            })

    pd.DataFrame(cell_rows).to_csv(
        output_dir / "Stage13_v4.1_144电芯温度预测.csv", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(case_rows).to_csv(
        output_dir / "Stage13_v4.1_6包壳温度预测.csv", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(pcm_rows).to_csv(
        output_dir / "Stage13_v4.1_26PCM三阶段状态.csv", index=False, encoding="utf-8-sig"
    )
    summary = {
        "status": "completed",
        "thermal_node_count": 176,
        "ode_state_count": 202,
        "cell_nodes": 144,
        "pack_case_nodes": 6,
        "pcm_thermal_nodes": 26,
        "pcm_history_state_variables": 26,
        "stack_slot_to_pack": slot_to_pack,
        "cell_cell_edges_verified_as_active_thermal_paths": bool(
            cfg.get("confirmed_structure", {}).get(
                "cell_cell_edges_verified_as_active_thermal_paths", False
            )
        ),
        "pcm_material": "WT-CPCM",
        "pcm_stage_model": "Stage I reversible apparent enthalpy; Stage II/III maximum-temperature linear progress proxies",
        "stage2_stage3_are_validated_kinetics": False,
        "heat_source_temperature_basis_C": 25.0,
        "ambient_air_temperature_C": Tair,
        "air_boundary_condition": p["air_boundary_condition"],
        "fan_initial_state": p["fan_initial_state"],
        "electrothermal_feedback": False,
        "warning": (
            "单向热网络由Stage12固定25℃参数基准的理论1C热源表驱动，不是电热闭环。"
            "Stage II/III为最高温度窗口代理，不是已验证反应动力学。"
            "所有温度结果仍须独立参数辨识和实验验证。"
        )
    }
    (output_dir / "Stage13_v4.1_WT_CPCM_run_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(
        description="Stage13 v4.1 144电芯+6包壳+26 WT-CPCM三阶段焓法热网络"
    )
    parser.add_argument("--root", default=".")
    parser.add_argument(
        "--config", default="config/Stage13_v4.1_WT_CPCM_热网络参数配置模板.json"
    )
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    config_path = root / args.config
    cfg = load_config(config_path)

    if args.self_test:
        result = run_self_test(cfg)
        report_dir = root / "reports"
        report_dir.mkdir(exist_ok=True)
        (report_dir / "Stage13_v4.1_WT_CPCM_焓法自检报告.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("Stage13 v4 WT-CPCM焓法自检通过。")
        print("三阶段总吸热焓：502.24 kJ/kg")
        print("说明：自检中的cp与质量仅用于数学测试，不是WT-CPCM实测参数。")
        print(f"报告目录：{report_dir}")
        return

    heat, mapping, times = validate_inputs(root, cfg)
    topology = validate_topology(root, cfg, mapping)
    print("Stage13 v4输入与拓扑核验通过。")
    print(f"时间点：{len(times)}；电芯热源记录：{len(heat)}")
    print("热节点：144电芯 + 6包壳 + 26 WT-CPCM区域 = 176")
    print("ODE状态：176个热状态 + 26个PCM最高温度历史变量 = 202")
    print("候选连接：204电芯间 + 144电芯-包壳 + 5包间直接接触 + 26包壳-PCM")
    print("结构保留：六包垂直堆叠、相邻包直接接触、六包同向安装假设。")
    missing = missing_run_parameters(cfg)

    if args.run:
        if missing:
            raise ValueError(
                "正式求解已阻止，以下物理参数/结构尚未确认：\n- " + "\n- ".join(missing)
            )
        run_solver(root, cfg, heat, mapping, times, topology)
        print("Stage13 v4 WT-CPCM热网络数值求解完成。")
    else:
        print("当前仅完成输入与拓扑核验；正式温度求解仍受参数完整性检查保护。")
        for item in missing:
            print(" - " + item)


if __name__ == "__main__":
    main()
