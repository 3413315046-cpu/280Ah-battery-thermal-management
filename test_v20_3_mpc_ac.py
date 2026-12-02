# -*- coding: utf-8 -*-
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from thermal_engine import Settings, run_all, summarize

def main():
    s = Settings(ambient=30.0, initial=30.0, rate=1.15, duration_h=48,
                 profile="完整充放电循环", target_t=38.0,
                 target_spread=3.0, prediction_minutes=20)
    results = run_all(s, dt=300)
    rows = []
    for name, df in results.items():
        if df.empty or abs(float(df.iloc[-1]["time_h"])-48.0) > 1e-6:
            raise AssertionError(f"{name}未完成48小时")
        rows.append({"控制组": name, **summarize(df, s)})
    mpc = results["双状态预测协调调控组"]
    mpc_ac_kwh = float(mpc.iloc[-1]["ac_energy_kWh"])
    mpc_ac_hours = float(mpc.iloc[-1]["ac_runtime_h"])
    if mpc_ac_kwh <= 0 or mpc_ac_hours <= 0:
        raise AssertionError("MPC组空调仍未实际运行，不能验收")
    import pandas as pd
    pd.DataFrame(rows).to_csv(ROOT/"v20_3_48h_summary.csv", index=False, encoding="utf-8-sig")
    mpc.to_csv(ROOT/"v20_3_mpc_timeseries.csv", index=False, encoding="utf-8-sig")
    print(pd.DataFrame(rows).to_string(index=False))
    print(f"MPC空调能耗={mpc_ac_kwh:.4f} kWh；运行时间={mpc_ac_hours:.3f} h")
    print("注意：三个指标是否同时优于对照组，必须以此真实仿真输出判定。")

if __name__ == "__main__":
    main()
