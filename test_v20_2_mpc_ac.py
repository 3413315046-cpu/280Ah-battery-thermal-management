# -*- coding: utf-8 -*-
"""v20.2 MPC AC participation regression check."""
from pathlib import Path
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from thermal_engine import Settings, run_one, summarize

def main():
    settings = Settings(
        ambient=30.0, initial=30.0, rate=1.15, duration_h=48,
        profile="完整充放电循环", target_t=38.0, target_spread=3.0,
        prediction_minutes=20,
    )
    mpc = run_one(settings, "双状态预测协调调控组", dt=300)
    fixed = run_one(settings, "定速送风", dt=300)
    threshold = run_one(settings, "温度阈值控制", dt=300)

    assert not mpc.empty and abs(float(mpc.iloc[-1]["time_h"])-48.0) < 1e-6
    ac_runtime = float(mpc.iloc[-1]["ac_runtime_h"])
    ac_energy = float(mpc.iloc[-1]["ac_energy_kWh"])
    assert ac_runtime > 0.0, "MPC组空调48小时运行时间仍为0"
    assert ac_energy > 0.0, "MPC组空调累计能耗仍为0"

    rows = []
    for name, df in [
        ("定速送风", fixed),
        ("温度阈值控制", threshold),
        ("双状态预测协调调控组", mpc),
    ]:
        s = summarize(df, settings)
        rows.append({"控制策略": name, **s})
    report = pd.DataFrame(rows)
    report.to_csv(ROOT / "v20_2_48h_validation_summary.csv",
                  index=False, encoding="utf-8-sig")
    mpc.to_csv(ROOT / "v20_2_mpc_timeseries.csv",
                index=False, encoding="utf-8-sig")

    print(report.to_string(index=False))
    print(f"\nMPC空调运行时间：{ac_runtime:.3f} h")
    print(f"MPC空调累计能耗：{ac_energy:.4f} kWh")
    print("通过：MPC空调已实际参与48小时模型计算。")
    print("注意：温度与总能耗是否同时优于另外两组，须以本次CSV实算结果判定。")

if __name__ == "__main__":
    main()
