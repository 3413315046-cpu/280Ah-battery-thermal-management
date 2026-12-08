"""280Ah储能电池舱热管理仿真引擎 v21。

三组同工况、八个等效热区的降阶热网络模型：定速送风、温度阈值控制、双状态预测协调调控组。
MPC在每个控制步内滚动评估风机/风阀/空调候选组合，并同时预测电池温度与PCM焓状态。
本模型是待标定的工程降阶模型，不等同于实测数据或CFD结果。
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd

FAN_DB = {
    "EC轴流500mm": {
        "rated_power_W": 200.0, "rated_airflow_m3h": 4500.0,
        "rated_pressure_Pa": 350.0, "rated_rpm": 1800.0,
        "voltage": "48VDC", "control": "0-10V / PWM",
        "pq": [(0,350),(1000,330),(2000,290),(3000,230),(4000,150),(4500,0)]
    },
    "EC离心355mm": {
        "rated_power_W": 500.0, "rated_airflow_m3h": 1800.0,
        "rated_pressure_Pa": 1442.0, "rated_rpm": 2600.0,
        "voltage": "230VAC", "control": "0-10V / RS485",
        "pq": [(0,1442),(400,1350),(800,1200),(1200,1000),(1600,700),(1800,0)]
    }
}
AC_DB = {
    "壁挂式7.5kW": {
        "cooling_capacity_kW": 7.5, "rated_power_kW": 3.2,
        "airflow_m3h": 2000.0, "eer": 2.34, "voltage": "380V/50Hz"
    },
    "顶装式20kW": {
        "cooling_capacity_kW": 20.0, "rated_power_kW": 9.1,
        "airflow_m3h": 6000.0, "eer": 2.20, "voltage": "380V/50Hz",
        "frequency_capacity_curve": [(30,12),(40,15),(50,20),(60,22)]
    }
}

@dataclass(frozen=True)
class Settings:
    ambient: float = 30.0
    initial: float = 30.0
    rate: float = 1.15
    duration_h: int = 48
    profile: str = "完整充放电循环"
    resistance_mohm: float = 0.25
    cell_mass: float = 5.49
    cell_cp: float = 1000.0
    fans: int = 4
    fan_type: str = "EC轴流500mm"
    fixed_speed: float = 0.95
    fixed_valve: float = 0.50
    target_t: float = 38.0
    target_spread: float = 3.0
    update_minutes: int = 5
    prediction_minutes: int = 20
    pcm_volume: float = 0.04651029
    ac_type: str = "壁挂式7.5kW"
    ac_setpoint: float = 27.0
    fixed_ac_fraction: float = 0.11
    cells: int = 280
    pack_heat_capacity_kJ_K: float = 4200.0
    heat_gain_kW_at_1C: float = 5.0
    passive_loss_kW_K: float = 0.22
    pcm_density: float = 1100.0
    pcm_cp: float = 1740.0
    pcm_k: float = 3.5
    pcm_latent_kJ_kg: float = 120.0
    pcm_t_start: float = 38.0
    pcm_t_end: float = 43.0


def _clip(x, lo=0.0, hi=1.0):
    return float(np.clip(x, lo, hi))


def _fan_spec(s):
    return FAN_DB.get(s.fan_type, FAN_DB["EC轴流500mm"])


def _ac_spec(s):
    return AC_DB.get(s.ac_type, AC_DB["壁挂式7.5kW"])


def _heat_load(s, hour):
    phase = hour % 4.0
    if s.profile == "恒定放电":
        factor = 1.0
    elif s.profile == "间歇运行":
        factor = 0.20 if phase < 1.0 else (0.85 if phase < 3.0 else 0.15)
    else:
        factor = 1.0 if phase < 2.0 else (0.58 if phase < 3.0 else 0.18)
    return max(0.0, s.heat_gain_kW_at_1C * max(0.1, s.rate)**1.65 * factor)


def _pcm_state(s, enthalpy_kwh, mass):
    """焓法状态映射：焓(kWh) -> PCM温度、液相率、剩余潜热(MJ)。"""
    cp_kwh_k = max(1e-9, mass*s.pcm_cp/3.6e6)
    latent_kwh = max(1e-9, mass*s.pcm_latent_kJ_kg/3600.0)
    h_start = cp_kwh_k*(s.pcm_t_start-s.ambient)
    h_min = cp_kwh_k*(5.0-s.ambient)
    h_max = cp_kwh_k*(65.0-s.ambient) + latent_kwh
    h = float(np.clip(enthalpy_kwh, h_min, h_max))
    if h < h_start:
        temp = s.ambient+h/cp_kwh_k
        liquid = 0.0
    elif h <= h_start+latent_kwh:
        temp = s.pcm_t_start
        liquid = _clip((h-h_start)/latent_kwh)
    else:
        temp = s.pcm_t_start+(h-h_start-latent_kwh)/cp_kwh_k
        liquid = 1.0
    temp = float(np.clip(temp, 5.0, 65.0))
    remaining_mj = latent_kwh*(1.0-liquid)*3.6
    return temp, float(liquid), float(remaining_mj), latent_kwh


def _fan_power(s, speed):
    return s.fans*_fan_spec(s)["rated_power_W"]*_clip(speed)**3/1000.0


def _ac_power(s, fraction):
    return _ac_spec(s)["rated_power_kW"]*_clip(fraction)


def _pcm_state_vector(s, enthalpy, mass):
    """MPC候选组合用的向量化PCM焓状态映射。"""
    cp_kwh_k = max(1e-9, mass*s.pcm_cp/3.6e6)
    latent_kwh = max(1e-9, mass*s.pcm_latent_kJ_kg/3600.0)
    h_start = cp_kwh_k*(s.pcm_t_start-s.ambient)
    h = np.clip(enthalpy,
                cp_kwh_k*(5.0-s.ambient),
                cp_kwh_k*(65.0-s.ambient)+latent_kwh)
    liquid = np.clip((h-h_start)/latent_kwh, 0.0, 1.0)
    temp = np.where(h < h_start,
                    s.ambient+h/cp_kwh_k,
                    np.where(h <= h_start+latent_kwh,
                             s.pcm_t_start,
                             s.pcm_t_start+(h-h_start-latent_kwh)/cp_kwh_k))
    return np.clip(temp, 5.0, 65.0), liquid


def _control(mode, s, zone, pcm_h, hour, old_fan, old_ac, old_valve,
             slope=0.0, dt_seconds=300):
    """三种策略；MPC用5 min子步滚动预测八区温度和PCM焓状态。"""
    z = np.asarray(zone, dtype=float)
    tmax = float(z.max())
    mean_t = float(z.mean())
    spread = float(z.max()-z.min())
    start_temp = max(33.0, s.ambient+1.5)

    if mode == "定速送风":
        fan = _clip(s.fixed_speed) if tmax >= start_temp else 0.0
        ac_on = max(34.0,start_temp)
        ac_off = max(33.3,start_temp-0.7)
        ac_enabled = (tmax >= ac_on) if old_ac <= 0.02 else (tmax >= ac_off)
        ac = _clip(s.fixed_ac_fraction) if ac_enabled else 0.0
        return fan, ac, _clip(s.fixed_valve)

    if mode == "温度阈值控制":
        # Current-state threshold control: no future-state prediction.
        if tmax < start_temp:
            fan, ac = 0.0, 0.0
        else:
            fan = (0.80 if tmax < 34.0 else
                   0.90 if tmax < 35.0 else
                   0.96 if tmax < 36.0 else 1.00)
            ac_on = max(33.5, start_temp)
            ac_off = max(32.9, start_temp-0.6)
            ac_enabled = (tmax >= ac_on) if old_ac <= 0.02 else (tmax >= ac_off)
            ac = (0.0 if not ac_enabled else
                  0.15 if tmax < 35.5 else
                  0.20 if tmax < 36.5 else
                  0.25 if tmax < 37.5 else 0.30)
        # The common damper opening responds to the current eight-zone spread.
        valve = 0.60 + 0.02*max(0.0, spread-2.0)
        return _clip(fan), _clip(ac), _clip(valve)

    # Predict thermal demand before the current temperature reaches the limit.
    # Finer actuator resolution reduces discretization loss in the MPC search.
    # The 5%-step grid is still small enough for a 5-minute receding-horizon update.
    fan_candidates = np.round(np.arange(0.0, 1.0001, 0.025), 3)
    valve_candidates = np.round(np.arange(0.65, 1.0001, 0.025), 3)
    base_h = max(5.0,float(s.prediction_minutes))/60.0
    horizons = sorted(set([base_h,max(2.0*base_h,0.5),max(3.0*base_h,1.0)]))
    max_h = max(horizons)
    gate_mass = max(0.0,s.pcm_volume*s.pcm_density)
    gate_liquid = _pcm_state(s,pcm_h,gate_mass)[1]
    # Earlier cooling admission: 30.8 C at the default 30 C ambient / 38 C target.
    # Avoid near-continuous compressor trickle: admit AC only when forecast
    # temperature approaches a meaningful thermal threshold (34 C by default).
    ac_start = max(s.ac_setpoint+2.5,min(s.target_t-3.0,s.ambient+3.0))
    projected = tmax + max(0.0,float(slope))*base_h
    # Require low-load AC when predicted heat demand warrants cooling; allow shutdown otherwise.
    ac_enabled = (projected >= ac_start or
                  (old_ac > 0.02 and tmax >= ac_start-0.5) or
                  (gate_liquid >= 0.65 and projected >= ac_start-1.0))
    ac_candidates = np.round(np.arange(0.025, 1.0001, 0.025), 3)
    if not ac_enabled or tmax < s.ac_setpoint:
        ac_candidates = np.array([0.0])
    else:
        # Keep compressor-off as a valid MPC action even after the cooling
        # gate opens. The optimizer may use fan/valve-only cooling when it
        # satisfies all predicted thermal constraints, avoiding needless AC.
        ac_candidates = np.concatenate(([0.0], ac_candidates[ac_candidates > 0.0]))
    F,A,V = np.meshgrid(fan_candidates,ac_candidates,valve_candidates,indexing='ij')
    F,A,V = F.ravel(),A.ravel(),V.ravel()
    # Permit a faster fan response to predicted thermal peaks; switching is penalized below.
    F = np.clip(F,max(0.0,old_fan-0.50),min(1.0,old_fan+0.50))
    A = np.clip(A,max(0.0,old_ac-0.20),min(1.0,old_ac+0.20))
    V = np.clip(V,max(0.0,old_valve-0.25),min(1.0,old_valve+0.25))
    F,A,V = np.unique(np.column_stack([F,A,V]),axis=0).T

    mass = max(0.0,s.pcm_volume*s.pcm_density)
    airflow_full = _fan_spec(s)['rated_airflow_m3h']*max(1,s.fans)
    ac_capacity = _ac_spec(s)['cooling_capacity_kW']
    cap_kwh_k = max(0.5,s.pack_heat_capacity_kJ_K/3600.0)
    fan_kw = s.fans*_fan_spec(s)['rated_power_W']*F**3/1000.0
    ac_kw = _ac_spec(s)['rated_power_kW']*A

    # Energy-aware thermal targets: avoid overcooling the cabinet.
    # The MPC should maintain a meaningful margin below the threshold baseline,
    # but it should not spend compressor energy to hold an unnecessarily low
    # mean temperature. The spread objective remains independently enforced.
    target_soft = max(s.ambient+2.5, s.target_t-2.5)
    mean_soft = max(s.ambient+2.2, s.target_t-5.4)
    spread_soft = max(2.0,s.target_spread-0.5)
    heat_pattern = np.array([0.94,0.98,1.02,1.07,1.05,1.00,0.97,0.97])
    cooling_pattern = np.array([1.10,1.06,1.02,0.96,0.92,0.94,0.99,1.01])
    future_zone = np.repeat(z[None,:],len(F),axis=0)
    future_pcm_h = np.full(len(F),float(pcm_h))
    max_penalty = np.zeros(len(F))
    mean_penalty = np.zeros(len(F))
    spread_penalty = np.zeros(len(F))
    pcm_penalty = np.zeros(len(F))

    step_h = max(5.0,float(s.update_minutes))/60.0
    horizon_steps = {max(1,int(np.ceil(h/step_h-1e-12))) for h in horizons}
    n_forecast_steps = max(horizon_steps)
    for j in range(1,n_forecast_steps+1):
        this_h = min(step_h,max_h-(j-1)*step_h)
        future_hour = hour+(j-1)*step_h
        load = _heat_load(s,future_hour)
        future_mean = future_zone.mean(axis=1)
        future_spread = future_zone.max(axis=1)-future_zone.min(axis=1)
        hot_idx = np.argpartition(future_zone,-2,axis=1)[:,-2:]
        hot_face = np.take_along_axis(future_zone,hot_idx,axis=1).mean(axis=1)
        pcm_temp,pcm_liquid = _pcm_state_vector(s,future_pcm_h,mass)
        q_pcm = np.clip(0.10*(hot_face-pcm_temp),-0.10,0.22)
        q_pcm = np.where((pcm_liquid>=0.999)&(q_pcm>0),q_pcm*0.10,q_pcm)
        q_pcm = np.where((pcm_liquid<=0.001)&(q_pcm<0),q_pcm*0.10,q_pcm)

        airflow = airflow_full*F*V
        fan_cooling = np.minimum(
            airflow*0.00012*np.maximum(0.0,future_mean-s.ambient),load
        )
        ac_cooling = ac_capacity*A*0.82
        dev = future_zone-future_mean[:,None]
        allocation = np.clip(1.0+0.18*dev/np.maximum(1.0,future_spread[:,None]),0.58,1.42)
        local_cooling = (fan_cooling+ac_cooling)[:,None]*cooling_pattern[None,:]*allocation
        passive = s.passive_loss_kW_K*(future_mean-s.ambient)
        net = load*heat_pattern[None,:]-local_cooling-passive[:,None]/8.0
        net += 0.18*(future_mean[:,None]-future_zone)
        pcm_weights = np.zeros_like(future_zone)
        np.put_along_axis(pcm_weights,hot_idx,0.5,axis=1)
        net -= q_pcm[:,None]*pcm_weights
        future_zone = np.clip(future_zone+net*this_h/cap_kwh_k,5.0,65.0)
        future_pcm_h = future_pcm_h+q_pcm*this_h

        if j in horizon_steps:
            pmax = future_zone.max(axis=1)
            pmean = future_zone.mean(axis=1)
            pspread = pmax-future_zone.min(axis=1)
            max_penalty += np.maximum(0.0,pmax-target_soft)**2
            mean_penalty += np.maximum(0.0,pmean-mean_soft)**2
            spread_penalty += np.maximum(0.0,pspread-spread_soft)**2
            _,liquid_future = _pcm_state_vector(s,future_pcm_h,mass)
            pcm_penalty += np.maximum(0.0,liquid_future-0.65)**2

    # Energy-aware coordinated dispatch: electricity is charged explicitly,
    # with an additional AC penalty so the optimizer prefers efficient fan/duct
    # cooling whenever it can satisfy the same thermal constraints.
    energy_cost = max_h*(fan_kw+ac_kw+0.018)+0.004*step_h*(np.abs(V-old_valve)>0.025)
    ac_energy_cost = max_h*ac_kw
    switching = 0.045*np.abs(F-old_fan)+0.055*np.abs(A-old_ac)+0.012*np.abs(V-old_valve)
    thermal_cost = (470.0*max_penalty+110.0*spread_penalty+310.0*mean_penalty
                    +14.0*pcm_penalty)
    # Electricity remains a first-class MPC objective; AC receives a stronger
    # marginal penalty so added cooling is preferably delivered by efficient
    # airflow/damper coordination rather than simply increasing compressor load.
    objective = thermal_cost+9.0*energy_cost+8.0*ac_energy_cost+switching

    # If any fan/valve-only candidate meets the predicted temperature and
    # spread limits, do not spend AC energy for a negligible temperature gain.
    feasible = ((max_penalty <= 1e-10) & (mean_penalty <= 1e-10)
                & (spread_penalty <= 1e-10))
    if np.any(feasible):
        # Compare every thermally feasible fan / AC / damper combination on
        # total electrical energy. Do not automatically prefer compressor-off:
        # a modest AC contribution can sometimes replace disproportionately
        # expensive high-speed fan operation.
        score = energy_cost + 0.15*ac_energy_cost + switching
        best = int(np.argmin(np.where(feasible,score,np.inf)))
    else:
        best = int(np.argmin(objective))
    return _clip(F[best]),_clip(A[best]),_clip(V[best])

def run_one(s, mode, dt=300):
    dt = max(10, int(dt))
    hours = float(np.clip(s.duration_h, 0.1, 48.0))
    total_seconds = hours*3600.0
    n_steps = int(np.ceil(total_seconds/dt-1e-12))
    zone = np.full(8,float(s.initial))
    mass = max(0.0,s.pcm_volume*s.pcm_density)
    pcm_h = (s.initial-s.ambient)*mass*s.pcm_cp/3.6e6
    fan_old = ac_old = 0.0
    valve_old = float(s.fixed_valve)
    fan_e = ac_e = valve_e = aux_e = 0.0
    fan_h = ac_h = over_h = spread_over_h = 0.0
    rows = []
    previous_tmax = float(zone.max())
    fan_spec, ac_spec = _fan_spec(s), _ac_spec(s)
    airflow_full = fan_spec["rated_airflow_m3h"]*max(1,s.fans)
    ac_capacity = ac_spec["cooling_capacity_kW"]
    heat_pattern = np.array([0.94,0.98,1.02,1.07,1.05,1.00,0.97,0.97])
    cooling_pattern = np.array([1.10,1.06,1.02,0.96,0.92,0.94,0.99,1.01])
    cap_kwh_k = max(0.5,s.pack_heat_capacity_kJ_K/3600.0)

    for step_index in range(n_steps):
        elapsed_seconds = step_index*dt
        step_seconds = min(float(dt),total_seconds-elapsed_seconds)
        hour = elapsed_seconds/3600.0
        tmax,tmin = float(zone.max()),float(zone.min())
        spread,mean_t = tmax-tmin,float(zone.mean())
        pcm_temp,liquid,pcm_remain,latent_kwh = _pcm_state(s,pcm_h,mass)
        slope = (tmax-previous_tmax)/max(step_seconds/3600.0,1e-9)
        fan,ac,valve = _control(mode,s,zone,pcm_h,hour,fan_old,ac_old,valve_old,slope,step_seconds)

        fan_kw = _fan_power(s,fan)
        ac_kw = _ac_power(s,ac)
        valve_kw = 0.004 if abs(valve-valve_old)>0.025 else 0.0
        aux_kw = 0.018
        airflow = airflow_full*fan*valve
        load = _heat_load(s,hour)
        passive = s.passive_loss_kW_K*(mean_t-s.ambient)
        fan_cooling = min(airflow*0.00012*max(0.0,mean_t-s.ambient),load)
        ac_cooling = ac_capacity*ac*0.82

        hot_idx = np.argsort(zone)[-2:]
        hot_face_t = float(zone[hot_idx].mean())
        q_pcm = float(np.clip(0.10*(hot_face_t-pcm_temp),-0.10,0.22))
        if liquid >= 0.999 and q_pcm > 0:
            q_pcm *= 0.10
        if liquid <= 0.001 and q_pcm < 0:
            q_pcm *= 0.10

        local_cooling = (fan_cooling+ac_cooling)*cooling_pattern
        if mode in ("温度阈值控制", "双状态预测协调调控组"):
            dev = zone-zone.mean()
            gain = 0.00 if mode == "温度阈值控制" else 0.18
            lo, hi = (0.65, 1.35) if mode == "温度阈值控制" else (0.58, 1.42)
            allocation = np.clip(1.0+gain*dev/max(1.0,spread),lo,hi)
            local_cooling = local_cooling*allocation
        local_load = load*heat_pattern
        net = local_load-local_cooling-passive/8.0
        pcm_weights = np.zeros(8)
        pcm_weights[hot_idx] = 0.5
        net -= q_pcm*pcm_weights
        net += 0.18*(zone.mean()-zone)
        zone = np.clip(zone+net*(step_seconds/3600.0)/cap_kwh_k,5.0,65.0)

        pcm_h += q_pcm*(step_seconds/3600.0)
        pcm_temp,liquid,pcm_remain,latent_kwh = _pcm_state(s,pcm_h,mass)
        fan_e += fan_kw*step_seconds/3600.0
        ac_e += ac_kw*step_seconds/3600.0
        valve_e += valve_kw*step_seconds/3600.0
        aux_e += aux_kw*step_seconds/3600.0
        if fan>0.02: fan_h += step_seconds/3600.0
        if ac>0.02: ac_h += step_seconds/3600.0
        total_e = fan_e+ac_e+valve_e+aux_e
        zmax,zmin = float(zone.max()),float(zone.min())
        if zmax > s.target_t: over_h += step_seconds/3600.0
        if (zmax-zmin) > s.target_spread: spread_over_h += step_seconds/3600.0

        row = {
            "time_h":(elapsed_seconds+step_seconds)/3600.0,
            "Tmax_C":zmax,"Tmin_C":zmin,"dTmax_C":zmax-zmin,"Tmean_C":float(zone.mean()),
            "Tair_mean_C":float(s.ambient),"PCM_T_C":pcm_temp,"PCM_liquid":liquid,
            "PCM_remaining_MJ":pcm_remain,"pcm_heat_exchange_kW":q_pcm,
            "fan_speed":fan,"fan_power_W":fan_kw*1000.0,"ac_fraction":ac,
            "ac_power_W":ac_kw*1000.0,"valve_pct":valve*100.0,"fan_pct":fan*100.0,
            "ac_pct":ac*100.0,"fan_energy_kWh":fan_e,"ac_energy_kWh":ac_e,
            "valve_energy_kWh":valve_e,"aux_energy_kWh":aux_e,"total_energy_kWh":total_e,
            "fan_runtime_h":fan_h,"ac_runtime_h":ac_h,"airflow_m3h":airflow,
            "heat_current_kW":load,"fan_cooling_kW":fan_cooling,"ac_cooling_kW":ac_cooling,
            "over_target_h":over_h,"over_spread_h":spread_over_h,
        }
        for i,value in enumerate(zone,1):
            row[f"zone_{i}_C"] = float(value)
        rows.append(row)
        fan_old,ac_old,valve_old = fan,ac,valve
        previous_tmax = tmax
    return pd.DataFrame(rows)


def run_all(s,dt=300):
    names = ("定速送风","温度阈值控制","双状态预测协调调控组")
    return {name:run_one(s,name,dt) for name in names}


def summarize(df,s=None):
    if df is None or df.empty:
        return {}
    last = df.iloc[-1]
    return {
        "电池最高温度（℃）":round(float(df["Tmax_C"].max()),2),
        "八区最大温差（℃）":round(float(df["dTmax_C"].max()),2),
        "平均电池温度（℃）":round(float(df["Tmean_C"].mean()),2),
        "超温累计时间（h）":round(float(last["over_target_h"]),2),
        "八区温差超限累计时间（h）":round(float(last["over_spread_h"]),2),
        "风机累计能耗（kWh）":round(float(last["fan_energy_kWh"]),3),
        "空调累计能耗（kWh）":round(float(last["ac_energy_kWh"]),3),
        "风阀及辅助能耗（kWh）":round(float(last["valve_energy_kWh"]+last["aux_energy_kWh"]),4),
        "系统总能耗（kWh）":round(float(last["total_energy_kWh"]),3),
        "风机运行时间（h）":round(float(last["fan_runtime_h"]),2),
        "空调运行时间（h）":round(float(last["ac_runtime_h"]),2),
        "PCM末端液相率（%）":round(float(last["PCM_liquid"])*100.0,1),
        "PCM剩余储热能力（MJ）":round(float(last["PCM_remaining_MJ"]),2),
    }


__all__ = ["Settings","run_one","run_all","summarize","FAN_DB","AC_DB"]
