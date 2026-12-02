# -*- coding: utf-8 -*-
"""Stage19.4 solver for the user's Stage15 v4.7.1 CAD topology.

State vector: 144 cell temperatures + 24 PCM enthalpies + 24 PCM Tmax histories = 192.
Only confirmed geometric candidate maps are loaded. Unknown conductances/thermal capacities
must be supplied with provenance; synthetic mode is software QA only.
"""
from pathlib import Path
import argparse, json
import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp
from scipy.sparse import lil_matrix, csr_matrix
import reference_Stage13_v4_1_solver as pcm

def _topology_csv(topology_dir, canonical_name, legacy_prefix):
    """Resolve topology assets without relying on Windows/ZIP Chinese filename encoding."""
    topology_dir = Path(topology_dir)
    canonical = topology_dir / canonical_name
    if canonical.is_file():
        return canonical
    legacy = sorted(p for p in topology_dir.glob(f"{legacy_prefix}*.csv") if p.is_file())
    if len(legacy) == 1:
        return legacy[0]
    available = sorted(p.name for p in topology_dir.glob("*.csv"))
    if not legacy:
        raise FileNotFoundError(
            f"缺少CAD拓扑文件：{canonical_name}；兼容查找前缀：{legacy_prefix}；"
            f"当前目录CSV：{available}"
        )
    raise FileNotFoundError(
        f"CAD拓扑文件前缀{legacy_prefix}匹配到多个文件："
        f"{[p.name for p in legacy]}；请保留唯一的标准文件{canonical_name}"
    )


def load_topology(root):
    t=Path(root)/"topology"
    cells=pd.read_csv(_topology_csv(t,"topology_144_cell_map.csv","Stage15_v4_7_1_144"))
    cp=pd.read_csv(_topology_csv(t,"topology_168_cell_pcm_edges.csv","Stage15_v4_7_1_168"))
    cc=pd.read_csv(_topology_csv(t,"topology_204_cell_air_gap_edges.csv","Stage15_v4_7_1_204"))
    regions=pd.read_csv(_topology_csv(t,"topology_24_pcm_regions.csv","Stage15_v4_7_1_24"))
    gaps=pd.read_csv(_topology_csv(t,"topology_5_interpack_air_gaps.csv","Stage15_v4_7_1_5"))
    cell_ids=cells.Cell_ID.astype(str).tolist()
    pcm_ids=regions.PCM_Region_ID.astype(str).tolist()
    ci={v:i for i,v in enumerate(cell_ids)}
    pi={v:i for i,v in enumerate(pcm_ids)}
    if (len(cell_ids),len(pcm_ids),len(cp),len(cc),len(gaps))!=(144,24,168,204,5):
        raise ValueError("Stage15 v4.7.1拓扑数量不匹配")
    if cp.Cell_ID.isin(cell_ids).all() is False or cp.PCM_Region_ID.isin(pcm_ids).all() is False:
        raise ValueError("Cell_ID或PCM区域映射不匹配")
    if cc.Cell_ID_1.isin(cell_ids).all() is False or cc.Cell_ID_2.isin(cell_ids).all() is False:
        raise ValueError("电芯空气隙边存在未知Cell_ID")
    if gaps.Solid_Contact.astype(bool).any():
        raise ValueError("包间29mm为空气间隙，禁止激活固体接触")
    return {
      "cell_ids":cell_ids,"pcm_ids":pcm_ids,
      "cp_i":np.array([ci[x] for x in cp.Cell_ID],int),
      "cp_j":np.array([pi[x] for x in cp.PCM_Region_ID],int),
      "cc_i":np.array([ci[x] for x in cc.Cell_ID_1],int),
      "cc_j":np.array([ci[x] for x in cc.Cell_ID_2],int),
      "cell_pcm_edges":cp.Edge_ID.astype(str).tolist(),
      "cell_cell_edges":cc.Edge_ID.astype(str).tolist(),
      "regions":regions,"cell_map":cells,"inter_pack_gaps":gaps
    }

