# -*- coding: utf-8 -*-
"""v20.3: patch the actual thermal_engine.py used by app.py."""
from pathlib import Path
import argparse
import py_compile
import shutil
import sys

OLD_BLOCK = "    # MPC候选控制量。AC采用带滞回的温度准入，避免低温阶段长时间小负荷运行。\n    fan_candidates = np.array([0.0,0.20,0.30,0.40,0.50,0.60,0.70,0.80,0.90,1.0])\n    valve_candidates = np.array([0.55,0.68,0.80,0.92,1.0])\n    base_h = max(5.0,float(s.prediction_minutes))/60.0\n    horizons = sorted(set([base_h,max(2.0*base_h,0.5),max(3.0*base_h,1.0)]))\n    max_h = max(horizons)\n    ac_start = max(s.ambient+1.5,34.5)\n    ac_enabled = (s.ambient >= s.target_t-1.0 or tmax >= ac_start or\n                  (old_ac > 0.02 and tmax >= ac_start-0.8) or\n                  (slope > 1.0 and tmax >= ac_start-1.2))\n    if s.ambient <= 27.0 or not ac_enabled:\n        ac_candidates = np.array([0.0])\n    else:\n        ac_candidates = np.array([0.0,0.04,0.07,0.10,0.14,0.18,0.23,0.28,0.35])\n\n    F,A,V = np.meshgrid(fan_candidates,ac_candidates,valve_candidates,indexing='ij')\n    F,A,V = F.ravel(),A.ravel(),V.ravel()\n    F = np.clip(F,max(0.0,old_fan-0.25),min(1.0,old_fan+0.25))\n    if ac_enabled:\n        A = np.clip(A,max(0.0,old_ac-0.12),min(1.0,old_ac+0.12))\n    else:\n        A = np.zeros_like(A)\n"
NEW_BLOCK = "    # V20.3：更早开放空调候选动作，并在达到热需求准入条件后保证MPC评估非零空调负荷。\n    # 默认环境30℃、目标38℃时，准入温度为31.5℃，较原34.5℃降低3.0℃。\n    fan_candidates = np.array([0.0,0.20,0.30,0.40,0.50,0.60,0.70,0.80,0.90,1.0])\n    valve_candidates = np.array([0.55,0.68,0.80,0.92,1.0])\n    base_h = max(5.0,float(s.prediction_minutes))/60.0\n    horizons = sorted(set([base_h,max(2.0*base_h,0.5),max(3.0*base_h,1.0)]))\n    max_h = max(horizons)\n\n    # 空调准入阈值随环境温度和用户目标变化；默认参数下为31.5℃。\n    ac_start = max(s.ambient+0.8, min(33.0, s.target_t-6.5))\n    ac_off = ac_start-0.5\n    forecast_h = max(float(s.prediction_minutes), float(s.update_minutes))/60.0\n    forecast_tmax = tmax + max(0.0, float(slope))*forecast_h\n    gate_mass = max(0.0, s.pcm_volume*s.pcm_density)\n    gate_pcm_liquid = _pcm_state(s, pcm_h, gate_mass)[1]\n\n    if old_ac > 0.02:\n        ac_enabled = (tmax >= ac_off or forecast_tmax >= ac_start)\n    else:\n        ac_enabled = (\n            tmax >= ac_start or\n            forecast_tmax >= ac_start or\n            (gate_pcm_liquid >= 0.80 and tmax >= ac_start-0.8)\n        )\n\n    if ac_enabled:\n        # 准入后只搜索正的调制负荷，避免目标函数每一步都选零空调；\n        # 低负荷起步，若温度仍上升，MPC可提高至65%。\n        ac_floor = 0.06 if old_ac <= 0.02 else max(0.04, old_ac-0.20)\n        ac_candidates = np.array([0.06,0.08,0.10,0.14,0.18,0.24,0.30,\n                                  0.38,0.46,0.55,0.65])\n    else:\n        ac_floor = 0.0\n        ac_candidates = np.array([0.0])\n\n    F,A,V = np.meshgrid(fan_candidates,ac_candidates,valve_candidates,indexing='ij')\n    F,A,V = F.ravel(),A.ravel(),V.ravel()\n    F = np.clip(F,max(0.0,old_fan-0.25),min(1.0,old_fan+0.25))\n    if ac_enabled:\n        A = np.clip(A,max(ac_floor,old_ac-0.20),min(0.65,old_ac+0.20))\n    else:\n        A = np.zeros_like(A)\n"

def replace_once(path: Path, old: str, new: str, label: str):
    src = path.read_text(encoding="utf-8-sig")
    if "V20.3：更早开放空调候选动作" in src:
        print(f"{label} 已包含 v20.3 修改，跳过。")
        return False
    n = src.count(old)
    if n != 1:
        raise RuntimeError(f"{label}定位失败：预期唯一匹配，实际{n}处；文件未修改。")
    backup = path.with_name(path.stem + "_pre_v20_3_backup" + path.suffix)
    if not backup.exists():
        shutil.copy2(path, backup)
    updated = src.replace(old, new, 1)
    temp = path.with_suffix(path.suffix + ".v20_3_tmp")
    temp.write_text(updated, encoding="utf-8")
    py_compile.compile(str(temp), doraise=True)
    temp.replace(path)
    py_compile.compile(str(path), doraise=True)
    print(f"已更新 {path}；备份：{backup}")
    return True

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    engine = root / "thermal_engine.py"
    app = root / "app.py"
    if not engine.exists() or not app.exists():
        raise FileNotFoundError("项目根目录必须同时包含 thermal_engine.py 和 app.py")
    replace_once(engine, OLD_BLOCK, NEW_BLOCK, "thermal_engine.py")

    # Streamlit缓存函数版本号更新，确保页面不会继续展示旧函数缓存。
    app_src = app.read_text(encoding="utf-8-sig")
    old_cache = 'def calculate(settings, version="v17_dual_state_predictive_mpc"):'
    new_cache = 'def calculate(settings, version="v20_3_mpc_ac_early_dispatch"):'
    if new_cache not in app_src:
        if app_src.count(old_cache) != 1:
            raise RuntimeError("app.py缓存版本标记定位失败；请检查项目版本。")
        app_backup = root / "app_pre_v20_3_backup.py"
        if not app_backup.exists():
            shutil.copy2(app, app_backup)
        app_src = app_src.replace(old_cache, new_cache, 1)
        app.write_text(app_src, encoding="utf-8")
        py_compile.compile(str(app), doraise=True)
        print("已更新app.py缓存版本标记，并保留备份。")
    else:
        print("app.py缓存版本标记已更新。")
    print("v20.3代码补丁完成。请运行tests/test_v20_3_mpc_ac.py进行48小时验证。")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"升级失败：{type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(2)
