# Stage19.3 证据门禁、界面热导辨识与独立验证工具

## 安装
Python 3.10+，依赖 `numpy`, `pandas`。不需要安装新的求解器。本包不修改Stage18.5.19源码。

## A. 参数证据审查

```bash
python stage19_3.py audit-manifest 目标参数证据登记示例.json --out 当前证据门禁审计结果.json
```

预期以退出码2拒绝正式运行；本包提供的历史Fluent证据并不适用于目标280Ah新柜几何。`status=BLOCKED`为正确结果。

## B. 真实界面热导辨识（只有测量的界面热流和两侧温度时才适用）

```bash
python stage19_3.py identify-interface 界面测量输入.csv --out 热导候选结果.json
```

CSV必须包含：`time_s,T_left_C,T_right_C,heat_flow_left_to_right_W,dataset_id,source_type,target_model_id`。

`source_type=measured_interface`，`target_model_id=280Ah_144cell_6pack_WT-CPCM_v1`。实际使用时必须由试验记录或可信资料证明来源；单凭在CSV里写一个标签不能证明真实测量。所得 `G` 为假设线性稳态、忽略其他热流时的候选值，需在独立工况验证；不是自动获得的真实接触热导。温差方向需与热流方向保持一致。

## C. 独立温度验证指标

```bash
python stage19_3.py compare 目标柜实测温度.csv 目标柜模型预测温度.csv --out 验证指标.json
```

两个CSV至少包含：`time_s,sensor_id,temperature_C,dataset_id,target_model_id`；实测文件另需 `data_role=independent_validation`；预测文件另需 `training_dataset_ids`（JSON数组字符串，例如 `"[\"TRAIN_A\"]"`）。测点和时间戳必须精确配对；不自动插值、不删除缺项、不允许训练数据充当独立验证。

## D. 软件测试

```bash
python test_stage19_3.py
```

8项通过仅说明源数据门禁和数学计算正常。测试用的虚构热导数据在代码内构造，不以真实参数输出，也不代表对目标模型完成辨识。

## 工程禁令

- 原Fluent算例是旧尺寸172×72×205 mm电芯、5 mm PCM的历史结果，不是新目标248×104×295 mm电芯、7 mm PCM的实测标定曲线。
- 没有原始界面热流/温度时序，不能从单个最高温度值反演144条热导、PCM物性或风机换热系数。
- 不改写Stage18求解器、不套用旧对象物性、不启用尚未验证的WT-CPCM Stage II/III温度历史代理。