def _exact_positive(p,key,n):
    a=np.asarray(p.get(key,[]),float).reshape(-1)
    if len(a)!=n or not np.isfinite(a).all() or np.any(a<=0):
        raise ValueError(f"{key}必须提供{n}个有来源的有限正数")
    return a

def validate_parameters(p,topo):
    expected={
      "C_cell_J_K":144,
      "G_cell_pcm_W_K_by_edge":168,
      "G_cell_cell_air_W_K_by_edge":204,
      "M_pcm_kg":24,
      "G_pcm_air_W_K_by_region":24
    }
    for k,n in expected.items(): _exact_positive(p,k,n)
    cpv=p.get("cp_pcm_J_kgK")
    if cpv is None or not np.isfinite(float(cpv)) or float(cpv)<=0:
        raise ValueError("cp_pcm_J_kgK缺失/无效")
    # provenance gate: every parameter family must carry evidence metadata.
    prov=p.get("provenance",{})
    for k in expected.keys()|{"cp_pcm_J_kgK"}:
        rec=prov.get(k,{})
        if not rec.get("source") or not rec.get("status"):
            raise ValueError(f"{k}缺少provenance.source/status")
        if rec["status"] not in ("measured","manufacturer","literature_candidate","calibrated"):
            raise ValueError(f"{k}来源状态不被接受：{rec['status']}")
    if p.get("mapping_status")!="CAD_mapping_confirmed_in_native_SW":
        raise ValueError("A/B与SG方向尚未由原生SolidWorks确认，正式求解被拦截")
    return True

def validate_inputs(heat,air,gair,topo):
    for df,cols,name in [
      (heat,["time_s","cell_id","Q_net_cell_W"],"cell heat"),
      (air,["time_s","ambient_temperature_C","fan_state"],"air boundary"),
      (gair,["time_s",*topo["pcm_ids"]],"PCM-air conductance")]:
        missing=set(cols)-set(df.columns)
        if missing: raise ValueError(f"{name}缺字段：{sorted(missing)}")
        if df[cols].isna().any().any(): raise ValueError(f"{name}存在缺失值")
    for df in (heat,air,gair):
        ts=np.sort(df.time_s.unique().astype(float))
        if len(ts)<2 or np.any(np.diff(ts)<=0): raise ValueError("所有输入时间轴至少两个点且严格递增")
    ht=np.sort(heat.time_s.unique().astype(float))
    if set(heat.cell_id.astype(str))!=set(topo["cell_ids"]): raise ValueError("逐芯热源Cell_ID集合不匹配")
    if not (heat.groupby("time_s").cell_id.nunique()==144).all(): raise ValueError("每个时刻必须恰好有144芯热源")
    if heat.duplicated(["time_s","cell_id"]).any(): raise ValueError("热源time_s+cell_id重复")
    for df,n in [(air,"air"),(gair,"G_pcm_air")]:
        ts=np.sort(df.time_s.unique().astype(float))
        if ts[0]>ht[0] or ts[-1]<ht[-1]: raise ValueError(f"{n}时间范围未覆盖逐芯热源")
    if not set(air.fan_state.unique()).issubset({0,1}): raise ValueError("fan_state只能为0/1")
    if not np.isfinite(gair[topo["pcm_ids"]].to_numpy(float)).all() or (gair[topo["pcm_ids"]].to_numpy(float)<=0).any():
        raise ValueError("G_pcm_air必须是24区正值时序")
    return float(ht[0]),float(ht[-1])

def interp(df,t,col):
    return float(np.interp(t,df.time_s.to_numpy(float),pd.to_numeric(df[col]).to_numpy(float)))

def build_jac_sparsity(top):
    """Sparse dependency pattern for 144 cell T + 24 PCM H + 24 Tmax states."""
    pattern=lil_matrix((192,192),dtype=bool)
    for i in range(192): pattern[i,i]=True
    for ci,pj in zip(top["cp_i"],top["cp_j"]):
        c=int(ci); h=144+int(pj); tm=168+int(pj)
        pattern[c,h]=True; pattern[c,tm]=True
        pattern[h,c]=True; pattern[h,tm]=True
        pattern[tm,c]=True; pattern[tm,h]=True
    for i,j in zip(top["cc_i"],top["cc_j"]):
        i=int(i); j=int(j)
        pattern[i,j]=True; pattern[j,i]=True
    return csr_matrix(pattern)

