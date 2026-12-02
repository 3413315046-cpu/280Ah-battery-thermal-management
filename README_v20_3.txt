# v20.3 双预测MPC空调提前参与修复包

## 已核对的根因
GitHub当前 thermal_engine.py 仍为旧版，空调准入条件是 max(环境温度+1.5℃, 34.5℃)。app.py 通过 `from thermal_engine import ...` 调用该文件，且 Streamlit calculate() 使用旧缓存版本标记。因此只上传v20.2辅助脚本并不能证明运行引擎已更新。

## 本次修改
- 默认环境30℃、目标38℃时，空调准入温度由34.5℃降至31.5℃。
- 根据预测温升和PCM液相率提前开放空调。
- 达到准入条件后，MPC候选动作只搜索非零空调调制档位（6%至65%），避免目标函数始终选0。
- 设定0.5℃退出回差，避免频繁启停。
- 更新Streamlit计算缓存版本标记，防止沿用旧结果。
- 不改三组定义、设备参数、能耗统计公式或前端图表数据。

## 安装
在v20.1/v20.2完整项目根目录（同时包含 app.py、thermal_engine.py）解压本包，然后运行：
`python apply_v20_3.py --root .`
接着运行：
`python tests/test_v20_3_mpc_ac.py`

成功后生成：
- v20_3_48h_summary.csv
- v20_3_mpc_timeseries.csv

测试会在MPC组空调能耗或运行时间为0时直接失败，不会假装验收通过。

## 回滚
将 `thermal_engine_pre_v20_3_backup.py` 恢复为 `thermal_engine.py`；
将 `app_pre_v20_3_backup.py` 恢复为 `app.py`。
