# -*- coding: utf-8 -*-
"""Target 280Ah Stage19.3: provenance gate, time-series validation, and directly
observable interface-conductance regression. No default physical parameters.

Usage:
  python stage19_3.py audit-manifest manifest.json --out audit.json
  python stage19_3.py identify-interface interface_heat_flux.csv --out result.json
  python stage19_3.py compare measured.csv predicted.csv --out metrics.json
"""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

TARGET_ID = '280Ah_144cell_6pack_WT-CPCM_v1'
REQUIRED_EVIDENCE = ('cell_thermal_capacity', 'case_thermal_capacity',
 'cell_case_conductance', 'case_case_conductance', 'case_pcm_conductance',
 'pcm_mass', 'pcm_specific_heat', 'pcm_air_G_flow', 'cell_heat_source',
 'inlet_air_boundary', 'temperature_observations')

class EvidenceError(ValueError):
    pass

def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def audit_manifest(doc):
    """Check provenance / intended use. No numerical or physical validation claim."""
    findings=[]
    evidences=doc.get('evidence', [])
    target=doc.get('target_model_id')
    if target != TARGET_ID:
        findings.append('目标模型标识不匹配')
    if not isinstance(evidences,list):
        raise EvidenceError('evidence must be a list')
    by_kind={}
    seen=set()
    for i,r in enumerate(evidences):
        eid=str(r.get('evidence_id') or '').strip()
        if not eid or eid in seen:
            findings.append(f'证据ID空值或重复：row {i}')
        seen.add(eid)
        kind=str(r.get('parameter_group') or '')
        by_kind.setdefault(kind,[]).append(r)
        if r.get('applicable_model_id')!=TARGET_ID:
            findings.append(f'{eid}:证据对象不是当前目标模型')
        if r.get('source_type') in ('historical_18cell','historical_Fluent_old_geometry','synthetic'):
            findings.append(f'{eid}:历史/合成证据不可作为目标物性')
        if not str(r.get('file') or '').strip():
            findings.append(f'{eid}:缺少来源文件路径')
        if r.get('verified') is not True:
            findings.append(f'{eid}:未完成来源审核')
        if not str(r.get('source_detail') or '').strip():
            findings.append(f'{eid}:缺少页码/样件/配置/仪器信息')
        if kind not in REQUIRED_EVIDENCE:
            findings.append(f'{eid}:未知参数分组 {kind}')
    missing=sorted(set(REQUIRED_EVIDENCE)-set(by_kind))
    if missing:
        findings.append('缺少参数证据组: '+', '.join(missing))
    # DSC/Tmax proxy must be explicitly approved after validation, not implicitly enabled.
    if doc.get('wt_cpcm_stage2_3_proxy_approved') is not True:
        findings.append('WT-CPCM Stage II/III Tmax代理未获得明确批准')
    if doc.get('independent_validation_dataset_confirmed') is not True:
        findings.append('没有已确认的目标对象独立验证工况')
    return {
      'status':'READY_FOR_MANUAL_REVIEW' if not findings else 'BLOCKED',
      'target_model_id':target,'evidence_count':len(evidences),
      'missing_evidence_groups':missing,'findings':findings,
      'note':'来源完整性门禁≠物理参数可辨识或模型精度验证；正式运行还需校验真实参数数值和拓扑'
    }