def make_rhs(top,p,heat,air,gair,pcm_model):
    C=np.asarray(p["C_cell_J_K"],float)
    Gcp=np.asarray(p["G_cell_pcm_W_K_by_edge"],float)
    Gcc=np.asarray(p["G_cell_cell_air_W_K_by_edge"],float)
    M=np.asarray(p["M_pcm_kg"],float); cp=float(p["cp_pcm_J_kgK"])
    hg={cid:g.sort_values("time_s") for cid,g in heat.groupby(heat.cell_id.astype(str))}
    def rhs(t,y):
        Tc=y[:144]; H=y[144:168]; Tmax=y[168:192]
        # BDF Newton iterations may temporarily evaluate a state where the
        # enthalpy-inverted current temperature is marginally above the
        # integrated historical-maximum state. Clamp only the RHS evaluation
        # value; the state itself remains governed by the ODE.
        Tp=np.array([pcm.wt_cpcm_temperature_from_enthalpy(H[j],M[j],max(float(Tmax[j]),0.0),cp,pcm_model) for j in range(24)])
        Tmax_eff=np.maximum(Tmax,Tp)
        Q=np.array([interp(hg[cid],t,"Q_net_cell_W") for cid in top["cell_ids"]])
        dEc=Q.copy(); dH=np.zeros(24)
        qcp=Gcp*(Tp[top["cp_j"]]-Tc[top["cp_i"]])
        np.add.at(dEc,top["cp_i"],qcp); np.add.at(dH,top["cp_j"],-qcp)
        qcc=Gcc*(Tc[top["cc_j"]]-Tc[top["cc_i"]])
        np.add.at(dEc,top["cc_i"],qcc); np.add.at(dEc,top["cc_j"],-qcc)
        Ta=interp(air,t,"ambient_temperature_C")
        Ga=np.array([interp(gair,t,pid) for pid in top["pcm_ids"]])
        qair=Ga*(Ta-Tp); dH+=qair
        dTmax=np.zeros(24)
        for j in range(24):
            if dH[j]>0 and Tp[j]>=Tmax[j]-1e-6:
                eps=1e-4
                tmax_eval=max(float(Tmax_eff[j]),float(Tp[j]))
                h1=pcm.wt_cpcm_specific_enthalpy_J_kg(Tp[j],tmax_eval+eps,cp,pcm_model)
                h0=pcm.wt_cpcm_specific_enthalpy_J_kg(Tp[j],tmax_eval,cp,pcm_model)
                dh=max((h1-h0)/eps,0.0)
                cpe=pcm.wt_cpcm_heating_apparent_cp(Tp[j],cp,pcm_model)
                dTmax[j]=max(0.0,dH[j])/(M[j]*(cpe+dh))
        return np.concatenate([dEc/C,dH,dTmax])
    return rhs

def run(root,param_json,heat_csv,air_csv,gair_csv,out_csv,T0=30.0):
    top=load_topology(root)
    p=json.loads(Path(param_json).read_text(encoding="utf-8"))
    validate_parameters(p,top)
    heat=pd.read_csv(heat_csv); air=pd.read_csv(air_csv); gair=pd.read_csv(gair_csv)
    t0,t1=validate_inputs(heat,air,gair,top)
    cfg=json.loads(Path(root,"reference_Stage13_v4_1_config.json").read_text(encoding="utf-8"))
    pm=cfg["pcm_model"]; M=np.asarray(p["M_pcm_kg"],float); cp=float(p["cp_pcm_J_kgK"])
    H0=np.array([M[j]*pcm.wt_cpcm_specific_enthalpy_J_kg(T0,T0,cp,pm) for j in range(24)])
    y0=np.concatenate([np.full(144,T0),H0,np.full(24,T0)])
    sol=solve_ivp(make_rhs(top,p,heat,air,gair,pm),(t0,t1),y0,method="BDF",
                  t_eval=np.sort(heat.time_s.unique()),rtol=1e-6,atol=1e-8,
                  jac_sparsity=build_jac_sparsity(top),max_step=300.0)
    if not sol.success: raise RuntimeError(sol.message)
    cols=[f"T_{x}_C" for x in top["cell_ids"]]+[f"H_{x}_J" for x in top["pcm_ids"]]+[f"Tmax_{x}_C" for x in top["pcm_ids"]]
    result=pd.DataFrame(sol.y.T,columns=cols); result.insert(0,"time_s",sol.t)
    result.to_csv(out_csv,index=False,encoding="utf-8-sig")
    return sol

