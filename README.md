# 储能电池舱双状态预测与智能协同调控平台 v20.1

## 1. v20升级目标

v20保留v17网站中已经通过回归的首页和三组48小时降阶模型，同时新增最终CAD拓扑对应的192状态模型工作台。两套模型严格分开显示，不把8区等效模型输出标成144芯CAD模型结果。

### 原有网站功能（保留）
- 首页：深色科技风、中央三张参数卡片、温度预测、八区温度分布、PCM状态、控制指令。
- 第二页：定速送风、温度阈值控制、双状态预测协调调控组三组同工况对比。
- 48小时仿真，温度、温差、分项能耗和系统总能耗曲线。
- 原有设备参数库、CSV下载和v17六种工况回归结果。

### 新增目标CAD模型功能
- 144个电芯温度状态；
- 24个PCM焓状态；
- 24个PCM历史最高温度状态；
- 共192个ODE状态；
- 168条电芯—PCM直接接触候选边；
- 204条电芯间7 mm空气隙候选边；
- 5个29 mm包间空气隙保留为拓扑/几何审查数据；当前192状态ODE未为其建立独立空气状态或包间换热支路，不建立包间固体接触；
- 不建立独立包壳节点，不增加顶部/底部共享PCM板；
- BDF积分和稀疏Jacobian结构；
- 192状态开环预测；
- 192状态滚动MPC闭环控制：风机转速、风阀开度、空调负荷共同参与候选动作搜索；
- 每个控制周期执行选定动作，将新的144芯/24区PCM状态反馈到下一周期；
- 144芯、24区PCM温度热图；控制指令、设备功率、分项能耗和系统总能耗曲线；
- 结果CSV、评价指标JSON导出；
- 11类目标模型证据台账审查。

## 2. 两套模型如何区分

| 模块 | 原网站首页与三组对照 | 目标CAD模型工作台 |
|---|---|---|
| 热状态 | 8个等效热区 | 144芯温度+24区PCM焓+24区PCM历史最高温度 |
| 控制策略 | 定速送风/温度阈值/双状态预测协调调控组 | 开环预测/192状态滚动MPC |
| 设备控制 | 风机、风阀、空调 | 风机、风阀、空调，需上传标定映射 |
| 结果用途 | 网站演示与三组策略比较 | 目标CAD物理模型的参数化预测与控制计算 |
| 结果来源 | 降阶热网络计算 | 用户上传的目标参数、逐芯热源、边界和标定曲线 |

## 3. Windows运行

建议Python 3.10或3.11。解压后，在Anaconda Prompt或PowerShell进入本目录：

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

也可双击 `启动平台.bat`。如环境中依赖未安装，先运行 `安装依赖.bat`。

## 4. 新增页面使用方法

进入第三页 **目标CAD模型与闭环MPC**。

### A. 192状态开环预测
需要上传：
1. `parameters_192state_template.json`：144个电芯热容、168条电芯—PCM热导、204条电芯空气隙热导、24区PCM质量、24区PCM—空气基准热导、WT-CPCM显热比热及来源信息。
2. `cell_heat_template.csv`：每个采样时刻144芯逐芯净热源。
3. `air_boundary_template.csv`：环境温度和风机状态时序。
4. `pcm_air_G_scale_template.csv`：24个PCM区域的无量纲换热倍率，1.0表示参数JSON中的`G_pcm_air_W_K_by_region`基准值。

开环预测使用参数JSON中的24区基准换热导乘以CSV时序倍率，不会自动优化设备控制。

### B. 192状态闭环MPC
需要上传：
1. 同一份192状态参数JSON；
2. 同一份144芯逐芯热源CSV；
3. 同一份空气边界CSV；
4. `pcm_air_G_scale_template.csv`：24区无量纲换热倍率，1.0表示参数JSON中的基准换热导；
5. `actuator_calibration_template.json`：风机、风阀、空调和辅助设备标定映射。

闭环控制映射定义：
- 风机转速rpm → 风机功率kW及24区空气侧换热倍率；
- 风阀开度% → 24区区域换热分配倍率及风阀功率；
- 空调负荷% → 送风温度相对环境温度的变化量及空调输入功率；
- 辅助设备功率 → 计入系统总能耗。

系统总能耗按以下分项积分：

\[
E_{total}=E_{fan}+E_{AC}+E_{valve}+E_{aux}
\]

控制器每个周期对候选风机、风阀、空调组合运行预测，综合最高温度、平均温度、最大温差和设备能耗评分，选取当前控制动作；到下一个周期后重新读取状态并优化。

### C. CSV来源字段
所有输入时序CSV必须包含：
- `dataset_id`：数据集或试验工况编号；
- `source_type`：`measured`、`manufacturer`、`calibrated`、`validated_simulation`、`engineering_calculation`或`literature_candidate`；
- `target_model_id`：固定为`280Ah_144cell_6pack_WT-CPCM_v1`。

