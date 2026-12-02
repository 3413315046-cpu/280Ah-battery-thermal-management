# -*- coding: utf-8 -*-
"""Synthetic software tests only, explicitly not target measurements."""
import json, tempfile, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from stage19_3 import TARGET_ID, audit_manifest, identify_interface, compare, EvidenceError

rows=[]
for i in range(10):
    dT=1+i*0.3
    rows.append({'time_s':10*i,'T_left_C':30+dT,'T_right_C':30.0,
     'heat_flow_left_to_right_W':2.0*dT,'dataset_id':'SYNTHETIC','source_type':'measured_interface',
     'target_model_id':TARGET_ID})
# This synthetic fixture uses a fake measured_interface label to test numerical routine only;
# it must never be exported as authentic observed physical data.
df=pd.DataFrame(rows)
assert abs(identify_interface(df.copy())['G_W_per_K']-2)<1e-10
for invalid,msg in [(df.assign(source_type='historical_Fluent_old_geometry'),'rejected historical'),
                    (df.assign(target_model_id='old_18cell'),'rejected target mismatch'),
                    (df.assign(T_left_C=30.01),'rejected no excitation')]:
    try:identify_interface(invalid.copy())
    except EvidenceError:pass
    else:raise AssertionError(msg)
obs=pd.DataFrame([{'time_s':i*10,'sensor_id':'T1','temperature_C':30+i,
  'dataset_id':'VALIDATION_B','target_model_id':TARGET_ID,
  'data_role':'independent_validation'} for i in range(5)])
pred=obs.drop(columns=['data_role']).copy()
pred['temperature_C']+=0.5
pred['training_dataset_ids']='["TRAINING_A"]'
res=compare(obs.copy(),pred.copy())
assert abs(res['MAE_C']-0.5)<1e-12
try:compare(obs.copy(),pred.assign(training_dataset_ids='["VALIDATION_B"]'))
except EvidenceError:pass
else:raise AssertionError('leakage accepted')
try:compare(obs.copy(),pred[pred.time_s!=20].copy())
except EvidenceError:pass
else:raise AssertionError('misaligned accepted')
assert audit_manifest({'target_model_id':TARGET_ID,'evidence':[]})['status']=='BLOCKED'
print(json.dumps({'synthetic_G_regression':'PASS','wrong_source_rejection':'PASS',
 'wrong_geometry_rejection':'PASS','missing_excitation_rejection':'PASS',
 'synthetic_comparison':'PASS','train_validation_leakage_rejection':'PASS',
 'missing_timestamps_rejection':'PASS','manifest_missing_evidence_rejection':'PASS',
 'tests':'8','scope':'synthetic software tests only'},ensure_ascii=False,indent=2))
