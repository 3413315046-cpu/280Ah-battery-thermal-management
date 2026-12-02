# -*- coding: utf-8 -*-
"""Apply v20.2 MPC air-conditioner participation patch to a v20.1 project."""
from pathlib import Path
import argparse
import py_compile
import shutil
import sys

OLD_BLOCK = """    # MPC候选控制量。AC采用带滞回的温度准入，避免低温阶段长时间小负荷运行。
    fan_candidates = np.array([0.0,0.20,0.30,0.40,0.50,0.60,0.70,0.80,0.90,1.0])
    valve_candidates = np.array([0.55,0.68,0.80,0.92,1.0])
    base_h = max(5.0,float(s.prediction_minutes))/60.0
    horizons = sorted(set([base_h,max(2.0*base_h,0.5),max(3.0*base_h,1.0)]))
    max_h = max(horizons)
    ac_start = max(s.ambient+1.5,34.5)
    ac_enabled = (s.ambient >= s.target_t-1.0 or tmax >= ac_start or
                  (old_ac > 0.02 and tmax >= ac_start-0.8) or
                  (slope > 1.0 and tmax >= ac_start-1.2))
    if s.ambient <= 27.0 or not ac_enabled:
        ac_candidates = np.array([0.0])
    else:
        ac_candidates = np.array([0.0,0.04,0.07,0.10,0.14,0.18,0.23,0.28,0.35])

    F,A,V = np.meshgrid(fan_candidates,ac_candidates,valve_candidates,indexing='ij')
    F,A,V = F.ravel(),A.ravel(),V.ravel()
    F = np.clip(F,max(0.0,old_fan-0.25),min(1.0,old_fan+0.25))
    if ac_enabled:
        A = np.clip(A,max(0.0,old_ac-0.12),min(1.0,old_ac+0.12))
    else:
        A = np.zeros_like(A)
"""

NEW_BLOCK = """    # V20.2：降低MPC空调准入温度，并用预测温升/PCM状态提前准入。
    # 空调仅在预测热需求达到准入条件时参与；准入后保留小幅可调制冷量，
    # 避免候选搜索始终选择“空调关闭”而使空调在整个48 h工况中零参与。
    fan_candidates = np.array([0.0,0.20,0.30,0.40,0.50,0.60,0.70,0.80,0.90,1.0])
    valve_candidates = np.array([0.55,0.68,0.80,0.92,1.0])
    base_h = max(5.0,float(s.prediction_minutes))/60.0
    horizons = sorted(set([base_h,max(2.0*base_h,0.5),max(3.0*base_h,1.0)]))
    max_h = max(horizons)

    # 相比v20.1的34.5℃准入基准降低约1.5℃；同时避免阈值低于环境温度+1℃。
    ac_start = max(s.ambient+1.0, s.target_t-5.0)
    ac_off = ac_start-0.7
    forecast_h = max(float(s.prediction_minutes), float(s.update_minutes))/60.0
    forecast_tmax = tmax + max(0.0, float(slope))*forecast_h
    _mass_for_gate = max(0.0, s.pcm_volume*s.pcm_density)
    _pcm_liquid_gate = _pcm_state(s, pcm_h, _mass_for_gate)[1]

    if old_ac > 0.02:
        ac_enabled = (tmax >= ac_off or forecast_tmax >= ac_start)
    else:
        ac_enabled = (
            tmax >= ac_start or
            forecast_tmax >= ac_start or
            (_pcm_liquid_gate >= 0.90 and tmax >= ac_start-1.0)
        )

    if ac_enabled:
        # 预测触发时至少允许小负荷参与；随后由MPC在候选集合内优化实际负荷。
        ac_floor = 0.06 if (old_ac > 0.02 and forecast_tmax < ac_start) else 0.08
        ac_candidates = np.array([0.0,0.06,0.08,0.10,0.14,0.18,0.24,0.30,
                                  0.38,0.46,0.55,0.65])
    else:
        ac_floor = 0.0
        ac_candidates = np.array([0.0])

    F,A,V = np.meshgrid(fan_candidates,ac_candidates,valve_candidates,indexing='ij')
    F,A,V = F.ravel(),A.ravel(),V.ravel()
    F = np.clip(F,max(0.0,old_fan-0.25),min(1.0,old_fan+0.25))
    if ac_enabled:
        A = np.clip(A,max(ac_floor,old_ac-0.20),min(0.65,old_ac+0.20))
    else:
        A = np.zeros_like(A)
"""

def apply(root: Path):
    target = root / "thermal_engine.py"
    if not target.is_file():
        raise FileNotFoundError(f"未找到 {target}；请将升级包放在v20.1项目根目录运行。")
    source = target.read_text(encoding="utf-8-sig")
    marker = "V20.2：降低MPC空调准入温度"
    if marker in source:
        print("检测到v20.2补丁标记，thermal_engine.py已升级，无需重复修改。")
        return target

    count = source.count(OLD_BLOCK)
    if count != 1:
        raise RuntimeError(
            f"无法唯一定位v20.1 MPC空调控制代码（匹配数={count}）。"
            "未修改原文件。请确认项目基线为v20.1。"
        )

    backup = target.with_name("thermal_engine_v20_1_backup.py")
    if not backup.exists():
        shutil.copy2(target, backup)

    updated = source.replace(OLD_BLOCK, NEW_BLOCK, 1)
    temp = target.with_suffix(".py.v20_2.tmp")
    temp.write_text(updated, encoding="utf-8")
    py_compile.compile(str(temp), doraise=True)
    temp.replace(target)
    py_compile.compile(str(target), doraise=True)
    print(f"已升级：{target}")
    print(f"原版备份：{backup}")
    return target

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".", help="v20.1项目根目录（包含thermal_engine.py）")
    args = parser.parse_args()
    try:
        apply(Path(args.root).resolve())
    except Exception as exc:
        print(f"升级失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)

if __name__ == "__main__":
    main()
