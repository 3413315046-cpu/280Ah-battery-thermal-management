import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from thermal_engine import Settings, run_all, summarize, FAN_DB, AC_DB

st.set_page_config(
    page_title="储能电池舱双状态预测与智能协同调控平台",
    page_icon="🔋",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 全深色科技展示界面；所有输入集中在主页面，便于整页截图。
st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp, [data-testid="stAppViewContainer"] {
  background: radial-gradient(circle at 78% 0%, #153b5c 0%, #0a1728 42%, #07111f 100%) !important;
  color: #e8f2ff !important;
}
[data-testid="stHeader"] { background: rgba(5,14,26,.92) !important; }
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display:none !important; }
.block-container { max-width: 1720px; padding: 1.35rem 2.2rem 2.4rem; }
h1,h2,h3,h4,p,label,span,div { color: #e8f2ff; }
[data-testid="stMarkdownContainer"] p,
[data-testid="stWidgetLabel"], [data-testid="stMetricLabel"],
[data-testid="stCaptionContainer"] { color: #a9c0d9 !important; }
[data-testid="stNumberInput"] input, [data-baseweb="select"] > div,
[data-testid="stSlider"] [data-baseweb="slider"] { color: #eaf4ff !important; }
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stNumberInput"] input { background:#10253b !important; border-color:#2c5274 !important; }
div[data-testid="stTabs"] button { color:#a9c0d9 !important; font-weight:700; }
div[data-testid="stTabs"] button[aria-selected="true"] { color:#55d8ff !important; border-bottom-color:#21c8f6 !important; }
div[data-testid="stDownloadButton"] button { background:#123653; color:#eaf6ff; border:1px solid #2a7194; }
div[data-testid="stDataFrame"] { background:#0e2033; }
.hero {
  position:relative; overflow:hidden; padding:30px 34px 28px; border-radius:22px;
  background:linear-gradient(112deg,#0c2440 0%,#104b68 52%,#087f89 100%);
  border:1px solid rgba(93,218,255,.38); margin-bottom:18px;
  box-shadow:0 18px 55px rgba(0,0,0,.28), inset 0 1px rgba(255,255,255,.10);
}
.hero:after { content:""; position:absolute; width:380px; height:380px; right:-90px; top:-210px;
  border:1px solid rgba(110,232,255,.23); border-radius:50%;
  box-shadow:0 0 0 28px rgba(110,232,255,.035),0 0 0 58px rgba(110,232,255,.025); }
.hero h1 { color:#fff !important; -webkit-text-fill-color:#fff !important;
  font-size:clamp(1.8rem,3.2vw,3rem); line-height:1.2; font-weight:900;
  letter-spacing:.025em; margin:0; text-shadow:0 2px 20px rgba(0,0,0,.32); }
.hero p { color:#d8f5ff !important; font-size:1.02rem; margin:.9rem 0 0; }
.hero-tag { color:#7deaff; font-size:12px; letter-spacing:.18em; font-weight:800; margin-bottom:9px; }
.section-head { font-size:1.25rem; font-weight:850; color:#f2f8ff; margin:18px 0 12px; }
.panel {
  background:linear-gradient(145deg,rgba(18,43,67,.96),rgba(10,28,46,.96));
  border:1px solid #244966; border-radius:17px; padding:18px 20px;
  box-shadow:0 8px 28px rgba(0,0,0,.16); min-height:100%;
}
.panel-title { color:#77dfff; font-size:14px; font-weight:800; letter-spacing:.04em; margin-bottom:12px; }
.kpi {
  background:linear-gradient(145deg,#142f4a,#0d2238); border:1px solid #28516f;
  border-radius:16px; padding:17px 19px; min-height:126px;
  box-shadow:0 8px 26px rgba(0,0,0,.18); position:relative; overflow:hidden;
}
.kpi:before { content:""; position:absolute; left:0; top:0; bottom:0; width:3px; background:#27c8ec; }
.kpi-label { color:#9db9d3; font-size:13px; font-weight:700; }
.kpi-value { color:#f4fbff; font-size:clamp(24px,2vw,34px); font-weight:900; margin-top:12px; white-space:nowrap; }
.kpi-sub { color:#60d9e9; font-size:12px; margin-top:5px; }
.kpi-alert:before { background:#ffb454; }
.chart-panel { background:#0d2033; border:1px solid #254660; border-radius:17px; padding:8px 10px 2px; }
.status-pill { display:inline-block; padding:5px 10px; border-radius:999px; color:#8ff1dc;
  background:rgba(15,185,151,.12); border:1px solid rgba(15,205,168,.34); font-size:12px; font-weight:800; }
div[data-testid="stExpander"] { border:1px solid #244966; border-radius:14px; background:#0d2033; }
hr { border-color:#25445f !important; }
.small-note { color:#8ca9c4; font-size:12px; }
</style>
""", unsafe_allow_html=True)

COLORS = {"固定送风":"#8ca4bd", "固定阈值":"#3c9be8", "双预测MPC":"#17d6bd"}
DARK = "#0d2033"

def metric_card(label, value, sub="", alert=False):
    cls = "kpi kpi-alert" if alert else "kpi"
    st.markdown(
        f'<div class="{cls}"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True
    )

def dark_chart(fig, height=350, legend=True):
    fig.update_layout(
        template="plotly_dark", height=height, paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(7,20,34,.55)", font=dict(color="#d8e8f7",size=12),
        margin=dict(l=28,r=25,t=58,b=38), hovermode="x unified",
        legend=dict(orientation="h",y=-.23,font=dict(color="#bcd2e5",size=11)) if legend else None,
    )
    fig.update_xaxes(showgrid=True,gridcolor="rgba(112,157,190,.18)",zeroline=False,
                     tickfont=dict(color="#a9c0d9"),title_font=dict(color="#c4d8e9"))
    fig.update_yaxes(showgrid=True,gridcolor="rgba(112,157,190,.18)",zeroline=False,
                     tickfont=dict(color="#a9c0d9"),title_font=dict(color="#c4d8e9"))
    return fig

def trend_chart(df, column, title, y_title, color="#17d6bd", target=None):
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=df.time_h,y=df[column],mode="lines",name=title,
        line=dict(color=color,width=3),fill="tozeroy",fillcolor="rgba(23,214,189,.07)"))
    if target is not None:
        fig.add_hline(y=target,line_dash="dash",line_color="#ffb454",
                      annotation_text=f"目标 {target:g} ℃",annotation_font_color="#ffca7d")
    fig.update_layout(title=dict(text=title,font=dict(size=17,color="#edf7ff")),
                      xaxis_title="仿真时间（h）",yaxis_title=y_title)
    return dark_chart(fig,330,False)

def comparison_chart(results, col, title, y_title, target=None):
    fig=go.Figure()
    for name,df in results.items():
        fig.add_trace(go.Scatter(x=df.time_h,y=df[col],mode="lines",name=name,
            line=dict(color=COLORS[name],width=3 if name=="双预测MPC" else 2)))
    if target is not None:
        fig.add_hline(y=target,line_dash="dash",line_color="#ffb454")
    fig.update_layout(title=dict(text=title,font=dict(size=17,color="#edf7ff")),
                      xaxis_title="仿真时间（h）",yaxis_title=y_title)
    return dark_chart(fig,360)

st.markdown("""
<div class="hero">
  <div class="hero-tag">WT-CPCM · DUAL-STATE FORECAST · MODEL PREDICTIVE CONTROL</div>
  <h1>🔋 储能电池舱双状态预测与智能协同调控平台</h1>
  <p>电池温度趋势预测 · PCM储热/相变状态预测 · 风机—风阀—空调滚动协同优化</p>
</div>
""", unsafe_allow_html=True)

# 三组独立大参数卡片：运行工况、设备配置、运行目标，均位于主内容区。
st.markdown('<div class="section-head">01 / 仿真工况与控制参数</div>',unsafe_allow_html=True)
p1,p2,p3=st.columns(3,gap="large")
with p1:
    st.markdown('<div class="panel"><div class="panel-title">运行工况 / OPERATING CONDITION</div>',unsafe_allow_html=True)
    ambient=st.slider("环境温度（℃）",15,45,30,1,key="ambient")
    initial=st.slider("电池初始温度（℃）",15,45,30,1,key="initial")
    rate=st.slider("等效热负荷倍率",0.2,2.0,1.0,0.05,key="rate")
    duration=st.slider("仿真运行时长（h）",1,48,48,1,key="duration")
    profile=st.selectbox("电池负荷时序",["完整充放电循环","恒定放电","间歇运行"],key="profile")
    st.markdown('</div>',unsafe_allow_html=True)
with p2:
    st.markdown('<div class="panel"><div class="panel-title">设备配置 / EQUIPMENT CONFIGURATION</div>',unsafe_allow_html=True)
    fan_type=st.selectbox("舱级风机",list(FAN_DB.keys()),key="fan_type")
    fans=st.number_input("风机数量",1,16,4,1,key="fans")
    ac_type=st.selectbox("空调机组",list(AC_DB.keys()),key="ac_type")
    fixed_speed=st.slider("固定送风组风机转速比例",0.2,1.0,0.70,0.05,key="fixed_speed")
    fixed_valve=st.slider("固定送风组风阀开度（%）",20,100,75,5,key="fixed_valve")/100
    fixed_ac_fraction=st.slider("固定送风组空调负荷比例",0.1,1.0,0.55,0.05,key="fixed_ac")
    st.markdown('</div>',unsafe_allow_html=True)
with p3:
    st.markdown('<div class="panel"><div class="panel-title">运行目标 / CONTROL OBJECTIVES</div>',unsafe_allow_html=True)
    target_t=st.slider("电池最高温度控制目标（℃）",32,45,38,1,key="target_t")
    target_spread=st.slider("最大温差控制目标（℃）",1.0,5.0,3.0,0.1,key="target_spread")
    st.markdown('<div class="small-note">MPC每5 min滚动更新，联合考虑最高温度、平均温度、分区温差与设备能耗；设备参数和热负荷仍需结合实物/实验进一步标定。</div>',unsafe_allow_html=True)
    st.markdown('</div>',unsafe_allow_html=True)

settings=Settings(
    ambient=float(ambient),initial=float(initial),rate=float(rate),duration_h=int(duration),
    profile=profile,fans=int(fans),fan_type=fan_type,ac_type=ac_type,
    fixed_speed=float(fixed_speed),fixed_valve=float(fixed_valve),
    fixed_ac_fraction=float(fixed_ac_fraction),target_t=float(target_t),
    target_spread=float(target_spread),
)

@st.cache_data(show_spinner=False)
def calculate(settings,controller_version="MPC_v15_joint_mean_max_spread_energy_optimization"):
    return run_all(settings,dt=300)

with st.spinner("正在运行三组同工况仿真与双状态预测……"):
    results=calculate(settings)
summaries={name:summarize(df,settings) for name,df in results.items()}
mpc=summaries["双预测MPC"]
mpc_df=results["双预测MPC"]
last=mpc_df.iloc[-1]
best_baseline_energy=min(summaries["固定送风"]["系统总能耗（kWh）"],summaries["固定阈值"]["系统总能耗（kWh）"])
energy_saving=(best_baseline_energy-mpc["系统总能耗（kWh）"])/max(1e-9,best_baseline_energy)*100

# 页面分区：第一页为展示首页；第二页完整保留原三组评价。
home,compare=st.tabs(["01  双状态预测与智能调控首页","02  同工况三组对照评价"])
with home:
    st.markdown('<div class="section-head">02 / 双状态预测核心指标</div>',unsafe_allow_html=True)
    st.markdown('<span class="status-pill">● 模型运行完成　/　5 min滚动步长</span>',unsafe_allow_html=True)
    k1,k2,k3,k4,k5,k6=st.columns(6,gap="small")
    with k1: metric_card("预测最高温度",f'{mpc["电池最高温度（℃）"]:.2f} ℃',f'目标 ≤ {target_t:.1f} ℃')
    with k2: metric_card("预测平均温度",f'{mpc["平均电池温度（℃）"]:.2f} ℃',"全时域平均值")
    with k3: metric_card("预测最大温差",f'{mpc["最大温差（℃）"]:.2f} ℃',f'目标 ≤ {target_spread:.1f} ℃',mpc["最大温差（℃）"]>target_spread)
    with k4: metric_card("PCM末端液相率",f'{mpc["PCM末端液相率（%）"]:.1f} %',"相变进程")
    with k5: metric_card("PCM剩余储热能力",f'{mpc["PCM剩余储热能力（MJ）"]:.2f} MJ',"剩余潜热缓冲")
    with k6: metric_card("系统总能耗",f'{mpc["系统总能耗（kWh）"]:.2f} kWh',f'相对较低能耗基线 {energy_saving:+.1f}%')

    st.markdown('<div class="section-head">03 / 电池温度预测与分布趋势</div>',unsafe_allow_html=True)
    a,b=st.columns([1.55,1],gap="large")
    with a:
        st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
        st.plotly_chart(trend_chart(mpc_df,"Tmax_C","电池舱最高温度趋势","温度（℃）","#ff9b63",target_t),use_container_width=True,theme=None)
        st.markdown('</div>',unsafe_allow_html=True)
    with b:
        st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
        st.plotly_chart(trend_chart(mpc_df,"Tmean_C","电池舱平均温度趋势","温度（℃）","#4fb8ff"),use_container_width=True,theme=None)
        st.markdown('</div>',unsafe_allow_html=True)
    st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
    band=go.Figure()
    band.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.Tmax_C,mode="lines",name="最高温度",line=dict(color="#ff9b63",width=2.5)))
    band.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.Tmean_C,mode="lines",name="平均温度",line=dict(color="#4fb8ff",width=2.5)))
    band.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.Tmin_C,mode="lines",name="最低温度",line=dict(color="#56d6b0",width=2.5),fill="tonexty",fillcolor="rgba(79,184,255,.08)"))
    band.update_layout(title=dict(text="温度分布范围变化（最高 / 平均 / 最低温度包络）",font=dict(size=17,color="#edf7ff")),
                       xaxis_title="仿真时间（h）",yaxis_title="温度（℃）")
    st.plotly_chart(dark_chart(band,340),use_container_width=True,theme=None)
    st.markdown('</div>',unsafe_allow_html=True)
    st.caption("温度分布以八个等效区域的最高、平均和最低温度包络表示；当前引擎不输出各区域独立空间坐标场，因此不将其伪装成舱体空间热力云图。")

    st.markdown('<div class="section-head">04 / PCM储热状态与相变趋势</div>',unsafe_allow_html=True)
    c,d,e=st.columns(3,gap="large")
    with c:
        st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
        st.plotly_chart(trend_chart(mpc_df,"PCM_T_C","PCM等效温度","温度（℃）","#b18cff"),use_container_width=True,theme=None)
        st.markdown('</div>',unsafe_allow_html=True)
    with d:
        st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
        st.plotly_chart(trend_chart(mpc_df,"PCM_liquid","PCM液相率 / 相变进程","液相率（0–1）","#ffbf69"),use_container_width=True,theme=None)
        st.markdown('</div>',unsafe_allow_html=True)
    with e:
        st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
        st.plotly_chart(trend_chart(mpc_df,"PCM_remaining_MJ","PCM剩余储热能力","剩余潜热（MJ）","#42d9c2"),use_container_width=True,theme=None)
        st.markdown('</div>',unsafe_allow_html=True)

    st.markdown('<div class="section-head">05 / MPC实时控制决策与设备响应</div>',unsafe_allow_html=True)
    q1,q2,q3,q4=st.columns(4,gap="small")
    with q1: metric_card("风机转速指令",f'{last["fan_speed"]*100:.1f} %',f'风机累计能耗 {last["fan_energy_kWh"]:.2f} kWh')
    with q2: metric_card("空调负荷指令",f'{last["ac_fraction"]*100:.1f} %',f'空调累计能耗 {last["ac_energy_kWh"]:.2f} kWh')
    with q3: metric_card("风阀开度指令",f'{last["valve_pct"]:.1f} %',"按热区状态调节")
    with q4: metric_card("末端风量",f'{last["airflow_m3h"]:.0f} m³/h',f'风机运行 {last["fan_runtime_h"]:.2f} h')
    u1,u2=st.columns(2,gap="large")
    with u1:
        st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
        st.plotly_chart(trend_chart(mpc_df,"fan_speed","风机转速调节轨迹","转速比例（0–1）","#4fb8ff"),use_container_width=True,theme=None)
        st.markdown('</div>',unsafe_allow_html=True)
    with u2:
        st.markdown('<div class="chart-panel">',unsafe_allow_html=True)
        fig=go.Figure()
        fig.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.ac_fraction,mode="lines",name="空调负荷",line=dict(color="#ff9b63",width=2.8),fill="tozeroy",fillcolor="rgba(255,155,99,.08)"))
        fig.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.valve_pct/100,mode="lines",name="风阀开度",line=dict(color="#b18cff",width=2.5)))
        fig.update_layout(title=dict(text="空调负荷与风阀开度协同指令",font=dict(size=17,color="#edf7ff")),xaxis_title="仿真时间（h）",yaxis_title="控制比例（0–1）")
        st.plotly_chart(dark_chart(fig,330),use_container_width=True,theme=None)
        st.markdown('</div>',unsafe_allow_html=True)
    st.markdown('<div class="small-note">说明：图表为当前热网络降阶模型在所选工况下的全时域仿真预测轨迹；MPC控制量由引擎滚动优化产生。预测结果属于模型计算，不是实测或CFD验证结果。</div>',unsafe_allow_html=True)

with compare:
    st.markdown('<div class="section-head">同工况三组对照总览</div>',unsafe_allow_html=True)
    k1,k2,k3,k4,k5=st.columns(5,gap="small")
    with k1: metric_card("双预测MPC最高温度",f'{mpc["电池最高温度（℃）"]:.2f} ℃',"三组同工况结果")
    with k2: metric_card("双预测MPC平均温度",f'{mpc["平均电池温度（℃）"]:.2f} ℃',"三组同工况结果")
    with k3: metric_card("双预测MPC最大温差",f'{mpc["最大温差（℃）"]:.2f} ℃',f'控制目标 ≤ {target_spread:.1f} ℃')
    with k4: metric_card("双预测MPC系统总能耗",f'{mpc["系统总能耗（kWh）"]:.2f} kWh',"三组同工况结果")
    with k5: metric_card("双预测MPC超温累计时间",f'{mpc["超温累计时间（h）"]:.2f} h',f'温度阈值 {target_t:.1f} ℃')
    order=["固定送风","固定阈值","双预测MPC"]
    c1,c2,c3=st.columns(3,gap="medium")
    with c1:
        st.markdown('<div class="panel"><div class="panel-title">① 固定送风组</div><p>风机按设定转速运行、风阀保持固定开度；达到模型设定温度阈值后，恒温器按固定负荷调用空调，不进行未来状态预测。</p></div>',unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="panel"><div class="panel-title">② 固定阈值组</div><p>仅依据当前最高温度和温差分档调节风机、风阀和空调；不使用未来状态预测。</p></div>',unsafe_allow_html=True)
    with c3:
        st.markdown('<div class="panel"><div class="panel-title">③ 双预测 MPC 组</div><p>结合电池温度变化趋势、八区温差、环境温度、负荷倍率和PCM储热状态，在候选风机转速—风阀开度—空调负荷组合中滚动寻优，联合优化温度与能耗。</p></div>',unsafe_allow_html=True)
    tabs=st.tabs(["① 对照评价","② 温度与温差","③ PCM储热状态","④ 设备控制与能耗","⑤ 设备参数库"])
    with tabs[0]:
        st.subheader("三组评价指标")
        metric_rows=["电池最高温度（℃）","最大温差（℃）","平均电池温度（℃）","超温累计时间（h）","温差超限累计时间（h）","风机累计能耗（kWh）","空调累计能耗（kWh）","风阀及辅助能耗（kWh）","系统总能耗（kWh）","风机运行时间（h）","空调运行时间（h）"]
        table=pd.DataFrame({name:summaries[name] for name in order}).T[metric_rows].T
        st.dataframe(table,use_container_width=True)
        st.caption("最大温差为各时刻八个等效区域最高温度与最低温度之差的全时段最大值。")
        fig=go.Figure()
        for col,label in [("风机累计能耗（kWh）","风机"),("空调累计能耗（kWh）","空调"),("风阀及辅助能耗（kWh）","风阀及辅助")]:
            fig.add_trace(go.Bar(name=label,x=order,y=[summaries[n][col] for n in order]))
        fig.update_layout(barmode="stack",title="三组系统总能耗分项",yaxis_title="能耗（kWh）")
        st.plotly_chart(dark_chart(fig,350),use_container_width=True,theme=None)
    with tabs[1]:
        st.plotly_chart(comparison_chart(results,"Tmax_C","电池舱最高温度变化","温度（℃）",target_t),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"Tmean_C","电池舱平均温度变化","温度（℃）"),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"dTmax_C","电池组最大温差变化","最大温差（℃）",target_spread),use_container_width=True,theme=None)
    with tabs[2]:
        st.plotly_chart(comparison_chart(results,"PCM_T_C","PCM等效温度变化","温度（℃）"),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"PCM_liquid","PCM液相率变化","液相率（0–1）"),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"PCM_remaining_MJ","PCM剩余潜热储能变化","剩余储热能力（MJ）"),use_container_width=True,theme=None)
    with tabs[3]:
        for col,title,unit in [("fan_speed","风机转速指令","比例（0–1）"),("ac_fraction","空调负荷指令","比例（0–1）"),("valve_pct","电动风阀开度","开度（%）"),("total_energy_kWh","系统累计能耗","累计能耗（kWh）"),("fan_energy_kWh","风机累计能耗","累计能耗（kWh）"),("ac_energy_kWh","空调累计能耗","累计能耗（kWh）")]:
            st.plotly_chart(comparison_chart(results,col,title,unit),use_container_width=True,theme=None)
    with tabs[4]:
        st.subheader("风机参数"); st.dataframe(pd.DataFrame(FAN_DB).T,use_container_width=True)
        st.subheader("空调参数"); st.dataframe(pd.DataFrame(AC_DB).T,use_container_width=True)
        st.subheader("固定 WT-CPCM 材料参数")
        st.dataframe(pd.DataFrame([["密度",1100,"kg/m³"],["比热容",1740,"J/(kg·K)"],["导热系数",3.5,"W/(m·K)"],["相变温区","38–43","℃"],["相变潜热",120,"kJ/kg"]],columns=["参数","数值","单位"]),use_container_width=True)

    st.divider()
    left,right=st.columns(2)
    with left:
        st.download_button("下载三组评价指标 CSV",pd.DataFrame(summaries).T.to_csv(index=True).encode("utf-8-sig"),file_name="thermal_management_summary.csv",mime="text/csv",use_container_width=True)
    with right:
        all_df=pd.concat([df.assign(控制组=name) for name,df in results.items()],ignore_index=True)
        st.download_button("下载全时序仿真数据 CSV",all_df.to_csv(index=False).encode("utf-8-sig"),file_name="thermal_management_timeseries.csv",mime="text/csv",use_container_width=True)

st.caption("模型版本沿用 v15 thermal_engine.py；本次 v16 仅重构展示层与页面信息架构，未修改热模型、MPC目标函数、设备功率模型及三组对照计算逻辑。")