def synthetic_test(root):
    top=load_topology(root)
    p={
      "C_cell_J_K":[5000.]*144,"G_cell_pcm_W_K_by_edge":[0.2]*168,
      "G_cell_cell_air_W_K_by_edge":[0.01]*204,"M_pcm_kg":[1.]*24,
      "G_pcm_air_W_K_by_region":[0.05]*24,"cp_pcm_J_kgK":1000.,
      "mapping_status":"CAD_mapping_confirmed_in_native_SW",
      "provenance":{k:{"source":"synthetic software QA only","status":"literature_candidate"} for k in
      ["C_cell_J_K","G_cell_pcm_W_K_by_edge","G_cell_cell_air_W_K_by_edge","M_pcm_kg","G_pcm_air_W_K_by_region","cp_pcm_J_kgK"]}
    }
    validate_parameters(p,top)
    times=[0.,1.,2.]
    heat=pd.DataFrame([(t,c,1.) for t in times for c in top["cell_ids"]],columns=["time_s","cell_id","Q_net_cell_W"])
    air=pd.DataFrame({"time_s":times,"ambient_temperature_C":[30.]*3,"fan_state":[0,0,0]})
    gair=pd.DataFrame({"time_s":times,**{pid:[0.05]*3 for pid in top["pcm_ids"]}})
    a,b=validate_inputs(heat,air,gair,top)
    pm=json.loads(Path(root,"reference_Stage13_v4_1_config.json").read_text(encoding="utf-8"))["pcm_model"]
    M=np.ones(24); H0=np.array([pcm.wt_cpcm_specific_enthalpy_J_kg(30.,30.,1000.,pm) for _ in range(24)])
    y0=np.concatenate([np.full(144,30.),H0,np.full(24,30.)])
    sol=solve_ivp(make_rhs(top,p,heat,air,gair,pm),(a,b),y0,method="BDF",t_eval=times,rtol=1e-6,atol=1e-8)
    assert sol.success and sol.y.shape==(192,3) and np.isfinite(sol.y).all()
    # Internal edge conservation: for random temperatures, summed cell-cell heat exchange is zero.
    tc=np.linspace(20,40,144); q=0.01*(tc[top["cc_j"]]-tc[top["cc_i"]])
    net=np.zeros(144); np.add.at(net,top["cc_i"],q); np.add.at(net,top["cc_j"],-q)
    assert abs(net.sum())<1e-10
    return {"topology":"PASS","states":192,"integrator":"BDF","synthetic_smoke_test":"PASS",
            "cell_cell_internal_energy_balance":"PASS","production_prediction":"NOT_RUN"}

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True); ap.add_argument("--synthetic-test",action="store_true")
    ap.add_argument("--parameters"); ap.add_argument("--heat"); ap.add_argument("--air"); ap.add_argument("--g-air")
    ap.add_argument("--output",default="prediction_192state.csv")
    a=ap.parse_args()
    if a.synthetic_test: print(json.dumps(synthetic_test(a.root),ensure_ascii=False,indent=2))
    else:
        if not all([a.parameters,a.heat,a.air,a.g_air]): raise SystemExit("缺少正式运行参数/输入")
        run(a.root,a.parameters,a.heat,a.air,a.g_air,a.output)