def identify_interface(df):
    """Single linear q = G*(T_left - T_right) regression only with *measured*
    interface heat flow and temperatures. No nonlinear physics assumptions.
    """
    needed={'time_s','T_left_C','T_right_C','heat_flow_left_to_right_W',
            'dataset_id','source_type','target_model_id'}
    missing=needed-set(df.columns)
    if missing: raise EvidenceError('缺字段: '+', '.join(sorted(missing)))
    if len(df)<5: raise EvidenceError('有效工况点少于5，不能辨识')
    if df.dataset_id.isna().any() or df.dataset_id.nunique()!=1:
        raise EvidenceError('只能针对单个可追溯试验工况辨识')
    if not (df.target_model_id==TARGET_ID).all():
        raise EvidenceError('不是目标280Ah电柜/界面的数据')
    if not (df.source_type=='measured_interface').all():
        raise EvidenceError('需要测量得到的界面热流与两侧温度，旧CFD和合成数据不用于正式辨识')
    for c in ['time_s','T_left_C','T_right_C','heat_flow_left_to_right_W']:
        df[c]=pd.to_numeric(df[c],errors='coerce')
        if not np.isfinite(df[c]).all():raise EvidenceError(f'{c}存在非数值')
    if not (np.diff(df.time_s.to_numpy(float))>0).all():
        raise EvidenceError('时间轴需严格递增')
    x=(df.T_left_C-df.T_right_C).to_numpy(float)
    q=df.heat_flow_left_to_right_W.to_numpy(float)
    if np.max(np.abs(x))<0.1 or np.sum(x*x)<1e-8:
        raise EvidenceError('温差激励不足，热导不可辨识')
    # constrained least squares estimate; q at same effective interface.
    G=float(np.dot(x,q)/np.dot(x,x))
    if not np.isfinite(G) or G<=0:
        raise EvidenceError('估计有效热导非正；检查热流方向与传感器标定')
    residual=q-G*x
    # simple OLS descriptive SE, NOT a robust uncertainty or independent validation.
    se=float(np.sqrt(np.sum(residual**2)/(len(x)-1)/np.sum(x*x)))
    return {'status':'CANDIDATE_NEEDS_INDEPENDENT_VALIDATION',
            'dataset_id':str(df.dataset_id.iloc[0]),
            'G_W_per_K':G,'ols_standard_error_W_per_K':se,
            'residual_RMSE_W':float(np.sqrt(np.mean(residual**2))),
            'n_samples':int(len(x)),
            'limitations':'假定单一有效热导线性不随温度变化；存在相关误差、热损耗或传感器偏差时SE可能低估不确定度；参数须在独立工况验证'}

def compare(df_obs, df_pred):
    needed={'time_s','sensor_id','temperature_C','dataset_id','target_model_id'}
    for name,df in [('observed',df_obs),('predicted',df_pred)]:
        miss=needed-set(df.columns)
        if miss:raise EvidenceError(f'{name}缺字段: {sorted(miss)}')
        if df.duplicated(['dataset_id','time_s','sensor_id']).any():
            raise EvidenceError(f'{name}含重复时间-传感器键')
        if not (df.target_model_id==TARGET_ID).all():
            raise EvidenceError(f'{name}目标型号不一致')
        if df[['time_s','temperature_C']].isna().any().any():
            raise EvidenceError(f'{name}存在空值')
    if 'data_role' not in df_obs or not (df_obs.data_role=='independent_validation').all():
        raise EvidenceError('必须是明确标记为独立验证的观测数据')
    if 'training_dataset_ids' not in df_pred:
        raise EvidenceError('预测文件缺训练工况追溯字段')
    training=set()
    for raw in df_pred.training_dataset_ids:
        try: training.update(json.loads(raw))
        except Exception as e:raise EvidenceError('训练工况ID应为JSON字符串数组') from e
    if not training.isdisjoint(set(df_obs.dataset_id)):
        raise EvidenceError('独立验证工况与训练工况重叠，拒绝计算验证指标')
    keys=['dataset_id','time_s','sensor_id']
    obs=df_obs[keys+['temperature_C']].rename(columns={'temperature_C':'obs'})
    pred=df_pred[keys+['temperature_C']].rename(columns={'temperature_C':'pred'})
    joined=obs.merge(pred,on=keys,how='outer',indicator=True,validate='one_to_one')
    if not (joined._merge=='both').all():
        raise EvidenceError('预测和测量的时间戳/测点未完全对齐；不自动插值或默默丢数据')
    err=joined.pred.to_numpy(float)-joined.obs.to_numpy(float)
    if not np.isfinite(err).all():raise EvidenceError('误差包含非有限值')
    return {'status':'METRICS_ONLY_NOT_PHYSICAL_VALIDATION',
            'n_aligned':len(err),'MAE_C':float(np.mean(np.abs(err))),
            'RMSE_C':float(np.sqrt(np.mean(err**2))),
            'bias_C':float(np.mean(err)),
            'max_abs_C':float(np.max(np.abs(err))),
            'independent_dataset_ids':sorted(set(df_obs.dataset_id))}

def main():
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest='command',required=True)
    for name in ('audit-manifest','identify-interface','compare'):
        cmd=sub.add_parser(name)
        cmd.add_argument('source')
        if name=='compare':cmd.add_argument('predicted')
        cmd.add_argument('--out',required=True)
    args=ap.parse_args()
    try:
        if args.command=='audit-manifest':result=audit_manifest(_read(args.source))
        elif args.command=='identify-interface':result=identify_interface(pd.read_csv(args.source))
        else:result=compare(pd.read_csv(args.source),pd.read_csv(args.predicted))
    except (EvidenceError, ValueError) as e:
        result={'status':'BLOCKED','reason':str(e)}
    Path(args.out).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result['status']=='BLOCKED':raise SystemExit(2)

if __name__=='__main__':main()
