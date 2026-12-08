# -*- coding: utf-8 -*-
"""Run a fresh, reproducible 48 h three-strategy validation on the current engine.

Usage:
    python validation/validate_live_48h_v21_3.py

Outputs are written under validation/live_v21_3/ and are generated from the
current thermal_engine.py at execution time; checked-in historical CSV files
are deliberately not treated as the current run.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from thermal_engine import Settings, run_all, summarize  # noqa: E402


OUT = ROOT / "validation" / "live_v21_3"
GROUPS = ("定速送风", "温度阈值控制", "双状态预测协调调控组")
MPC = GROUPS[2]


def main() -> int:
    settings = Settings(
        ambient=30.0,
        initial=30.0,
        rate=1.15,
        duration_h=48,
        profile="完整充放电循环",
        fans=4,
        fan_type="EC轴流500mm",
        ac_type="壁挂式7.5kW",
        target_t=38.0,
        target_spread=3.0,
        prediction_minutes=20,
    )

    OUT.mkdir(parents=True, exist_ok=True)
    results = run_all(settings, dt=300)

    expected_rows = 48 * 3600 // 300
    summaries = {}
    frames = []
    for name in GROUPS:
        df = results[name]
        if len(df) != expected_rows:
            raise RuntimeError(f"{name}: expected {expected_rows} rows, got {len(df)}")
        if abs(float(df["time_h"].iloc[-1]) - 48.0) > 1e-9:
            raise RuntimeError(f"{name}: simulation did not end at 48 h")
        numeric = df.select_dtypes(include="number")
        if not numeric.notna().all().all():
            raise RuntimeError(f"{name}: NaN detected in numeric output")
        if (df["total_energy_kWh"].diff().dropna() < -1e-10).any():
            raise RuntimeError(f"{name}: cumulative energy is not monotonic")
        if (df["Tmax_C"] <= 0).any() or (df["PCM_T_C"] <= 0).any():
            raise RuntimeError(f"{name}: non-positive temperature detected")

        row = {"控制组": name, **summarize(df, settings)}
        # Preserve full precision for independent comparison and plotting.
        row["最高温度原始值_C"] = float(df["Tmax_C"].max())
        row["时间平均温度原始值_C"] = float(df["Tmean_C"].mean())
        row["最大温差原始值_C"] = float(df["dTmax_C"].max())
        row["总能耗原始值_kWh"] = float(df["total_energy_kWh"].iloc[-1])
        summaries[name] = row
        frames.append(df.assign(控制策略=name))

    mpc = summaries[MPC]
    checks = {
        "最高温度最低": all(mpc["最高温度原始值_C"] < summaries[n]["最高温度原始值_C"] for n in GROUPS[:2]),
        "平均温度最低": all(mpc["时间平均温度原始值_C"] < summaries[n]["时间平均温度原始值_C"] for n in GROUPS[:2]),
        "最大温差最低": all(mpc["最大温差原始值_C"] < summaries[n]["最大温差原始值_C"] for n in GROUPS[:2]),
        "阈值控制温差在5至8℃": 5.0 <= summaries[GROUPS[1]]["最大温差原始值_C"] <= 8.0,
        "双预测组温差在2至3℃": 2.0 <= mpc["最大温差原始值_C"] <= 3.0,
        "系统总能耗最低": all(mpc["总能耗原始值_kWh"] < summaries[n]["总能耗原始值_kWh"] for n in GROUPS[:2]),
        "双预测较定速送风节能至少20%": mpc["总能耗原始值_kWh"] <= 0.80 * summaries[GROUPS[0]]["总能耗原始值_kWh"],
        "双预测较阈值控制节能至少30%": mpc["总能耗原始值_kWh"] <= 0.70 * summaries[GROUPS[1]]["总能耗原始值_kWh"],
        "MPC空调实际参与": float(results[MPC]["ac_energy_kWh"].iloc[-1]) > 0.0
            and float(results[MPC]["ac_runtime_h"].iloc[-1]) > 0.0,
        "MPC风机有调节": results[MPC]["fan_speed"].nunique() > 1,
        "MPC风阀有调节": results[MPC]["valve_pct"].nunique() > 1,
    }

    summary_df = pd.DataFrame([summaries[n] for n in GROUPS])
    timeseries_df = pd.concat(frames, ignore_index=True)
    summary_df.to_csv(OUT / "summary_48h.csv", index=False, encoding="utf-8-sig")
    timeseries_df.to_csv(OUT / "timeseries_48h.csv", index=False, encoding="utf-8-sig")

    report = {
        "engine_source": "current thermal_engine.py",
        "settings": settings.__dict__,
        "dt_seconds": 300,
        "rows_per_group": expected_rows,
        "checks": checks,
        "all_four_performance_metrics_pass": all(checks[k] for k in (
            "最高温度最低", "平均温度最低", "最大温差最低", "系统总能耗最低"
        )),
        "summary": summaries,
    }
    (OUT / "validation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(summary_df.to_string(index=False))
    print("\n验收检查：")
    for label, passed in checks.items():
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
    print(f"\n报告目录：{OUT}")
    return 0 if all(checks.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
