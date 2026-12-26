import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import json
import hashlib
from html import escape
from pathlib import Path

from thermal_engine import Settings, run_all, summarize, FAN_DB, AC_DB
from cad192_mpc import (load_cad_assets, run_open_loop, run_closed_loop_mpc,
                        summarize_192, validate_parameter_document,
                        validate_actuator_map, run_synthetic_qa)
from stage19_3 import audit_manifest

st.set_page_config(
    page_title="储能电池舱双状态预测与智能协同调控平台",
    page_icon="🔋",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp, [data-testid="stAppViewContainer"] {
  background: radial-gradient(circle at 78% 0%, #153b5c 0%, #0a1728 42%, #07111f 100%) !important;
  color: #e8f2ff !important;
}
[data-testid="stHeader"] { background: rgba(5,14,26,.92) !important; }
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display:none !important; }
.block-container { max-width: 1740px; padding: 1.25rem 2.1rem 2.4rem; }
h1,h2,h3,h4,p,label,span { color: #e8f2ff; }
[data-testid="stMarkdownContainer"] p,
[data-testid="stWidgetLabel"], [data-testid="stMetricLabel"],
[data-testid="stCaptionContainer"] { color: #a9c0d9 !important; }
[data-testid="stNumberInput"] input, [data-baseweb="select"] > div {
  color:#eaf4ff !important; background:#10253b !important; border-color:#2c5274 !important;
}
div[data-testid="stTabs"] button { color:#a9c0d9 !important; font-weight:750; }
div[data-testid="stTabs"] button[aria-selected="true"] {
  color:#55d8ff !important; border-bottom-color:#21c8f6 !important;
}
div[data-testid="stDownloadButton"] button {
  background:#123653; color:#eaf6ff; border:1px solid #2a7194;
}
[data-testid="stVerticalBlockBorderWrapper"] {
  background:linear-gradient(145deg,rgba(18,43,67,.96),rgba(10,28,46,.96));
  border:1px solid #244966; border-radius:17px; padding:12px 15px;
  box-shadow:0 8px 28px rgba(0,0,0,.16);
}
div[data-testid="stPlotlyChart"] {
  background:#0d2033; border:1px solid #254660; border-radius:16px;
  padding:5px 7px; margin-bottom:10px;
}
div[data-testid="stExpander"] { border:1px solid #244966; border-radius:14px; background:#0d2033; }
hr { border-color:#25445f !important; }
.hero {
  position:relative; overflow:hidden; padding:30px 34px 28px; border-radius:22px;
  background:linear-gradient(112deg,#0c2440 0%,#104b68 52%,#087f89 100%);
  border:1px solid rgba(93,218,255,.38); margin-bottom:18px;
  box-shadow:0 18px 55px rgba(0,0,0,.28), inset 0 1px rgba(255,255,255,.10);
}
.hero:after {
  content:""; position:absolute; width:380px; height:380px; right:-90px; top:-210px;
  border:1px solid rgba(110,232,255,.23); border-radius:50%;
  box-shadow:0 0 0 28px rgba(110,232,255,.035),0 0 0 58px rgba(110,232,255,.025);
}
.hero h1 {
  color:#fff !important; -webkit-text-fill-color:#fff !important;
  font-size:clamp(1.8rem,3.2vw,3rem); line-height:1.2; font-weight:900;
  letter-spacing:.025em; margin:0; text-shadow:0 2px 20px rgba(0,0,0,.32);
}
.hero p { color:#d8f5ff !important; font-size:1.02rem; margin:.9rem 0 0; }
.hero-tag { color:#7deaff; font-size:12px; letter-spacing:.18em; font-weight:800; margin-bottom:9px; }
.section-head { font-size:1.24rem; font-weight:850; color:#f2f8ff; margin:18px 0 12px; }
.panel-title { color:#77dfff; font-size:14px; font-weight:800; letter-spacing:.04em; margin-bottom:10px; }
.kpi {
  background:linear-gradient(145deg,#142f4a,#0d2238); border:1px solid #28516f;
  border-radius:16px; padding:15px 17px; min-height:116px;
  box-shadow:0 8px 26px rgba(0,0,0,.18); position:relative; overflow:hidden;
}
.kpi:before { content:""; position:absolute; left:0; top:0; bottom:0; width:3px; background:#27c8ec; }
.kpi-good:before { background:#21d6b1; }
.kpi-warn:before { background:#ffb454; }
.kpi-label { color:#9db9d3; font-size:13px; font-weight:700; }
.kpi-value { color:#f4fbff; font-size:clamp(22px,1.8vw,31px); font-weight:900; margin-top:10px; white-space:nowrap; }
.kpi-sub { color:#60d9e9; font-size:12px; margin-top:5px; }
.status-pill {
  display:inline-block; padding:5px 10px; border-radius:999px; color:#8ff1dc;
  background:rgba(15,185,151,.12); border:1px solid rgba(15,205,168,.34);
  font-size:12px; font-weight:800;
}
.strategy-text { color:#b8cde0; font-size:13px; line-height:1.65; }

/* Compact blue command-centre theme */
.stApp,[data-testid="stAppViewContainer"]{background:radial-gradient(ellipse at 50% 0%,#10385b 0%,#061629 38%,#040d1b 90%)!important;}
[data-testid="stHeader"]{background:transparent!important;}
[data-testid="stSidebar"],[data-testid="collapsedControl"]{display:revert!important;}
[data-testid="stSidebar"]{background:#081d31!important;border-right:1px solid #245b78;}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"]{padding:10px!important;}
.block-container{max-width:1920px;padding:2.5rem 1.15rem 1.2rem!important;}
[data-testid="stVerticalBlock"]{gap:.55rem;}
[data-testid="stHorizontalBlock"]{gap:.65rem;}
[data-testid="stVerticalBlockBorderWrapper"]{background:linear-gradient(150deg,#0c2941,#07192c)!important;border:1px solid #204d72!important;border-radius:10px!important;box-shadow:inset 0 0 20px #1687d00d,0 0 9px #1186ce12!important;padding:9px 11px!important;}
.hero{padding:9px 12px 12px;margin:0;border-radius:8px;background:linear-gradient(105deg,#081d35,#0a3354 50%,#081d35);text-align:center;border:1px solid #205779;box-shadow:0 0 22px #1679c32f}
.hero h1{font-size:clamp(1.25rem,2.55vw,2.05rem);text-shadow:0 0 18px #38baff50;font-weight:850;}
.hero p{font-size:.83rem;margin:.32rem 0 0;color:#a6cbdf!important;letter-spacing:.04em;}
.hero:after{display:none}
div[data-testid="stTabs"] [role="tablist"]{gap:5px;background:#091b30;padding:3px 6px;border-bottom:1px solid #2c6589;}
div[data-testid="stTabs"] button[role="tab"]{flex:1;justify-content:center;min-height:36px;background:linear-gradient(120deg,#0c2944,#091b30);border:1px solid #183e5b;border-radius:5px;font-size:.9rem}
div[data-testid="stTabs"] button[aria-selected="true"]{background:linear-gradient(135deg,#0b6093,#123a5c)!important;box-shadow:inset 0 0 13px #21bcff45;color:#e6fbff!important}
div[data-testid="stTabs"] [data-baseweb="tab-highlight"]{background:#3bcaff}
.section-head{font-size:1.02rem;margin:9px 0 5px;color:#e9f7ff;}
.panel-title,.dash-title{color:#dcefff;font-size:.83rem;font-weight:800;letter-spacing:.02em;margin:0 0 7px;}
.dash-title:before{content:"";display:inline-block;width:3px;height:14px;background:#43c9ff;box-shadow:0 0 10px #3bcaff;vertical-align:-2px;margin-right:7px;border-radius:2px;}
.kpi{min-height:92px;border-radius:9px;padding:10px 12px;background:linear-gradient(145deg,#103552,#0a2035);border-color:#205579;}
.kpi-value{margin-top:5px;font-size:clamp(17px,1.65vw,27px);}
.kpi-sub{font-size:11px;}
.dash-grid{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;}
.dash-grid.four{grid-template-columns:repeat(4,minmax(0,1fr))}
.dash-tile{border:1px solid #245675;border-radius:9px;background:linear-gradient(145deg,#0e304c,#0a2138);min-width:0;padding:9px 9px 8px;box-shadow:inset 0 0 12px #288ac315;}
.dash-tile.good{background:linear-gradient(145deg,#103a3e,#0a292e);border-color:#247467;}
.dash-tile.warn{border-color:#a66a36}
.dash-label{font-size:clamp(10px,.92vw,14px);color:#c9e1f3;white-space:normal;font-weight:650;}
.dash-value{font-size:clamp(16px,1.65vw,26px);font-weight:850;line-height:1.35;color:#f3fbff;white-space:nowrap;font-variant-numeric:tabular-nums;}
.dash-sub{font-size:clamp(9px,.73vw,12px);color:#79c6db;line-height:1.3;margin-top:3px;}
.dash-info{margin:0 0 10px;padding:10px 11px;border:1px solid #214b6e;background:linear-gradient(145deg,#0c2944,#071b30);border-radius:9px;box-shadow:inset 0 0 11px #1974b01c;}
.dash-info dl{margin:0;}
.dash-info dl div{display:flex;justify-content:space-between;gap:8px;align-items:baseline;font-size:12px;padding:5px 0;border-bottom:1px solid #1e49633d;}
.dash-info dl div:last-child{border:0}
.dash-info dt{color:#a9c7d9;white-space:nowrap;}
.dash-info dd{margin:0;color:#eff9ff;text-align:right;overflow-wrap:anywhere;}
.dash-flow{display:flex;justify-content:space-between;gap:5px;font-size:clamp(9px,.85vw,13px);color:#a6dafa;padding:9px 3px 3px;border-top:1px solid #26506c;flex-wrap:wrap}
.dash-flow b{color:#e5f5ff;}
.dash-table{border-collapse:collapse;width:100%;font-size:clamp(10px,.9vw,13px);color:#dcf1ff;font-variant-numeric:tabular-nums;}
.dash-table th,.dash-table td{padding:5px 6px;text-align:center;border-bottom:1px solid #1c4762;}
.dash-table th{background:#123753;font-weight:700;}
.dash-table td:first-child,.dash-table th:first-child{text-align:left;}
.dash-table td:last-child,.dash-table th:last-child{background:#0e393a;color:#9aeac2;}
.dash-benefit{padding:10px 8px;background:linear-gradient(135deg,#103b32,#082b30);border:1px solid #2b725a;border-radius:9px;text-align:center;color:#d3f9e5;margin-bottom:7px;}
.dash-benefit .dash-value{color:#6de5ac;}
.dash-benefit.negative{border-color:#a66a36;background:#332820}.dash-benefit.negative .dash-value{color:#ffbe86}
.dash-state{float:right;font-size:11px;color:#81e7b8;font-weight:600;letter-spacing:0}
.dash-note{font-size:11px;color:#92b6d0;line-height:1.4;}
div[data-testid="stPlotlyChart"]{border:0!important;background:transparent!important;padding:0!important;margin:0!important;border-radius:0!important;}
@media(max-width:1100px){.dash-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.dash-grid.four{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:700px){.block-container{padding:2.8rem .7rem 1rem!important}.dash-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.hero h1{font-size:1.3rem}.dash-tile{padding:9px}.dash-value{font-size:21px}.dash-label{font-size:12px}.dash-info dl div{font-size:12px}.dash-table{font-size:11px}div[data-testid="stTabs"] button[role="tab"]{font-size:12px;white-space:nowrap;flex:0 0 auto}}

</style>
""", unsafe_allow_html=True)

GROUPS = ["定速送风", "温度阈值控制", "双状态预测协调调控组"]
COLORS = {
    "定速送风": "#e5a64b",
    "温度阈值控制": "#f07862",
    "双状态预测协调调控组": "#20d6b2",
}

def metric_card(label, value, sub="", tone=""):
    cls = "kpi"
    if tone == "good":
        cls += " kpi-good"
    elif tone == "warn":
        cls += " kpi-warn"
    st.markdown(
        f'<div class="{cls}"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True
    )

def dark_chart(fig, height=350, legend=True):
    fig.update_layout(
        template="plotly_dark", height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(7,20,34,.55)",
        font=dict(color="#d8e8f7", size=12),
        margin=dict(l=28, r=25, t=58, b=42), hovermode="x unified",
        legend=dict(orientation="h", y=-.23, font=dict(color="#bcd2e5", size=11)) if legend else None,
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(112,157,190,.18)", zeroline=False,
                     tickfont=dict(color="#a9c0d9"), title_font=dict(color="#c4d8e9"))
    fig.update_yaxes(showgrid=True, gridcolor="rgba(112,157,190,.18)", zeroline=False,
                     tickfont=dict(color="#a9c0d9"), title_font=dict(color="#c4d8e9"))
    return fig

def trend_chart(df, column, title, y_title, color="#17d6bd", target=None, height=330):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df.time_h, y=df[column], mode="lines", name=title,
        line=dict(color=color, width=2.8),
        fill="tozeroy", fillcolor="rgba(23,214,189,.07)"
    ))
    if target is not None:
        fig.add_hline(y=target, line_dash="dash", line_color="#ffb454",
                      annotation_text=f"目标 {target:g} ℃", annotation_font_color="#ffca7d")
    fig.update_layout(title=dict(text=title, font=dict(size=17, color="#edf7ff")),
                      xaxis_title="仿真时间（h）", yaxis_title=y_title)
    return dark_chart(fig, height, False)

def comparison_chart(results, column, title, y_title, target=None, height=355):
    fig = go.Figure()
    for name in GROUPS:
        df = results[name]
        fig.add_trace(go.Scatter(
            x=df.time_h, y=df[column], mode="lines", name=name,
            line=dict(color=COLORS[name], width=3 if name == "双状态预测协调调控组" else 2.2)
        ))
    if target is not None:
        fig.add_hline(y=target, line_dash="dash", line_color="#ffb454")
    fig.update_layout(title=dict(text=title, font=dict(size=17, color="#edf7ff")),
                      xaxis_title="仿真时间（h）", yaxis_title=y_title)
    return dark_chart(fig, height)

def zone_heatmap(df):
    n = len(df)
    take = np.linspace(0, n-1, min(n,360)).astype(int)
    x = df.time_h.to_numpy()[take]
    z = np.vstack([df[f"zone_{i}_C"].to_numpy()[take] for i in range(1,9)])
    fig = go.Figure(go.Heatmap(
        x=x, y=[f"热区{i}" for i in range(1,9)], z=z,
        colorscale=[[0,"#164a70"],[0.45,"#1b9a9b"],[0.72,"#e1a44b"],[1,"#e85d5d"]],
        colorbar=dict(title=dict(text="温度（℃）",font=dict(color="#c7d9e8")),
                      tickfont=dict(color="#c7d9e8")),
        hovertemplate="时间：%{x:.2f} h<br>%{y}<br>温度：%{z:.2f} ℃<extra></extra>"
    ))
    fig.update_layout(title=dict(text="八个等效热区温度分布随时间变化",
                                 font=dict(size=17,color="#edf7ff")),
                      xaxis_title="仿真时间（h）",yaxis_title="等效热区")
    return dark_chart(fig,360,False)

@st.cache_data(show_spinner=False)
def calculate(settings, version="v22_8_fine_energy_search"):
    return run_all(settings, dt=300)

st.markdown("""
<div class="hero">
  <h1>🔋 储能电池舱双状态预测与智能协同调控平台</h1>
  <p>WT-CPCM　 |　 双状态预测　 |　 MPC协同控制　 |　 通风优化</p>
</div>
""", unsafe_allow_html=True)

st.sidebar.markdown("### 仿真工况与控制参数")
p1,p2,p3 = st.sidebar,st.sidebar,st.sidebar

with p1:
    with st.container(border=True):
        st.markdown('<div class="panel-title">运行工况 / OPERATING CONDITION</div>',unsafe_allow_html=True)
        ambient = st.slider("环境温度（℃）",15,45,30,1,key="ambient")
        initial = st.slider("电池初始温度（℃）",15,45,30,1,key="initial")
        rate = st.slider("等效热负荷倍率",0.50,1.80,1.15,0.05,key="rate")
        duration = st.slider("仿真运行时长（h）",1,48,48,1,key="duration")
        profile = st.selectbox("电池负荷时序",["完整充放电循环","恒定放电","间歇运行"],key="profile")

with p2:
    with st.container(border=True):
        st.markdown('<div class="panel-title">设备配置 / EQUIPMENT CONFIGURATION</div>',unsafe_allow_html=True)
        fan_type = st.selectbox("舱级风机",list(FAN_DB.keys()),key="fan_type")
        fans = st.number_input("风机数量",1,16,4,1,key="fans")
        ac_type = st.selectbox("空调机组",list(AC_DB.keys()),key="ac_type")
        fixed_speed = st.slider("定速送风风机转速比例",0.20,1.00,0.95,0.05,key="fixed_speed")
        fixed_valve_pct = st.slider("定速送风风阀开度（%）",20,100,50,5,key="fixed_valve")
        fixed_ac_pct = st.slider("定速送风空调负荷比例（%）",5,100,11,1,key="fixed_ac")

with p3:
    with st.container(border=True):
        st.markdown('<div class="panel-title">运行目标 / CONTROL OBJECTIVES</div>',unsafe_allow_html=True)
        target_t = st.slider("电池最高温度目标（℃）",32,45,38,1,key="target_t")
        target_spread = st.slider("八区温差目标（℃）",1.0,5.0,3.0,0.1,key="target_spread")
        prediction_minutes = st.slider("MPC预测时域（min）",10,60,20,5,key="prediction_minutes")
        st.markdown('<div class="strategy-text">控制器每5 min滚动更新；预测未来电池温度与PCM焓/液相状态，联合优化风机转速、风阀开度和空调负荷。</div>',unsafe_allow_html=True)

settings = Settings(
    ambient=float(ambient), initial=float(initial), rate=float(rate),
    duration_h=int(duration), profile=profile,
    fans=int(fans), fan_type=fan_type, ac_type=ac_type,
    fixed_speed=float(fixed_speed), fixed_valve=float(fixed_valve_pct/100),
    fixed_ac_fraction=float(fixed_ac_pct/100),
    target_t=float(target_t), target_spread=float(target_spread),
    prediction_minutes=int(prediction_minutes),
)

with st.spinner("正在运行三组同工况仿真与双状态预测……"):
    results = calculate(settings)

summaries = {name:summarize(results[name],settings) for name in GROUPS}
mpc = summaries["双状态预测协调调控组"]
mpc_df = results["双状态预测协调调控组"]
last = mpc_df.iloc[-1]
fixed = summaries["定速送风"]
threshold = summaries["温度阈值控制"]

saving_fixed = (fixed["系统总能耗（kWh）"]-mpc["系统总能耗（kWh）"])/max(1e-9,fixed["系统总能耗（kWh）"])*100
saving_threshold = (threshold["系统总能耗（kWh）"]-mpc["系统总能耗（kWh）"])/max(1e-9,threshold["系统总能耗（kWh）"])*100
mpc_pass = (mpc["电池最高温度（℃）"] <= target_t and
            mpc["八区最大温差（℃）"] <= target_spread)
comparison_pass = all(
    mpc[key] < min(summaries[name][key] for name in GROUPS if name != "双状态预测协调调控组")
    for key in ["电池最高温度（℃）", "平均电池温度（℃）", "八区最大温差（℃）", "系统总能耗（kWh）"]
)
comparison_checks = {
    "最高温度最低": mpc["电池最高温度（℃）"] < min(fixed["电池最高温度（℃）"], threshold["电池最高温度（℃）"]),
    "平均温度最低": mpc["平均电池温度（℃）"] < min(fixed["平均电池温度（℃）"], threshold["平均电池温度（℃）"]),
    "最大温差最低": mpc["八区最大温差（℃）"] < min(fixed["八区最大温差（℃）"], threshold["八区最大温差（℃）"]),
    "系统总能耗最低": mpc["系统总能耗（kWh）"] < min(fixed["系统总能耗（kWh）"], threshold["系统总能耗（kWh）"]),
}

home,prediction,control,compare,cad192 = st.tabs(["综合总览","双状态预测","MPC协同控制","三组工况性能对比","三维模型与CAD"])


def dash_panel(title, rows):
    content = "".join(f"<div><dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd></div>" for k,v in rows)
    st.markdown(f'<div class="dash-info"><div class="dash-title">{escape(title)}</div><dl>{content}</dl></div>', unsafe_allow_html=True)

def dash_tiles(items, four=False):
    cards = "".join(
        f'<div class="dash-tile {tone}"><div class="dash-label">{escape(label)}</div>'
        f'<div class="dash-value">{escape(value)}</div><div class="dash-sub">{escape(sub)}</div></div>'
        for label,value,sub,tone in items
    )
    st.markdown(f'<div class="dash-grid{" four" if four else ""}">{cards}</div>', unsafe_allow_html=True)

def compact_trend(fig, title, height=181):
    dark_chart(fig, height, True)
    fig.update_layout(title=dict(text=title,x=.015,y=.98,font=dict(size=13,color="#e5f6ff")),
                      margin=dict(l=45,r=42,t=52,b=30),
                      legend=dict(orientation="h",x=1,xanchor="right",y=1.05,yanchor="bottom",
                                  font=dict(size=10,color="#bbd8eb")),
                      xaxis_title="仿真时间 (h)", font=dict(size=10,color="#d7e7f4"))
    fig.update_xaxes(title_standoff=3,nticks=10)
    fig.update_yaxes(title_standoff=3,nticks=5)
    return fig

def cabin_view():
    # Interactive equipment layout schematic in metres; not an imported CAD mesh.
    fig = go.Figure()
    triangles = [(0,1,2),(0,2,3),(4,6,5),(4,7,6),(0,4,5),(0,5,1),
                 (1,5,6),(1,6,2),(2,6,7),(2,7,3),(3,7,4),(3,4,0)]
    def box(x,y,z,l,w,h,color,label,opacity=1):
        pts=[(x,y,z),(x+l,y,z),(x+l,y+w,z),(x,y+w,z),
             (x,y,z+h),(x+l,y,z+h),(x+l,y+w,z+h),(x,y+w,z+h)]
        p=np.array(pts)
        ii,jj,kk=zip(*triangles)
        fig.add_trace(go.Mesh3d(x=p[:,0],y=p[:,1],z=p[:,2],i=ii,j=jj,k=kk,
                    color=color,opacity=opacity,flatshading=True,name=label,
                    hovertemplate=label+"<extra></extra>",showlegend=False,
                    lighting=dict(ambient=.65,diffuse=.8,specular=.22,roughness=.65)))
    # Chassis and open cut-away enclosure (8200 x 2600 x 2438 mm)
    box(0,0,-.10,8.2,2.6,.12,"#849bad","舱体底板")
    box(0,2.55,0,8.2,.05,2.438,"#8397aa","舱体后壁",.35)
    box(0,0,0,.07,2.6,2.438,"#b7c7d1","端墙",.70)
    box(8.13,0,0,.07,2.6,2.438,"#a7bac9","端墙",.55)
    for x in [0,8.13]:
        for y in [0,2.53]:
            box(x,y,0,.07,.07,2.438,"#d2e1e8","舱体框架")
    for y in [0,2.53]:
        box(0,y,2.37,8.2,.07,.068,"#bbcdd9","舱体框架")
    for row,y in enumerate([.30,1.65]):
        for n in range(4):
            x=.95+1.69*n
            label=f"电池柜 {row*4+n+1}"
            box(x,y,.04,1.410,.675,1.987,"#23739f",label)
            front=y-.035 if row==0 else y+.675
            box(x+.045,front,.12,1.32,.035,1.83,"#14547b",label)
            box(x+1.27,front-.006,.93,.045,.04,.23,"#bbcad5","柜门把手")
    box(.18,.83,.80,.45,.90,.92,"#d3dce1","空调机组（位置示意）")
    for y,c,label in [(.60,"#27b6f2","送风管"),(1.92,"#f3a348","回风管")]:
        box(.55,y,2.12,7.20,.20,.17,c,label)
        for n in range(4):
            box(1.49+1.69*n,y-.06,1.99,.21,.32,.15,c,label)
    for y in [.40,.95,1.50,2.05]:
        box(7.96,y,1.55,.11,.42,.42,"#263f52","EC风机（位置示意）")
        theta=np.linspace(0,2*np.pi,40)
        fig.add_trace(go.Scatter3d(x=np.full_like(theta,7.94),y=y+.21+.18*np.cos(theta),
                        z=1.76+.18*np.sin(theta),mode="lines",line=dict(color="#8ebdd8",width=5),
                        hoverinfo="skip",showlegend=False))
    fig.update_layout(height=335,margin=dict(l=0,r=0,t=0,b=0),paper_bgcolor="rgba(0,0,0,0)",
        scene=dict(bgcolor="rgba(0,0,0,0)",xaxis=dict(visible=False),yaxis=dict(visible=False),
        zaxis=dict(visible=False),aspectmode="manual",aspectratio=dict(x=3.2,y=1.05,z=.95),
        camera=dict(eye=dict(x=1.35,y=-2.05,z=1.28),center=dict(x=0,y=0,z=-.05))),
        uirevision="cabin_layout")
    return fig

def overview_table():
    rows=[("最高温度 (℃)","电池最高温度（℃）"),("平均温度 (℃)","平均电池温度（℃）"),
          ("最大温差 (℃)","八区最大温差（℃）"),("系统总能耗 (kWh)","系统总能耗（kWh）")]
    html='<table class="dash-table"><thead><tr><th>评价指标</th><th>定速送风</th><th>温度阈值</th><th>双预测MPC</th></tr></thead><tbody>'
    for label,key in rows:
        html+=f"<tr><td>{label}</td>"+"".join(f"<td>{summaries[n][key]:.2f}</td>" for n in GROUPS)+"</tr>"
    st.markdown(html+"</tbody></table>",unsafe_allow_html=True)

with home:
    config_col,main_col = st.columns([1.08,5.35],gap="small")
    with config_col:
        dash_panel("运行工况",[("环境温度",f"{ambient} ℃"),("电池初始温度",f"{initial} ℃"),
            ("等效热负荷倍率",f"{rate:.2f}"),("仿真运行时长",f"{duration} h"),("电池负荷时序",profile)])
        dash_panel("设备配置",[("舱级风机",fan_type),("风机数量",fans),("空调机组",ac_type)])
        dash_panel("控制参数",[("预测时域",f"{prediction_minutes} min"),("滚动步长","5 min"),
            ("温度目标",f"{target_t:.1f} ℃"),("最大温差",f"{target_spread:.1f} ℃")])
        st.caption("展开左侧设置栏可修改仿真工况及设备参数。")
    with main_col:
        with st.container(border=True):
            st.markdown('<div class="dash-title">双状态预测核心指标（当前仿真结果）<span class="dash-state">● 仿真完成</span></div>',unsafe_allow_html=True)
            dash_tiles([
                ("预测最高温度",f'{mpc["电池最高温度（℃）"]:.2f} ℃',f"目标 ≤ {target_t:.1f} ℃","good" if mpc["电池最高温度（℃）"]<=target_t else "warn"),
                ("预测平均温度",f'{mpc["平均电池温度（℃）"]:.2f} ℃',"全时域平均值",""),
                ("预测最大温差",f'{mpc["八区最大温差（℃）"]:.2f} ℃',f"目标 ≤ {target_spread:.1f} ℃","good" if mpc["八区最大温差（℃）"]<=target_spread else "warn"),
                ("PCM末端液相率",f'{mpc["PCM末端液相率（%）"]:.1f} %',"相变进程",""),
                ("PCM剩余储热能力",f'{mpc["PCM剩余储热能力（MJ）"]:.2f} MJ',"剩余潜热",""),
                ("系统总能耗",f'{mpc["系统总能耗（kWh）"]:.2f} kWh',f"较定速节能 {saving_fixed:.1f}%","good" if saving_fixed>0 else "warn")])
        model_col,trend_col=st.columns(2,gap="small")
        with model_col:
            with st.container(border=True):
                st.markdown('<div class="dash-title">电池舱三维结构示意　<span style="font-size:11px;color:#5bd0ff;">● 送风</span>　<span style="font-size:11px;color:#ffb45c;">● 回风</span></div>',unsafe_allow_html=True)
                st.plotly_chart(cabin_view(),use_container_width=True,theme=None,key="overview_cabin",config={"displayModeBar":False})
                st.markdown('<div class="dash-flow"><b>风域重构</b> → <b>WT-CPCM</b> → <b>双状态预测</b> → <b>MPC协同控制</b></div><div class="dash-note">2列×4柜布局 · 可拖动旋转 · 非原始CAD模型</div>',unsafe_allow_html=True)
        with trend_col:
            with st.container(border=True):
                fig=go.Figure()
                for col,label,color in [("Tmax_C","最高温度","#ffc181"),("Tmean_C","平均温度","#60bdff"),("Tmin_C","最低温度","#54dbc8")]:
                    fig.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df[col],name=label,mode="lines",line=dict(color=color,width=1.6)))
                fig.update_yaxes(title_text="温度 (℃)")
                st.plotly_chart(compact_trend(fig,"电池温度分布"),use_container_width=True,theme=None,key="overview_temp",config={"displayModeBar":False})
                fig=go.Figure()
                fig.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.PCM_T_C,name="等效温度",line=dict(color="#c2a0ff",width=1.8)))
                fig.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.PCM_remaining_MJ,name="剩余储热",yaxis="y2",line=dict(color="#48d9c6",width=1.8)))
                fig.update_layout(yaxis_title="温度 (℃)",yaxis2=dict(overlaying="y",side="right",title=dict(text="储热 (MJ)",font=dict(color="#48d9c6",size=10)),tickfont=dict(color="#48d9c6",size=10),showgrid=False))
                st.plotly_chart(compact_trend(fig,"PCM 状态趋势"),use_container_width=True,theme=None,key="overview_pcm",config={"displayModeBar":False})
    control_col,compare_col,benefit_col=st.columns([3.25,2.3,.86],gap="small")
    with control_col:
        with st.container(border=True):
            st.markdown('<div class="dash-title">MPC末端控制决策与设备响应</div>',unsafe_allow_html=True)
            dash_tiles([
                ("风机转速指令",f'{last["fan_speed"]*100:.1f} %',f'累计用电 {last["fan_energy_kWh"]:.2f} kWh',""),
                ("空调负荷指令",f'{last["ac_fraction"]*100:.1f} %',f'累计用电 {last["ac_energy_kWh"]:.2f} kWh',""),
                ("风阀开度指令",f'{last["valve_pct"]:.1f} %',"末端控制开度",""),
                ("末端总风量",f'{last["airflow_m3h"]:.0f} m³/h',f'累计运行 {last["fan_runtime_h"]:.2f} h',"")],four=True)
            st.markdown(f'<div class="dash-note">{"● 本轮温度与温差目标均达成" if mpc_pass else "● 本轮尚未同时满足温控目标"}　 |　 仿真周期 5 min</div>',unsafe_allow_html=True)
    with compare_col:
        with st.container(border=True):
            st.markdown('<div class="dash-title">双状态预测协同调控的综合对比</div>',unsafe_allow_html=True)
            overview_table()
    with benefit_col:
        spread_save=(threshold["八区最大温差（℃）"]-mpc["八区最大温差（℃）"])/max(1e-9,threshold["八区最大温差（℃）"])*100
        for value,label in [(spread_save,"区域最大温差"),(saving_threshold,"系统总能耗")]:
            direction="↓" if value>=0 else "↑"
            action="降低" if value>=0 else "增加"
            st.markdown(f'<div class="dash-benefit{' negative' if value<0 else ''}"><div class="dash-value">{direction} {abs(value):.1f}%</div><div class="dash-label">{label}{action}</div><div class="dash-sub">相对温度阈值控制</div></div>',unsafe_allow_html=True)
    st.caption("当前显示为八区降阶模型仿真计算值，非实测或CFD结果。三维结构为设备布局示意。")


with prediction:
    st.markdown('<div class="section-head">02 / 双状态预测核心指标</div>',unsafe_allow_html=True)
    if mpc_pass:
        st.markdown('<span class="status-pill">● 当前工况达到温度与温差设定目标</span>',unsafe_allow_html=True)
    else:
        st.warning("当前工况未同时达到最高温度和八区温差目标，请查看控制响应与设备能力。")
    if comparison_pass:
        st.success("本轮实际计算通过四项综合对比：双预测组最高温度、平均温度、最大温差和系统总能耗均低于另外两组。")
    else:
        failed = [label for label, passed in comparison_checks.items() if not passed]
        st.warning("本轮实际计算尚未实现四项指标全面领先，未通过项：" + "、".join(failed) + "。下方曲线、指标表和CSV均展示本轮计算值，不以目标值替代结果。")

    k1,k2,k3,k4,k5,k6 = st.columns(6,gap="small")
    with k1:
        metric_card("预测最高温度",f'{mpc["电池最高温度（℃）"]:.2f} ℃',f'目标 ≤ {target_t:.1f} ℃',"good" if mpc["电池最高温度（℃）"]<=target_t else "warn")
    with k2:
        metric_card("预测平均温度",f'{mpc["平均电池温度（℃）"]:.2f} ℃',"全时域平均值")
    with k3:
        metric_card("八区最大温差",f'{mpc["八区最大温差（℃）"]:.2f} ℃',f'目标 ≤ {target_spread:.1f} ℃',"good" if mpc["八区最大温差（℃）"]<=target_spread else "warn")
    with k4:
        metric_card("PCM末端液相率",f'{mpc["PCM末端液相率（%）"]:.1f} %',"相变进程")
    with k5:
        metric_card("PCM剩余储热能力",f'{mpc["PCM剩余储热能力（MJ）"]:.2f} MJ',"剩余潜热")
    with k6:
        metric_card("系统总能耗",f'{mpc["系统总能耗（kWh）"]:.2f} kWh',f'较定速送风降低 {saving_fixed:.1f}%',"good" if saving_fixed>0 else "warn")

    st.markdown('<div class="section-head">03 / 双状态预测协调调控的综合优势</div>',unsafe_allow_html=True)
    adv1,adv2,adv3,adv4 = st.columns(4,gap="small")
    with adv1:
        metric_card("最高温度降低",
                    f'{fixed["电池最高温度（℃）"]-mpc["电池最高温度（℃）"]:.2f} / {threshold["电池最高温度（℃）"]-mpc["电池最高温度（℃）"]:.2f} ℃',
                    "较定速送风 / 较温度阈值控制")
    with adv2:
        metric_card("平均温度降低",
                    f'{fixed["平均电池温度（℃）"]-mpc["平均电池温度（℃）"]:.2f} / {threshold["平均电池温度（℃）"]-mpc["平均电池温度（℃）"]:.2f} ℃',
                    "较定速送风 / 较温度阈值控制")
    with adv3:
        metric_card("八区最大温差降低",
                    f'{fixed["八区最大温差（℃）"]-mpc["八区最大温差（℃）"]:.2f} / {threshold["八区最大温差（℃）"]-mpc["八区最大温差（℃）"]:.2f} ℃',
                    "较定速送风 / 较温度阈值控制")
    with adv4:
        metric_card("系统能耗降低",
                    f'{saving_fixed:.1f} / {saving_threshold:.1f} %',
                    "较定速送风 / 较温度阈值控制")

    st.markdown('<div class="section-head">04 / 电池温度预测与分布趋势</div>',unsafe_allow_html=True)
    a,b = st.columns([1.35,1],gap="large")
    with a:
        st.plotly_chart(trend_chart(mpc_df,"Tmax_C","电池最高温度预测趋势","温度（℃）","#ff9b63",target_t),use_container_width=True,theme=None)
    with b:
        st.plotly_chart(trend_chart(mpc_df,"Tmean_C","电池平均温度预测趋势","温度（℃）","#4fb8ff"),use_container_width=True,theme=None)

    band = go.Figure()
    band.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.Tmax_C,mode="lines",name="最高温度",
                              line=dict(color="#ff9b63",width=2.5)))
    band.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.Tmean_C,mode="lines",name="平均温度",
                              line=dict(color="#4fb8ff",width=2.5)))
    band.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.Tmin_C,mode="lines",name="最低温度",
                              line=dict(color="#56d6b0",width=2.5),fill="tonexty",
                              fillcolor="rgba(79,184,255,.08)"))
    band.update_layout(title=dict(text="电池温度分布包络（最高 / 平均 / 最低）",
                                  font=dict(size=17,color="#edf7ff")),
                       xaxis_title="仿真时间（h）",yaxis_title="温度（℃）")
    st.plotly_chart(dark_chart(band,330),use_container_width=True,theme=None)
    st.plotly_chart(zone_heatmap(mpc_df),use_container_width=True,theme=None)
    st.caption("八区热图来自模型内部八个等效热区状态，不代表CFD空间网格云图或实测温度场。")

    st.markdown('<div class="section-head">05 / PCM储热状态与相变趋势</div>',unsafe_allow_html=True)
    c,d,e = st.columns(3,gap="large")
    with c:
        st.plotly_chart(trend_chart(mpc_df,"PCM_T_C","PCM等效温度","温度（℃）","#b18cff"),use_container_width=True,theme=None)
    with d:
        st.plotly_chart(trend_chart(mpc_df,"PCM_liquid","PCM液相率 / 相变进程","液相率（0–1）","#ffbf69"),use_container_width=True,theme=None)
    with e:
        st.plotly_chart(trend_chart(mpc_df,"PCM_remaining_MJ","PCM剩余储热能力","剩余潜热（MJ）","#42d9c2"),use_container_width=True,theme=None)

with control:
    st.markdown('<div class="section-head">MPC控制决策与设备响应</div>',unsafe_allow_html=True)
    q1,q2,q3,q4 = st.columns(4,gap="small")
    with q1:
        metric_card("风机转速指令",f'{last["fan_speed"]*100:.1f} %',f'风机累计用电 {last["fan_energy_kWh"]:.2f} kWh')
    with q2:
        metric_card("空调负荷指令",f'{last["ac_fraction"]*100:.1f} %',f'空调累计用电 {last["ac_energy_kWh"]:.2f} kWh')
    with q3:
        metric_card("风阀开度指令",f'{last["valve_pct"]:.1f} %',f'风阀及辅助用电 {last["valve_energy_kWh"]+last["aux_energy_kWh"]:.2f} kWh')
    with q4:
        metric_card("末端总风量",f'{last["airflow_m3h"]:.0f} m³/h',f'风机累计运行 {last["fan_runtime_h"]:.2f} h')

    u1,u2 = st.columns(2,gap="large")
    with u1:
        st.plotly_chart(trend_chart(mpc_df,"fan_speed","风机转速调节轨迹","转速比例（0–1）","#4fb8ff"),use_container_width=True,theme=None)
    with u2:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.ac_fraction,mode="lines",name="空调负荷",
                                 line=dict(color="#ff9b63",width=2.8),fill="tozeroy",
                                 fillcolor="rgba(255,155,99,.08)"))
        fig.add_trace(go.Scatter(x=mpc_df.time_h,y=mpc_df.valve_pct/100,mode="lines",name="风阀开度",
                                 line=dict(color="#b18cff",width=2.5)))
        fig.update_layout(title=dict(text="空调负荷与风阀开度协同指令",
                                     font=dict(size=17,color="#edf7ff")),
                          xaxis_title="仿真时间（h）",yaxis_title="控制比例（0–1）")
        st.plotly_chart(dark_chart(fig,330),use_container_width=True,theme=None)

    with st.expander("查看三种控制策略说明"):
        st.markdown("""
        - **定速送风：** 风机按固定转速运行，风阀保持固定开度；空调按固定负荷和温度回差启停，不进行预测优化。
        - **温度阈值控制：** 根据当前最高温度分档调节风机与空调，并依据当前八区温差调整风阀开度；利用当前分区温度反馈修正冷量分配，不预测未来状态。
        - **双状态预测协调调控组：** 每5 min滚动预测八区电池温度与PCM焓/液相状态，联合搜索风机转速、风阀开度和空调负荷；优先压低最高温度、平均温度和温差，再在满足热约束的候选动作中优化系统能耗。
        """)
    st.caption("本页面结果为降阶热网络模型计算值，不是电池实测结果或Fluent CFD验证结果。模型参数仍需通过实验、设备曲线和实物边界条件进一步标定。")

with compare:
    st.markdown('<div class="section-head">三组同工况性能对比</div>',unsafe_allow_html=True)
    c1,c2,c3 = st.columns(3,gap="medium")
    with c1:
        st.markdown('<div class="strategy-text"><b>定速送风</b><br>固定风机转速、固定风阀开度；空调按固定负荷及温度回差启停。</div>',unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="strategy-text"><b>温度阈值控制</b><br>按当前最高温度分档调节风机与空调，并按当前八区温差调节风阀；不使用未来状态预测。</div>',unsafe_allow_html=True)
    with c3:
        st.markdown('<div class="strategy-text"><b>双状态预测协调调控组</b><br>预测电池温度与PCM储热状态，滚动优化风机、风阀和空调协同指令。</div>',unsafe_allow_html=True)

    d1,d2,d3,d4 = st.columns(4,gap="small")
    with d1:
        metric_card("最高温度较定速送风降低",f'{fixed["电池最高温度（℃）"]-mpc["电池最高温度（℃）"]:.2f} ℃',"双状态预测协调调控组对比")
    with d2:
        metric_card("平均温度较定速送风降低",f'{fixed["平均电池温度（℃）"]-mpc["平均电池温度（℃）"]:.2f} ℃',"双状态预测协调调控组对比")
    with d3:
        metric_card("最大温差较定速送风降低",f'{fixed["八区最大温差（℃）"]-mpc["八区最大温差（℃）"]:.2f} ℃',"双状态预测协调调控组对比")
    with d4:
        metric_card("系统总能耗较定速送风降低",f'{saving_fixed:.1f} %',f'较温度阈值控制降低 {saving_threshold:.1f} %')

    st.markdown('<div class="section-head">七项核心评价指标与补充运行指标</div>',unsafe_allow_html=True)
    metric_rows = [
        ("电池最高温度（℃）","电池最高温度（℃）"),
        ("八区最大温差（℃）","八区最大温差（℃）"),
        ("平均电池温度（℃）","平均电池温度（℃）"),
        ("超温累计时间（h）","超温累计时间（h）"),
        ("风机累计能耗（kWh）","风机累计能耗（kWh）"),
        ("空调累计能耗（kWh）","空调累计能耗（kWh）"),
        ("系统总能耗（kWh）","系统总能耗（kWh）"),
        ("八区温差超限累计时间（h）","八区温差超限累计时间（h）"),
        ("风阀及辅助能耗（kWh）","风阀及辅助能耗（kWh）"),
        ("风机运行时间（h）","风机运行时间（h）"),
        ("空调运行时间（h）","空调运行时间（h）"),
    ]
    table = pd.DataFrame(
        {name:[summaries[name][key] for _,key in metric_rows] for name in GROUPS},
        index=[label for label,_ in metric_rows]
    )
    st.dataframe(table,use_container_width=True)

    st.caption("八区最大温差：模型把电池舱简化为8个等效热区；每个时刻计算8个热区温度中的最高值减最低值，再取整个仿真时段的最大值。它反映分区温度均匀性，不是144个电芯之间的单体温差。")
    tabs = st.tabs(["① 温度与温差","② 累计能耗","③ 设备响应","④ PCM状态","⑤ 设备参数"])
    with tabs[0]:
        st.plotly_chart(comparison_chart(results,"Tmax_C","电池最高温度变化","温度（℃）",target_t),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"Tmean_C","电池平均温度变化","温度（℃）"),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"dTmax_C","八区最大温差变化","温差（℃）",target_spread),use_container_width=True,theme=None)
    with tabs[1]:
        st.plotly_chart(comparison_chart(results,"total_energy_kWh","热管理系统累计总能耗","累计能耗（kWh）"),use_container_width=True,theme=None)
        fig = go.Figure()
        for col,label in [("fan_energy_kWh","风机"),("ac_energy_kWh","空调"),("valve_energy_kWh","风阀"),("aux_energy_kWh","辅助设备")]:
            fig.add_trace(go.Bar(name=label,x=GROUPS,y=[results[n][col].iloc[-1] for n in GROUPS]))
        fig.update_layout(barmode="stack",title="三组系统总能耗构成",yaxis_title="能耗（kWh）")
        st.plotly_chart(dark_chart(fig,360),use_container_width=True,theme=None)
    with tabs[2]:
        for col,title,unit in [
            ("fan_speed","风机转速指令","比例（0–1）"),
            ("ac_fraction","空调负荷指令","比例（0–1）"),
            ("valve_pct","电动风阀开度","开度（%）"),
            ("airflow_m3h","总送风量","风量（m³/h）"),
        ]:
            st.plotly_chart(comparison_chart(results,col,title,unit),use_container_width=True,theme=None)
    with tabs[3]:
        st.plotly_chart(comparison_chart(results,"PCM_T_C","PCM等效温度变化","温度（℃）"),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"PCM_liquid","PCM液相率变化","液相率（0–1）"),use_container_width=True,theme=None)
        st.plotly_chart(comparison_chart(results,"PCM_remaining_MJ","PCM剩余储热能力变化","剩余储热（MJ）"),use_container_width=True,theme=None)
    with tabs[4]:
        st.subheader("风机参数库")
        st.dataframe(pd.DataFrame(FAN_DB).T,use_container_width=True)
        st.subheader("空调参数库")
        st.dataframe(pd.DataFrame(AC_DB).T,use_container_width=True)
        st.subheader("WT-CPCM材料参数")
        st.dataframe(pd.DataFrame([
            ["密度",1100,"kg/m³"],["比热容",1740,"J/(kg·K)"],
            ["导热系数",3.5,"W/(m·K)"],["相变温区","38–43","℃"],
            ["相变潜热",120,"kJ/kg"],
        ],columns=["参数","数值","单位"]),use_container_width=True)

    st.divider()
    left,right = st.columns(2)
    with left:
        st.download_button(
            "下载三组评价指标 CSV",
            table.to_csv(encoding="utf-8-sig").encode("utf-8-sig"),
            file_name="thermal_management_summary_v21_3.csv",
            mime="text/csv",use_container_width=True
        )
    with right:
        all_df = pd.concat([df.assign(控制策略=name) for name,df in results.items()],ignore_index=True)
        st.download_button(
            "下载全时序仿真数据 CSV",
            all_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="thermal_management_timeseries_v21_3.csv",
            mime="text/csv",use_container_width=True
        )


with cad192:
    st.markdown('<div class="section-head">储能电池舱三维结构示意</div>',unsafe_allow_html=True)
    st.plotly_chart(cabin_view(),use_container_width=True,theme=None,key="cad_cabin")
    st.caption("按2列×4柜结构绘制的交互示意模型，非原始GLB/CAD几何文件。")
    cad_root = Path(__file__).resolve().parent / "models" / "cad192"
    try:
        topology, pcm_model = load_cad_assets(cad_root)
        cad_assets_error = None
    except Exception as exc:
        topology, pcm_model = None, None
        cad_assets_error = f"{type(exc).__name__}: {exc}"

    if cad_assets_error:
        st.markdown('<div class="section-head">目标CAD模型 / 192状态预测与闭环协同控制</div>',unsafe_allow_html=True)
        st.error("CAD拓扑资源未能完整加载，已保护网站主页面和三组对照功能。")
        st.code(cad_assets_error)
        st.info("请将v20.1升级包中的 models/cad192/topology/ 五个ASCII命名CSV完整上传到同名目录，然后重新部署。")
    else:
        st.markdown('<div class="section-head">目标CAD模型 / 192状态预测与闭环协同控制</div>',unsafe_allow_html=True)
        st.markdown("""
        <div class="strategy-text">
        本页直接调用Stage15 v4.7.1目标CAD拓扑，不使用首页8区降阶模型替代。模型状态为144个电芯温度、24个PCM焓和24个PCM历史最高温度，共192个状态。闭环模式通过风机转速、风阀开度、空调负荷标定曲线更新24区空气侧换热和送风温度，再由新状态反馈到下一控制周期。
        </div>
        """,unsafe_allow_html=True)

        topology_cols = st.columns(7,gap="small")
        topo_metrics = [
            ("电芯温度状态","144"),("PCM焓状态","24"),("PCM历史温度","24"),
            ("ODE总状态","192"),("电芯—PCM候选边","168"),
            ("电芯空气隙边","204"),("包间空气隙","5")]
        for col,(label,value) in zip(topology_cols,topo_metrics):
            with col:
                metric_card(label,value,"Stage15 v4.7.1 CAD拓扑")

        st.warning("原始CAD拓扑文件仍将A/B与SG方向标记为待原生SolidWorks核对；参数模板的mapping_status默认为NOT_CONFIRMED_IN_NATIVE_SOLIDWORKS。未完成核对前，正式预测会被拦截。5个29 mm包间隙按空气隙处理，不建立包间固体接触。")
        st.info("WT-CPCM Stage II/III当前采用最高温度历史窗口代理，而非已辨识的反应动力学。默认未授权。只有完成材料动力学验证或明确接受该代理用于探索性计算后，才可在下方勾选授权。")

        run_tab, evidence_tab, topology_tab = st.tabs(["模型运行与结果","证据台账审查","CAD拓扑与输入模板"])
        with run_tab:
            mode = st.radio("计算模式",["192状态开环预测","192状态闭环MPC"],horizontal=True,key="v20_mode")
            st.markdown('<div class="section-head">A / 输入文件</div>',unsafe_allow_html=True)
            c1,c2,c3 = st.columns(3,gap="medium")
            with c1:
                param_file = st.file_uploader("192状态参数 JSON",type=["json"],key="v20_param")
            with c2:
                heat_file = st.file_uploader("144芯逐芯净热源 CSV",type=["csv"],key="v20_heat")
            with c3:
                air_file = st.file_uploader("空气边界 CSV",type=["csv"],key="v20_air")
            c4,c5 = st.columns(2,gap="medium")
            with c4:
                if mode == "192状态开环预测":
                    gair_file = st.file_uploader("24区PCM—空气无量纲倍率 CSV（1.0=参数基准）",type=["csv"],key="v20_gair_open")
                    actuator_file = None
                else:
                    gair_file = st.file_uploader("24区PCM—空气无量纲倍率 CSV（1.0=参数基准）",type=["csv"],key="v20_gair_scale")
            with c5:
                if mode == "192状态闭环MPC":
                    actuator_file = st.file_uploader("风机/风阀/空调标定映射 JSON",type=["json"],key="v20_actuator")
                else:
                    actuator_file = None
                    st.markdown("**开环模式**：风机状态与空气侧换热导由输入时序给定，不搜索控制动作。")

            st.markdown('<div class="section-head">B / 计算设置</div>',unsafe_allow_html=True)
            c6,c7,c8,c9 = st.columns(4,gap="small")
            with c6:
                initial_192 = st.number_input("初始电芯/PCM温度（℃）",min_value=5.0,max_value=65.0,value=30.0,step=0.5,key="v20_initial")
            with c7:
                target_192_t = st.number_input("最高温度目标（℃）",min_value=20.0,max_value=65.0,value=38.0,step=0.5,key="v20_target_t")
            with c8:
                target_192_dt = st.number_input("最大温差目标（℃）",min_value=0.5,max_value=15.0,value=3.0,step=0.5,key="v20_target_dt")
            with c9:
                interval_192 = st.selectbox("MPC控制周期",[300,600,900,1800,3600],index=3,format_func=lambda x:f"{x//60} min",key="v20_interval")
            c10,c11,c12 = st.columns(3,gap="small")
            with c10:
                horizon_192 = st.selectbox("MPC预测时域",[1800,3600,7200,14400],index=1,format_func=lambda x:f"{x//60} min",key="v20_horizon")
            with c11:
                levels_192 = st.selectbox("每类设备候选档位",[2,3],index=0,key="v20_levels")
            with c12:
                proxy_approval = st.checkbox("我已知悉并允许Stage II/III温度窗口代理用于探索性计算",value=False,key="v20_proxy_approval")
            st.caption("开环模式只运行192状态热网络；闭环MPC模式每个控制周期对风机、风阀、空调候选组合进行滚动预测，按温度、温差和设备能耗目标选取动作。候选档位越多、控制周期越短，计算时间越长。")

            required_uploads = [param_file,heat_file,air_file,gair_file]
            if mode == "192状态闭环MPC":
                required_uploads.append(actuator_file)
            ready = all(x is not None for x in required_uploads)
            if not ready:
                st.caption("上传当前模式所需文件后，计算按钮将启用。所有输入CSV都必须包含dataset_id、source_type和target_model_id来源追溯列。")
            input_signature = None
            if ready:
                digest = hashlib.sha256()
                for uploaded in required_uploads:
                    digest.update(uploaded.getvalue())
                digest.update(str((mode,initial_192,target_192_t,target_192_dt,interval_192,horizon_192,levels_192,proxy_approval)).encode("utf-8"))
                input_signature = digest.hexdigest()
                if st.session_state.get("v20_input_signature") != input_signature:
                    st.session_state.pop("v20_result_192",None)
                    st.session_state.pop("v20_summary_192",None)
                    st.session_state.pop("v20_mode_192",None)
                    st.session_state["v20_input_signature"] = input_signature
            run_button = st.button("运行目标CAD模型",type="primary",disabled=not ready,key="v20_run")
            if run_button:
                try:
                    params = json.loads(param_file.getvalue().decode("utf-8-sig"))
                    heat_df = pd.read_csv(heat_file)
                    air_df = pd.read_csv(air_file)
                    gair_df = pd.read_csv(gair_file)
                    if mode == "192状态开环预测":
                        with st.spinner("正在运行144芯—24区PCM的192状态BDF预测……"):
                            result_192 = run_open_loop(
                                cad_root,params,heat_df,air_df,gair_df,T0=float(initial_192),
                                allow_stage2_stage3_proxy=bool(proxy_approval))
                        summary_192 = summarize_192(result_192,float(target_192_t),float(target_192_dt))
                    else:
                        actuator = json.loads(actuator_file.getvalue().decode("utf-8-sig"))
                        with st.spinner("正在运行192状态BDF预测与滚动MPC候选动作搜索，请稍候……"):
                            result_192 = run_closed_loop_mpc(
                                cad_root,params,heat_df,air_df,gair_df,actuator,
                                T0=float(initial_192),target_temp_C=float(target_192_t),
                                target_spread_C=float(target_192_dt),control_interval_s=int(interval_192),
                                prediction_horizon_s=int(horizon_192),max_fan_levels=int(levels_192),
                                max_valve_levels=int(levels_192),max_ac_levels=int(levels_192),
                                allow_stage2_stage3_proxy=bool(proxy_approval))
                        summary_192 = summarize_192(result_192,float(target_192_t),float(target_192_dt))
                    st.session_state["v20_result_192"] = result_192
                    st.session_state["v20_summary_192"] = summary_192
                    st.session_state["v20_mode_192"] = mode
                    st.session_state["v20_input_signature"] = input_signature
                    st.success("目标CAD模型计算完成。以下指标来自本次上传数据与本次模型计算。")
                except Exception as exc:
                    st.error(f"计算未完成：{exc}")
                    st.caption("请检查参数来源、原生SolidWorks方向映射、输入数据时间轴、24区换热数据和执行器标定曲线。")

            if ("v20_result_192" in st.session_state and
                    st.session_state.get("v20_mode_192") == mode and
                    st.session_state.get("v20_input_signature") == input_signature):
                result_192 = st.session_state["v20_result_192"]
                summary_192 = st.session_state["v20_summary_192"]
                st.markdown('<div class="section-head">C / 本次计算结果</div>',unsafe_allow_html=True)
                m1,m2,m3,m4 = st.columns(4,gap="small")
                with m1: metric_card("最高电芯温度",f'{summary_192["最高电芯温度_C"]:.2f} ℃',"144芯时序最大值")
                with m2: metric_card("最大芯间温差",f'{summary_192["最大芯间温差_C"]:.2f} ℃',"全时域最大值")
                with m3: metric_card("时间加权平均温度",f'{summary_192["时间加权平均电芯温度_C"]:.2f} ℃',"按时间积分平均")
                with m4:
                    if "系统总能耗_kWh" in summary_192:
                        metric_card("系统总能耗",f'{summary_192["系统总能耗_kWh"]:.3f} kWh',"风机+空调+风阀+辅助")
                    else:
                        metric_card("模型状态数","192","开环预测未计算设备能耗")
                st.json(summary_192)

                temp_fig = go.Figure()
                for col,label,color,width in [
                    ("Tmax_C","最高电芯温度","#ff9b63",2.8),
                    ("Tmean_C","平均电芯温度","#4fb8ff",2.5),
                    ("Tmin_C","最低电芯温度","#56d6b0",2.2)]:
                    temp_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192[col],name=label,line=dict(color=color,width=width)))
                temp_fig.add_hline(y=float(target_192_t),line_dash="dash",line_color="#ffb454",annotation_text="温度目标")
                temp_fig.update_layout(title="144芯温度包络",xaxis_title="时间（h）",yaxis_title="温度（℃）")
                st.plotly_chart(dark_chart(temp_fig,350),use_container_width=True,theme=None)

                spread_fig = go.Figure()
                spread_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.dTmax_C,name="144芯最大温差",line=dict(color="#55d6b0",width=2.8),fill="tozeroy"))
                spread_fig.add_hline(y=float(target_192_dt),line_dash="dash",line_color="#ffb454",annotation_text="温差目标")
                spread_fig.update_layout(title="144芯最大温差趋势",xaxis_title="时间（h）",yaxis_title="温差（℃）")
                st.plotly_chart(dark_chart(spread_fig,300),use_container_width=True,theme=None)

                cell_cols = [c for c in result_192.columns if c.startswith("T_") and c.endswith("_C")]
                if cell_cols:
                    cell_heat = go.Figure(go.Heatmap(
                        x=result_192.time_h,y=cell_cols,z=result_192[cell_cols].to_numpy().T,
                        colorscale=[[0,"#164a70"],[0.45,"#1b9a9b"],[0.72,"#e1a44b"],[1,"#e85d5d"]],
                        colorbar=dict(title="温度（℃）")))
                    cell_heat.update_layout(title="144个电芯温度分布时序图",xaxis_title="时间（h）",yaxis_title="Cell_ID")
                    st.plotly_chart(dark_chart(cell_heat,520,False),use_container_width=True,theme=None)

                pcm_cols = [c for c in result_192.columns if c.startswith("TP_PCM_") and c.endswith("_C")]
                if pcm_cols:
                    pcm_heat = go.Figure(go.Heatmap(
                        x=result_192.time_h,y=pcm_cols,z=result_192[pcm_cols].to_numpy().T,
                        colorscale="Viridis",colorbar=dict(title="温度（℃）")))
                    pcm_heat.update_layout(title="24个PCM区域温度分布",xaxis_title="时间（h）",yaxis_title="PCM区域")
                    st.plotly_chart(dark_chart(pcm_heat,380,False),use_container_width=True,theme=None)

                if "total_energy_kWh" in result_192:
                    st.markdown('<div class="section-head">D / 风机—风阀—空调闭环决策</div>',unsafe_allow_html=True)
                    action_fig = go.Figure()
                    action_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.fan_rpm,name="风机转速（rpm）"))
                    action_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.valve_pct,name="风阀开度（%）"))
                    action_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.ac_load_pct,name="空调负荷（%）"))
                    action_fig.update_layout(title="MPC设备控制指令",xaxis_title="时间（h）",yaxis_title="控制指令")
                    st.plotly_chart(dark_chart(action_fig,330),use_container_width=True,theme=None)
                    energy_fig = go.Figure()
                    for col,label in [("fan_energy_kWh","风机"),("ac_energy_kWh","空调"),("valve_energy_kWh","风阀"),("aux_energy_kWh","辅助")]:
                        energy_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192[col],name=label,stackgroup="energy"))
                    energy_fig.update_layout(title="系统累计能耗构成",xaxis_title="时间（h）",yaxis_title="累计能耗（kWh）")
                    st.plotly_chart(dark_chart(energy_fig,330),use_container_width=True,theme=None)

                st.dataframe(result_192[[c for c in ["time_h","Tmax_C","Tmean_C","Tmin_C","dTmax_C","PCM_Tmean_C","fan_rpm","valve_pct","ac_load_pct","total_energy_kWh"] if c in result_192.columns]].tail(40),use_container_width=True,hide_index=True)
                st.download_button("下载192状态完整时序 CSV",result_192.to_csv(index=False).encode("utf-8-sig"),
                                   file_name="v20_192状态模型完整时序.csv",mime="text/csv")
                st.download_button("下载本次评价指标 JSON",json.dumps(summary_192,ensure_ascii=False,indent=2).encode("utf-8"),
                                   file_name="v20_192状态模型评价指标.json",mime="application/json")

        with evidence_tab:
            st.markdown('<div class="section-head">目标模型证据台账审查</div>',unsafe_allow_html=True)
            st.write("审查11类证据组的目标对象、来源文件、证据ID、审核状态、材料代理授权和独立验证数据状态。来源字段完整不等于物理参数辨识完成，也不等于模型精度验收通过。")
            manifest_file = st.file_uploader("上传目标模型证据台账 JSON",type=["json"],key="v20_manifest")
            if st.button("审查证据台账",disabled=manifest_file is None,key="v20_audit"):
                try:
                    manifest = json.loads(manifest_file.getvalue().decode("utf-8-sig"))
                    audit = audit_manifest(manifest)
                    if audit["status"] == "BLOCKED":
                        st.error("证据台账未通过完整性门禁")
                    else:
                        st.success("证据台账完整性检查通过，仍需人工核对原始文件")
                    st.json(audit)
                except Exception as exc:
                    st.error(f"证据审查失败：{exc}")
            st.download_button("下载证据台账模板 JSON",
                               (Path(__file__).parent/"templates"/"evidence_manifest_template.json").read_bytes(),
                               file_name="evidence_manifest_template.json",mime="application/json")

        with topology_tab:
            st.markdown('<div class="section-head">Stage15 v4.7.1最终CAD拓扑</div>',unsafe_allow_html=True)
            st.markdown("- 144个电芯温度节点；24个侧面PCM焓节点；24个PCM历史最高温度状态。\n- 168条电芯—PCM直接接触候选边。\n- 204条电芯间7 mm空气隙候选边。\n- 5个29 mm包间空气隙，不建立包间固体接触。\n- 不建立独立包壳节点，不增加顶部/底部共享PCM板。")
            st.caption("204条电芯间连接在原始拓扑中仍是空气隙候选边，是否为有效导热路径及其等效热导需有来源支持。拓扑候选数量不代表导热参数已辨识。")
            st.dataframe(topology["regions"],use_container_width=True,hide_index=True)
            st.dataframe(topology["inter_pack_gaps"],use_container_width=True,hide_index=True)
            dcols = st.columns(3)
            for col,filename,label in [
                (dcols[0],"parameters_192state_template.json","参数模板"),
                (dcols[1],"actuator_calibration_template.json","执行器标定模板"),
                (dcols[2],"cell_heat_template.csv","144芯热源模板")]:
                with col:
                    st.download_button(f"下载{label}",(Path(__file__).parent/"templates"/filename).read_bytes(),
                                       file_name=filename,mime="application/json" if filename.endswith("json") else "text/csv")
            dcols2=st.columns(3)
            for col,filename,label in [
                (dcols2[0],"air_boundary_template.csv","空气边界模板"),
                (dcols2[1],"pcm_air_G_physical_template.csv","开环24区实际换热导模板"),
                (dcols2[2],"pcm_air_G_scale_template.csv","闭环24区换热倍率模板")]:
                with col:
                    st.download_button(f"下载{label}",(Path(__file__).parent/"templates"/filename).read_bytes(),
                                       file_name=filename,mime="text/csv")

    st.caption("平台版本：v22.8 · 大屏界面。首页和三组对照采用双状态滚动预测降阶模型；新增Stage15 v4.7.1目标CAD 192状态开环预测、风机/风阀/空调滚动闭环MPC、证据台账审查和时序导出。两类模型的结果分别展示，不互相替代。")