`cell_heat_template.csv`每个时刻必须恰好有144条唯一Cell_ID记录。空气边界与PCM换热表的时间戳必须唯一、可排序，输入时间范围必须覆盖逐芯热源时间范围。

## 5. 重要的模型门禁

以下项目当前不能由程序自动推断或虚构：
- 原生SolidWorks中A/B与SG方向映射确认；
- 144个电芯热容；
- 168条电芯—PCM接触有效热导；
- 204条电芯间空气隙等效热导是否构成有效导热路径及其数值；
- 24区PCM实际质量和当前批次WT-CPCM显热比热；
- 24区PCM—空气基准换热导；
- 风机、风阀、空调和辅助设备功率/热交换标定曲线；
- WT-CPCM Stage II/III动力学或温度历史代理的批准；
- 目标电池柜独立验证温度数据。

参数模板默认将mapping_status设为`NOT_CONFIRMED_IN_NATIVE_SOLIDWORKS`，并将物性和证据字段留空。必须按原始CAD、实测、厂家资料或经验证的仿真结果填写。未完成方向映射确认、参数来源或材料代理授权时，正式预测会被拦截。

页面中的Stage II/III授权复选框是显式探索性授权，不会把温度窗口代理变成真实反应动力学。没有独立验证数据时，不应宣称模型精度已经验收。

## 6. WT-CPCM模型来源与范围

v20沿用Stage19.4所引用的WT-CPCM三级焓函数。当前配置中Stage II/III的温度历史窗口代理默认关闭；只有明确授权探索性使用时才可运行。该代理不是已经辨识的反应动力学模型，材料循环可逆性和动力学仍需DSC/循环试验支持。

## 7. 软件验证

运行：

```powershell
python -m unittest tests.test_v20_cad192 -v
python tests/test_stage19_3.py
python validation/validate_v20.py
```

v20新增测试覆盖：
- Stage15拓扑数量核对（144/24/168/204/5）；
- 192状态稀疏Jacobian和BDF合成烟雾测试；
- 开环192状态计算；
- 闭环MPC两周期端到端计算；
- 风机/风阀/空调映射检查；
- 参数证据ID和SolidWorks方向映射门禁；
- 原始热源/空气边界/24区换热时序采样点保留；
- 分项能耗与系统总能耗积分一致性。

v17原有六种工况×三组策略的48小时回归测试仍保留。软件测试通过只说明代码与输入接口可运行，不等于目标电池柜的物理参数已经闭合，也不等于独立实验精度验收通过。

## 8. 目录结构

- `app.py`：Streamlit网站，三页结构；
- `thermal_engine.py`：原v17八区三策略降阶模型；
- `cad192_mpc.py`：目标CAD 192状态开环/闭环控制接口；
- `models/cad192/Stage19_4_192state_direct_contact_solver.py`：192状态BDF求解器；
- `models/cad192/reference_Stage13_v4_1_solver.py`：WT-CPCM三级焓温函数；
- `models/cad192/topology/`：Stage15 v4.7.1拓扑CSV（v20.1统一使用ASCII文件名，避免中文路径乱码）；
- `templates/`：参数、热源、空气边界、PCM换热和执行器标定模板；
- `stage19_3.py`：来源证据审查、界面热导辨识和独立温度对比工具；
- `tests/`：v20目标CAD模型软件测试；
- `validation/`：原v17回归与v20完整验证脚本。

### Stage19.4独立命令行接口（可选）

如需直接运行Stage19.4原始开环求解器，而不是通过v20网页工作台，可使用`templates/pcm_air_G_physical_template.csv`作为24区实际W/K时序输入。命令示例：

```powershell
python models/cad192/Stage19_4_192state_direct_contact_solver.py --root models/cad192 --parameters parameters.json --heat cell_heat.csv --air air_boundary.csv --g-air pcm_air_G_physical.csv --output prediction_192state.csv
```

该命令使用物理换热导时序；v20网页工作台则统一使用参数JSON中的基准换热导乘以无量纲倍率CSV，避免参数JSON的`G_pcm_air_W_K_by_region`被列出却不参与网页模型计算。


## 9. v20.1部署热修复
- CAD拓扑CSV使用ASCII文件名：`topology_144_cell_map.csv`、`topology_168_cell_pcm_edges.csv`、`topology_204_cell_air_gap_edges.csv`、`topology_24_pcm_regions.csv`、`topology_5_interpack_air_gaps.csv`。
- 求解器优先读取上述标准文件名；若未找到，会兼容查找旧`Stage15_v4_7_1_...`前缀文件。
- `topology_5_interpack_air_gaps.csv`已随包补齐。
- CAD拓扑资源加载异常会显示页面内诊断，不再以未处理异常导致整页中断。
- 运行`python -m unittest tests.test_v20_1_hotfix -v`检查文件路径和默认工况策略排序。
- 运行`python validation/validate_v20_1.py`执行完整回归。
