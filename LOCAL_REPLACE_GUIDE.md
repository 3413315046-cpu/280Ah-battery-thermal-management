# v20本地升级替换说明（不使用GitHub）

## 推荐方式：新目录运行，确认后再切换

1. 下载并完整解压 `储能电池舱双状态预测平台_v20_目标CAD闭环MPC升级.zip`。
2. 不要只替换`app.py`。v20新增`cad192_mpc.py`、`models/cad192/`、`templates/`、`tests/`等目录，必须保持完整目录结构。
3. 在解压后的v20目录双击`安装依赖.bat`。
4. 安装完成后双击`启动平台.bat`。
5. 浏览器打开后，检查：
   - 首页是否正常显示；
   - 第二页三组名称是否为“定速送风”“温度阈值控制”“双状态预测协调调控组”；
   - 八区温差说明是否显示；
   - 第三页“目标CAD模型与闭环MPC”是否出现；
   - 参数/热源/空气边界/换热倍率/执行器标定模板是否能下载。
6. 通过后，再把原来桌面网站目录备份为`v17_backup`，将v20目录作为新的本地网站目录使用。

## 命令行启动

在Anaconda Prompt中：

```powershell
cd "D:\你的解压路径\储能电池舱双状态预测平台_v20_目标CAD闭环MPC升级"
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## 软件验收

双击`验证v20.bat`，或执行：

```powershell
python validation\validate_v20.py
```

## 注意

- v20不会自动修改你原来的v17/v18/v19目录；
- 不需要上传GitHub；
- 不要把`templates`中的空值当成真实物理参数；
- 原生SolidWorks方向映射、热参数和设备标定未闭合前，192状态正式预测会被拦截；
- 首页8区模型与第三页192状态CAD模型是两套独立模型，指标不能混用。
