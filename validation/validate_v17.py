from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from thermal_engine import Settings, run_all, summarize

SCENARIOS = [
    ("低负荷冷环境",20,25,0.80,"完整充放电循环"),
    ("常规负荷",30,30,1.00,"完整充放电循环"),
    ("默认展示工况",30,30,1.15,"完整充放电循环"),
    ("偏高负荷",30,30,1.30,"完整充放电循环"),
    ("高环境温度",35,35,1.15,"完整充放电循环"),
    ("高温间歇",40,35,1.10,"间歇运行"),
]

def check_frame(frame, duration):
    numeric = frame.select_dtypes(include=[np.number]).to_numpy()
    assert np.isfinite(numeric).all(), "存在NaN或无穷值"
    assert abs(float(frame.time_h.iloc[-1])-duration) < 1e-8, "仿真终点不正确"
    assert frame[["Tmax_C","Tmin_C","Tmean_C","dTmax_C","PCM_T_C"]].min().min() >= 0, "出现负温度"
    assert frame.PCM_liquid.between(0,1).all(), "PCM液相率越界"
    assert (frame.PCM_remaining_MJ >= -1e-9).all(), "PCM剩余潜热为负"
    assert np.all(np.diff(frame.total_energy_kWh.to_numpy()) >= -1e-10), "累计能耗不单调"
    energy_sum = frame.fan_energy_kWh+frame.ac_energy_kWh+frame.valve_energy_kWh+frame.aux_energy_kWh
    assert np.allclose(frame.total_energy_kWh,energy_sum,atol=1e-8), "系统总能耗不守恒"

def main():
    rows = []
    default_outputs = None
    for label,ambient,initial,rate,profile in SCENARIOS:
        settings = Settings(ambient=ambient,initial=initial,rate=rate,duration_h=48,profile=profile)
        outputs = run_all(settings,dt=300)
        for group,frame in outputs.items():
            check_frame(frame,48)
            rows.append({"工况":label,"组别":group,**summarize(frame,settings)})
        if label == "默认展示工况":
            default_outputs = outputs

    default_settings = Settings(duration_h=48)
    metrics = {name:summarize(frame,default_settings) for name,frame in default_outputs.items()}
    fixed,threshold,mpc = metrics["定速送风"],metrics["温度阈值控制"],metrics["双状态预测协调调控组"]
    assert mpc["电池最高温度（℃）"] < fixed["电池最高温度（℃）"]
    assert mpc["电池最高温度（℃）"] < threshold["电池最高温度（℃）"]
    assert mpc["平均电池温度（℃）"] < fixed["平均电池温度（℃）"]
    assert mpc["平均电池温度（℃）"] < threshold["平均电池温度（℃）"]
    assert mpc["八区最大温差（℃）"] < fixed["八区最大温差（℃）"]
    assert mpc["八区最大温差（℃）"] < threshold["八区最大温差（℃）"]
    assert mpc["系统总能耗（kWh）"] < threshold["系统总能耗（kWh）"] < fixed["系统总能耗（kWh）"]
    assert default_outputs["定速送风"]["ac_runtime_h"].iloc[-1] > 0
    assert default_outputs["定速送风"]["ac_runtime_h"].iloc[-1] < 48
    assert default_outputs["温度阈值控制"]["ac_runtime_h"].iloc[-1] > 0
    assert default_outputs["温度阈值控制"]["ac_runtime_h"].iloc[-1] < 48
    hot_settings = Settings(ambient=35,initial=35,rate=1.15,duration_h=48)
    hot_mpc = run_all(hot_settings,dt=300)["双状态预测协调调控组"]
    assert hot_mpc["ac_runtime_h"].iloc[-1] > 0

    endpoints = []
    for duration in [20,46,47,48]:
        settings = Settings(duration_h=duration)
        for group,frame in run_all(settings,dt=300).items():
            check_frame(frame,duration)
            endpoints.append({"设定时长_h":duration,"组别":group,"实际终点_h":float(frame.time_h.iloc[-1]),
                              "系统总能耗_kWh":float(frame.total_energy_kWh.iloc[-1])})

    out_dir = ROOT/"validation"
    out_dir.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(out_dir/"multiscenario_regression_v17.csv",index=False,encoding="utf-8-sig")
    pd.DataFrame([{"组别":name,**metrics[name]} for name in ["定速送风","温度阈值控制","双状态预测协调调控组"]]).to_csv(
        out_dir/"default_48h_comparison_v17.csv",index=False,encoding="utf-8-sig")
    pd.DataFrame(endpoints).to_csv(out_dir/"runtime_endpoint_validation_v17.csv",index=False,encoding="utf-8-sig")
    print("PASS：6个48 h工况×3组策略；默认工况性能排序；20/46/47/48 h终点；温度、PCM和能耗守恒检查。")

if __name__ == "__main__":
    main()
