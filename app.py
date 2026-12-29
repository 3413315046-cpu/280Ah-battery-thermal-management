import streamlit as st



import json
import hashlib
from html import escape
from pathlib import Path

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


/* Industrial digital twin — luminous embossed pictograms and high contrast. */
.stApp,[data-testid="stAppViewContainer"]{background:radial-gradient(ellipse at 52% 0%,#113960 0%,#06172a 38%,#030b17 92%)!important;}
.block-container{max-width:1900px;padding:2.2rem 1.1rem 1.4rem!important;}
.hero{padding:14px 14px 13px;position:relative;border-radius:14px;background:linear-gradient(110deg,#04162a 0%,#123d64 52%,#061b31 100%);border:1px solid #347ba1;box-shadow:0 5px 32px #1486d331,inset 0 1px 1px #7bd8ff50;}
.hero:before{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(130deg,transparent 12%,#3cc8ff12 12.3%,transparent 13%,transparent 87%,#3cc8ff12 87.3%,transparent 88%);}
.hero h1{display:flex;align-items:center;justify-content:center;gap:12px;font-size:clamp(1.25rem,2.55vw,2.12rem);letter-spacing:.025em;line-height:1.2;}
.hero p{font-size:.89rem;letter-spacing:.075em;color:#b9dcf0!important;}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:13px!important;border-color:#265b81!important;background:linear-gradient(155deg,#102c46,#07192c 70%)!important;box-shadow:inset 0 1px #5aa7cf22,0 6px 22px #0006!important;}
div[data-testid="stTabs"] [role="tablist"]{gap:7px;background:#061526;padding:4px 6px 7px;border-bottom:1px solid #235579;}
div[data-testid="stTabs"] button[role="tab"]{min-height:40px;border-radius:8px;background:linear-gradient(150deg,#153654,#091a2e);box-shadow:inset 0 1px #4bbde71f,0 3px 8px #0005;}
div[data-testid="stTabs"] button[aria-selected="true"]{background:linear-gradient(145deg,#155e91,#0a2c49)!important;border-color:#40b8ec;box-shadow:inset 0 1px #80daff75,0 0 17px #1f9fe53d!important;}
div[data-testid="stTabs"] button[role="tab"]::before{display:inline-flex;align-items:center;justify-content:center;color:#7edfff;font-weight:850;text-shadow:0 0 9px #40d3fb,0 2px #073753;margin-right:6px;font-size:1.13em;}
div[data-testid="stTabs"] button[role="tab"]:nth-of-type(1)::before{content:"⌂";}
div[data-testid="stTabs"] button[role="tab"]:nth-of-type(2)::before{content:"▥";}
div[data-testid="stTabs"] button[role="tab"]:nth-of-type(3)::before{content:"◈";}
div[data-testid="stTabs"] button[role="tab"]:nth-of-type(4)::before{content:"▤";}
div[data-testid="stTabs"] button[role="tab"]:nth-of-type(5)::before{content:"⬡";}
.dash-title,.panel-title{font-size:.92rem;display:flex;align-items:center;gap:7px;color:#e3f4ff;}
.dash-title::before{display:none;}
.tech-icon{--hi:#b9f9ff;--mid:#36cefb;--lo:#006495;display:inline-grid;place-items:center;isolation:isolate;position:relative;vertical-align:middle;flex:0 0 auto;width:34px;height:34px;border-radius:10px;background:linear-gradient(145deg,#26506a80,#0b203a);border:1px solid #52cbff35;box-shadow:inset 0 1px 2px #8deaff40,inset 0 -3px 5px #0004,0 3px 6px #0006;}
.tech-icon i{font-style:normal;font-size:25px;line-height:1;display:block;color:var(--mid);background:linear-gradient(145deg,var(--hi),var(--mid) 42%,var(--lo) 85%);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;filter:drop-shadow(0 1px 0 var(--hi)) drop-shadow(0 2px 1px #0009) drop-shadow(0 0 5px var(--mid));}
.tech-icon.green{--hi:#dcffe1;--mid:#4bea84;--lo:#058a4a}
.tech-icon.orange{--hi:#fff8bb;--mid:#ffb64e;--lo:#c74816}
.tech-icon.purple{--hi:#eedfff;--mid:#b09aff;--lo:#5c43c7}
.tech-icon.temp i{height:22px;width:9px;border:2px solid #a2f4ff;border-radius:7px;background:linear-gradient(90deg,#0d5d88,#32d2ff,#0e77ad);-webkit-text-fill-color:transparent;position:relative;transform:translateY(-2px);box-shadow:inset 1px 0 #d4faff;}
.tech-icon.temp i:after{content:"";position:absolute;width:13px;height:13px;bottom:-6px;left:50%;transform:translateX(-50%);border:1px solid #a2f4ff;border-radius:50%;background:radial-gradient(circle at 33% 25%,#bdffff,#22c8f7 45%,#07588c 92%);}
.tech-icon.drop i{width:20px;height:20px;transform:rotate(45deg);border-radius:1px 65% 65% 65%;background:radial-gradient(circle at 20% 22%,#b8ffff,#39c8f8 42%,#0e75ac 78%,#07516f);border:1px solid #79edff;}
.tech-icon.energy i{width:17px;height:27px;clip-path:polygon(49% 0,95% 0,63% 38%,96% 38%,13% 100%,38% 59%,5% 59%);background:linear-gradient(140deg,#d4ffec,#4bea84,#078946);}
.tech-icon.spread i{width:27px;height:24px;background:linear-gradient(150deg,#d7ffdf,#4bea84,#078946);clip-path:polygon(50% 0,100% 100%,0 100%,50% 0,50% 25%,19% 84%,81% 84%,50% 25%);}
.tech-icon.small{width:25px;height:25px;border-radius:7px;}
.tech-icon.small i{font-size:17px;}
.tech-icon.brand{width:39px;height:39px;--hi:#d6fff2;--mid:#3df28d;--lo:#087f53;}
.tech-icon.brand i{font-size:29px;}
.dash-grid{gap:9px;}
.dash-tile{display:grid;grid-template-columns:34px minmax(0,1fr);column-gap:8px;row-gap:2px;align-items:center;min-height:92px;padding:11px 9px;border-radius:12px;background:linear-gradient(140deg,#173e5b,#0a2035 72%);border:1px solid #2e6b91;box-shadow:inset 0 1px #78cef82f,0 4px 12px #0005;transition:border-color .18s,box-shadow .18s;}
.dash-tile:hover{border-color:#54bde2;box-shadow:0 0 15px #1a9edf2e,inset 0 1px #9ae4ff65;}
.dash-tile .tech-icon{grid-row:1/3;}
.dash-tile.good{background:linear-gradient(135deg,#123a42,#0a252c);border-color:#2f8b81;}
.dash-tile.warn{border-color:#ab7444;background:linear-gradient(135deg,#38313a,#132235)}
.dash-label{font-size:clamp(11px,.9vw,14px);color:#cde8f8;line-height:1.25;}
.dash-value{font-size:clamp(15px,1.4vw,25px);letter-spacing:-.035em;white-space:nowrap;line-height:1.2;text-shadow:0 1px 9px #62c9f421;}
.dash-sub{grid-column:1/-1;font-size:11px;color:#87c4d9;margin-top:4px;line-height:1.35;}
.dash-flow{font-size:12px;border-top:1px solid #2c5b7c;align-items:center;justify-content:space-around;padding:9px 4px;gap:6px;}
.dash-flow b{display:inline-flex;gap:6px;align-items:center;}
.dash-flow .sep{color:#47aaca;}
.cabin-photo{display:block;width:100%;height:auto;max-height:385px;object-fit:contain;margin:0 auto;background:#061b31;border-radius:10px;}
.cabin-photo.large{max-height:720px;}
.dash-benefit{background:linear-gradient(140deg,#164b43,#082d32);border-color:#3b967c;box-shadow:inset 0 1px #56c8a93d,0 4px 14px #0006;border-radius:12px;}
.dash-table td,.dash-table th{padding:7px 5px;}
[data-testid="stForm"]{border:1px solid #2b658a;background:linear-gradient(150deg,#0d2942,#07192c);border-radius:13px;padding:12px 12px 10px;box-shadow:inset 0 1px #67c8ed22,0 5px 18px #0006;}
[data-testid="stForm"] [data-testid="stWidgetLabel"] p{font-size:12px;color:#d5eafa!important;}
[data-testid="stForm"] [data-testid="stNumberInput"] input{font-size:14px;font-variant-numeric:tabular-nums;}
[data-testid="stFormSubmitButton"] button{background:linear-gradient(135deg,#1585b5,#126576);border:1px solid #51bfdd;color:white;box-shadow:inset 0 1px #a5eaff44,0 3px 12px #0bb5d536;font-weight:800;}
.dash-config-head{display:flex;align-items:center;gap:7px;color:#e5f4ff;font-size:14px;font-weight:780;margin:1px 0 2px;padding-bottom:5px;border-bottom:1px solid #2a5774;}
.dash-config-note{color:#a9cfe5;font-size:11px;line-height:1.45;}
.dash-state{margin-left:auto;float:none;color:#9df1b8;}
@media(max-width:1450px){.dash-grid:not(.four){grid-template-columns:repeat(3,minmax(0,1fr));}.dash-tile{min-height:82px}}
@media(max-width:1000px){.dash-grid:not(.four){grid-template-columns:repeat(3,minmax(0,1fr));}.dash-grid.four{grid-template-columns:repeat(2,minmax(0,1fr));}}
@media(max-width:700px){.dash-grid:not(.four){grid-template-columns:repeat(2,minmax(0,1fr));}.dash-tile{grid-template-columns:30px minmax(0,1fr);column-gap:6px;}.dash-value{font-size:19px}.hero h1{font-size:1.25rem}.hero .tech-icon{width:30px;height:30px}.dash-flow{justify-content:flex-start}.cabin-photo{max-height:none}}


/* Primary navigation: individually framed, bevelled instrument-panel tabs.
   Target accessible roles directly to survive Streamlit/BaseWeb DOM changes.
   Nested analysis tabs are intentionally excluded. */
:root { --nav-edge:#347da8; --nav-active:#61ddff; }
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) {
  display:flex!important;
  align-items:stretch!important;
  gap:10px!important;
  width:100%!important;
  box-sizing:border-box!important;
  margin:5px 0 13px!important;
  padding:11px 12px!important;
  border:1px solid #2c668d!important;
  border-radius:13px!important;
  background:linear-gradient(180deg,#0b243c 0%,#061426 100%)!important;
  box-shadow:inset 0 1px 0 #95e4ff24,inset 0 -2px 0 #020b16,0 5px 15px #0005!important;
  overflow-x:auto!important;
  scrollbar-width:thin;
  scrollbar-color:#24577b #091a30;
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"] {
  flex:1 0 0!important;
  display:flex!important;
  align-items:center!important;
  justify-content:center!important;
  gap:9px!important;
  position:relative!important;
  isolation:isolate;
  min-width:0!important;
  min-height:50px!important;
  padding:9px 13px!important;
  margin:0!important;
  border:1px solid var(--nav-edge)!important;
  border-radius:8px!important;
  background:linear-gradient(155deg,#254e6f 0%,#12304d 30%,#091c32 78%)!important;
  color:#cce4f6!important;
  font-size:clamp(13px,1.05vw,17px)!important;
  font-weight:700!important;
  white-space:nowrap!important;
  text-shadow:0 1px 2px #00111d!important;
  box-shadow:inset 0 1px 0 #b5e8ff43,inset 0 -3px 0 #030e1f,0 3px 6px #0007!important;
  transition:background .18s ease,border-color .18s ease,box-shadow .18s ease!important;
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"] :is(p,span) {
  color:inherit!important;
  font-size:inherit!important;
  font-weight:inherit!important;
  margin:0!important;
  white-space:nowrap!important;
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]::before {
  content:"◈";
  display:inline-grid!important;
  place-items:center!important;
  flex:0 0 24px;
  width:24px;
  height:24px;
  margin:0!important;
  border-radius:6px;
  color:#9de9ff;
  font-size:20px!important;
  line-height:1;
  text-shadow:0 0 7px #55bcff,0 2px 1px #001525;
  background:linear-gradient(150deg,#397da052,#06162a);
  box-shadow:inset 0 1px 0 #a0eaff39,0 2px 4px #0006;
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]:nth-of-type(1)::before {content:"⌂";}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]:nth-of-type(2)::before {content:"▥";}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]:nth-of-type(3)::before {content:"◈";}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]:nth-of-type(4)::before {content:"▤";}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]:nth-of-type(5)::before {content:"⬡";}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]::after {
  content:"";
  pointer-events:none;
  position:absolute;
  left:12px; right:12px; bottom:3px;
  height:1px;
  background:linear-gradient(90deg,transparent,#6fc4f175,transparent);
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]:hover {
  border-color:#70d6ff!important;
  background:linear-gradient(150deg,#2a638c,#102c48)!important;
  box-shadow:inset 0 1px #c3ecff66,0 0 10px #309ed040!important;
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"][aria-selected="true"] {
  border:1px solid #65d9ff!important;
  background:linear-gradient(150deg,#256f9d 0%,#125681 35%,#0a2a49 100%)!important;
  color:#f3fdff!important;
  font-weight:850!important;
  box-shadow:inset 0 1px 0 #d1f8ff80,inset 0 -3px 0 #0b91bd,0 0 12px #39c4ff68,0 3px 8px #0008!important;
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"][aria-selected="true"]::after {
  height:2px;
  background:linear-gradient(90deg,transparent,#a8f6ff 25%,#49d5ff 75%,transparent);
  box-shadow:0 0 7px #47dcff;
}
[role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]:focus-visible {
  outline:2px solid #b4f0ff!important;
  outline-offset:2px!important;
}
[data-baseweb="tab-highlight"]:not([role="tabpanel"] [data-baseweb="tab-highlight"]) {display:none!important;}
[data-baseweb="tab-border"]:not([role="tabpanel"] [data-baseweb="tab-border"]) {display:none!important;}
@media(max-width:1050px) {
  [role="tablist"]:not([role="tabpanel"] [role="tablist"]) {gap:7px!important;padding:8px!important;}
  [role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"] {flex:1 0 auto!important;min-width:max-content!important;padding:8px 10px!important;min-height:45px!important;font-size:13px!important;}
}
@media(max-width:600px) {
  [role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"] {min-height:42px!important;padding:7px 10px!important;}
  [role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"]::before {width:20px;height:20px;flex-basis:20px;font-size:16px!important;}
}
@media(prefers-reduced-motion:reduce) {
  [role="tablist"]:not([role="tabpanel"] [role="tablist"]) > [role="tab"] {transition:none!important;}
}

/* Compact desktop overview, with independently scrollable narrow navigation */
[data-testid="stHeader"]{height:0!important;overflow:hidden}
.block-container{padding:0 .85rem .65rem!important}
.hero{padding:6px 8px 5px;border:0;border-bottom:1px solid #1a5888;border-radius:0;background:linear-gradient(128deg,transparent 18%,#17437955 18.3%,transparent 19%),linear-gradient(232deg,transparent 18%,#17437955 18.3%,transparent 19%),radial-gradient(ellipse at top,#0e335b,#041226 78%)}
.hero h1{padding:0!important;margin:0!important;font-size:clamp(21px,2.27vw,36px)!important}
.hero p{margin:2px 0!important;font-size:clamp(12px,1vw,16px)!important}
.run-state{position:absolute;right:1%;top:14%;padding:4px 17px;border-radius:22px;background:#066332;color:#baffca;font-weight:700;font-size:13px;box-shadow:inset 0 1px 3px #65ed8866}
[role=tablist]:not([role=tabpanel] [role=tablist]){margin:0!important;padding:5px 0!important;border:0!important;gap:8px!important;box-shadow:none!important;background:transparent!important}
[role=tablist]:not([role=tabpanel] [role=tablist]) > [role=tab]{min-height:38px!important;padding:5px 8px!important}
[data-testid=stTabs] [role=tabpanel]{padding-top:3px!important}
[data-testid=stVerticalBlock],[data-testid=stHorizontalBlock]{gap:7px!important}
[data-testid=stForm]{padding:6px 9px!important}
[data-testid=stForm] [data-testid=stVerticalBlock]{gap:3px!important}
[data-testid=stForm] label{min-height:0!important;margin:0!important;padding:0!important}
[data-testid=stForm] label p{line-height:1.35!important;font-size:clamp(11px,.87vw,14px)!important}
[data-testid=stForm] :is([data-baseweb=input],[data-baseweb=select]>div,[data-testid=stNumberInputContainer],button){min-height:25px!important;height:clamp(25px,2vw,34px)!important;font-size:13px!important}
[data-testid=stForm] input{padding:0 5px!important;height:100%!important}
[data-testid=stForm] [data-baseweb=select]>div>div{padding:0 4px!important;font-size:13px!important}
[data-testid=stForm] button p{font-size:13px!important;color:#e2f4ff!important}
[data-testid=stForm] [data-testid=stFormSubmitButton] button{height:32px!important}
.dash-config-head{padding:0;margin:0;border:0}
.dash-title{margin:0 0 5px}
.dash-grid,.dash-grid.four{gap:7px}
.dash-tile{padding:7px 6px;column-gap:5px;min-height:clamp(74px,6vw,110px);grid-template-columns:28px 1fr}
.dash-tile .tech-icon{background:none;border:none;box-shadow:none;width:27px}
.dash-tile .dash-sub{grid-column:2;margin:0;font-size:clamp(10px,.78vw,13px)}
.dash-tile .dash-value{font-size:clamp(16px,1.44vw,28px)}
.dash-grid.four .dash-value,.dash-grid.four .dash-sub{grid-column:1/-1;text-align:center}
.dash-grid.four .tech-icon{grid-row:1}
.dash-grid.four .dash-tile{min-height:clamp(94px,7.7vw,140px)}
.dash-benefit{padding:5px;margin:0}
.dash-benefit .dash-value{font-size:clamp(21px,1.95vw,34px)}
.dash-table th,.dash-table td{padding:3px 4px;font-size:clamp(11px,.85vw,15px)}
.dash-flow{padding:4px 0;font-size:clamp(11px,.91vw,15px)}
.cabin-photo:not(.large){max-height:clamp(277px,21vw,380px)}
[data-testid=stVerticalBlockBorderWrapper], [data-testid=stVerticalBlock]:has(>div >div >div .dash-grid){padding:5px 7px!important}
@media(min-width:1060px){.dash-grid:not(.four){grid-template-columns:repeat(6,minmax(0,1fr))!important}.dash-grid.four{grid-template-columns:repeat(4,minmax(0,1fr))!important}}
@media(max-width:1250px){.dash-tile{grid-template-columns:20px 1fr;padding:5px 3px}.dash-tile .tech-icon{transform:scale(.8)}.dash-tile .dash-value{font-size:14px}.dash-label{font-size:10px}.dash-tile .dash-sub{grid-column:1/-1;text-align:center}}
@media(max-width:850px){.run-state{position:static;display:inline-block;margin-bottom:4px}.hero h1{font-size:18px!important}.dash-tile .dash-value{font-size:18px}.dash-label{font-size:12px}.dash-grid.four{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
[data-testid=stToolbar],[data-testid=stHeader]{visibility:hidden!important}
[data-testid=stMarkdownContainer]:has(.dash-grid,.dash-benefit,.dash-config-head,.dash-title,.dash-flow,.cabin-photo,.dash-table,.hero){margin:0!important;padding:0!important}
[data-testid=stMarkdown]:has(.dash-grid,.dash-benefit,.dash-config-head,.dash-title,.dash-flow,.cabin-photo,.dash-table,.hero){margin:0!important;padding:0!important}
.dash-config-head{padding-bottom:5px}
.dash-grid{padding-bottom:7px}
.dash-benefit{margin-bottom:8px}
.dash-title{padding-bottom:4px}
.dash-flow{padding-bottom:9px}
[data-testid=stForm] [data-baseweb=select] > div{min-height:27px!important}
.hero .tech-icon.brand{width:26px;height:36px;background:linear-gradient(115deg,#157668,#0ada78,#04503b);border:2px solid #94edff;border-radius:5px;box-shadow:inset 0 1px 4px #062b59,0 0 10px #0fd39788}
.hero .tech-icon.brand i{font-size:0}
.hero .tech-icon.brand:after{content:"";background:white;width:14px;height:23px;position:absolute;clip-path:polygon(69% 0,8% 57%,44% 57%,28% 100%,96% 37%,56% 37%)}
.hero .tech-icon.brand:before{content:"";position:absolute;top:-5px;width:12px;height:3px;background:#c1f7ff}
@media(min-width:1060px) and (max-height:960px){
.block-container:has(.dash-grid){zoom:.84}
.dash-grid{padding-bottom:0}
.dash-title{padding-bottom:0;margin-bottom:1px}
.dash-config-head{padding-bottom:1px}
.dash-tile{min-height:70px}
.dash-grid.four .dash-tile{min-height:90px}
.dash-table td,.dash-table th{padding:2px 4px}
.dash-benefit{margin-bottom:3px}
.cabin-photo:not(.large){max-height:320px}
}
@media(min-width:1060px) and (max-height:770px){.block-container:has(.dash-grid){zoom:.755}}
@media(min-width:1060px) and (max-height:960px){
.cabin-photo:not(.large){max-height:369px}
.dash-label{font-size:clamp(13px,1.04vw,17px)}
.dash-tile .dash-value{font-size:clamp(18px,1.62vw,26px)}
.dash-tile .dash-sub{font-size:clamp(11px,.84vw,14px)}
.hero h1{font-size:clamp(26px,2.67vw,40px)!important}
.dash-table th,.dash-table td{font-size:clamp(12px,.95vw,16px)}
}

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

ICON_SYMBOLS = {
    "brand":"▣","temp":"","spread":"","drop":"","energy":"",
    "heat":"♨","fan":"✣","snow":"❄","valve":"◈","air":"≋",
    "config":"⚙","settings":"≡","clock":"◷","chart":"▥","cube":"⬡",
    "chip":"▧","layers":"◈","check":"✓","control":"◉",
}
ICON_COLORS = {"energy":"green","spread":"green","heat":"orange","layers":"purple","check":"green"}

def tech_icon(kind, small=False):
    return f'<span class="tech-icon {kind} {ICON_COLORS.get(kind,"")} {"small" if small else ""}" aria-hidden="true"><i>{ICON_SYMBOLS[kind]}</i></span>'

def cabin_photo(large=False):
    # Exact user-supplied WebP, kept as an encoded repository asset.
    image_path = Path(__file__).resolve().parent / "assets" / "cabin_reference.b64"
    encoded = image_path.read_text(encoding="ascii").strip()
    st.markdown(f'<img class="cabin-photo {"large" if large else ""}" src="data:image/webp;base64,{encoded}" alt="储能电池舱真实设计效果图，蓝色送风管、橙色回风管">', unsafe_allow_html=True)

@st.cache_data(show_spinner=False,max_entries=16)
def calculate(settings, engine_hash):
    if settings == Settings() and engine_hash == "3037c7895d024ad3e4a1bf37c42768ed3a2cd42a3368c2f4336a9be6a342409c":
        try:
            data = (Path(__file__).parent / "assets/default48.csv.gz.b64").read_bytes()
            raw = gzip.decompress(base64.b64decode(data))
            if hashlib.sha256(raw).hexdigest() != "94e379fa4c70a52d6735b58a6d801e361387580e91b57315330de4b358d1b593":
                raise ValueError("默认工况文件校验失败")
            table = pd.read_csv(io.BytesIO(raw), float_precision="round_trip")
            return {name:table.loc[table.strategy.eq(name)].drop(columns="strategy").reset_index(drop=True) for name in GROUPS}
        except (OSError,ValueError,EOFError):
            st.warning("默认结果文件不可用，正在使用原模型重新计算。")

    return run_all(settings, dt=settings.update_minutes * 60)

banner=st.empty()
def show_banner(status):
    banner.markdown(f"""
<div class="hero"><div class="run-state">●　{status}</div>
  <h1>{tech_icon("brand")} 储能电池舱双状态预测与智能协同调控平台</h1>
  <p>WT-CPCM　 |　 双状态预测　 |　 MPC协同控制　 |　 通风优化</p>
</div>
""", unsafe_allow_html=True)

show_banner("加载结果")
import pandas as pd
import numpy as np
from thermal_engine import Settings, run_all, summarize, FAN_DB, AC_DB
import base64, gzip, io
import thermal_engine


# Only allow known, bounded initial values from the lightweight dashboard.
pages=["综合总览","双状态预测","MPC协同控制","三组工况性能对比","三维模型与CAD"]
def bounded(name, default, minimum, maximum, step=1):
    try:
        v=float(st.query_params.get(name,default))
        if minimum<=v<=maximum and abs((v-minimum)/step-round((v-minimum)/step))<1e-7:
            return type(default)(v)
    except (TypeError,ValueError,OverflowError):
        pass
    return default

def selected(name,options,default=0):
    value=st.query_params.get(name)
    return options.index(value) if value in options else default

home,prediction,control,compare,cad192=st.tabs(pages,default=pages[bounded("page",0,0,4)],key="primary_pages",on_change="rerun")

# Actual input widgets on the dashboard, rather than a duplicate read-only summary.
with home:
    config_col,main_col = st.columns([1.08,5.55],gap="small")
    with config_col:
        with st.form("dashboard_simulation_parameters"):
            st.markdown(f'<div class="dash-config-head">{tech_icon("control",True)} 运行工况</div>',unsafe_allow_html=True)
            c1,c2 = st.columns(2,gap="small")
            with c1:
                ambient = st.number_input("环境温度（℃）",15,45,bounded("ambient",30,15,45,1),1,key="ambient")
                rate = st.number_input("热负荷倍率",0.50,1.80,bounded("rate",1.15,0.50,1.80,0.05),0.05,key="rate",format="%.2f")
            with c2:
                initial = st.number_input("初始温度（℃）",15,45,bounded("initial",30,15,45,1),1,key="initial")
                duration = st.number_input("仿真时长（h）",1,48,bounded("duration",48,1,48,1),1,key="duration")
            profile = st.selectbox("电池负荷时序",["完整充放电循环","恒定放电","间歇运行"],index=selected("profile",["完整充放电循环","恒定放电","间歇运行"]),key="profile")
            st.markdown(f'<div class="dash-config-head">{tech_icon("config",True)} 设备配置</div>',unsafe_allow_html=True)
            fan_type = st.selectbox("舱级风机",list(FAN_DB.keys()),index=selected("fan_type",list(FAN_DB.keys())),key="fan_type")
            fans = st.number_input("风机数量",1,16,bounded("fans",4,1,16,1),1,key="fans")
            ac_type = st.selectbox("空调机组",list(AC_DB.keys()),index=selected("ac_type",list(AC_DB.keys())),key="ac_type")
            st.markdown(f'<div class="dash-config-head">{tech_icon("settings",True)} 控制参数</div>',unsafe_allow_html=True)
            c1,c2 = st.columns(2,gap="small")
            with c1:
                prediction_minutes = st.selectbox("预测时域（min）",[10,15,20,25,30,35,40,45,50,55,60],index=(bounded("prediction_minutes",20,10,60,5)-10)//5,key="prediction_minutes")
                target_t = st.number_input("温度目标（℃）",32,45,bounded("target_t",38,32,45,1),1,key="target_t")
            with c2:
                update_minutes = st.selectbox("滚动步长（min）",[5,10,15],index=bounded("update_minutes",5,5,15,5)//5-1,key="update_minutes")
                target_spread = st.number_input("温差目标（℃）",1.0,5.0,bounded("target_spread",3.0,1.0,5.0,0.1),0.1,key="target_spread",format="%.1f")
            with st.popover("定速送风对照参数",width="stretch"):
                fixed_speed = st.slider("风机转速比例",0.20,1.00,0.95,0.05,key="fixed_speed")
                fixed_valve_pct = st.slider("风阀开度（%）",20,100,50,5,key="fixed_valve")
                fixed_ac_pct = st.slider("空调负荷（%）",5,100,11,1,key="fixed_ac")
            st.form_submit_button("运行仿真",width="stretch",type="primary")

settings = Settings(
    ambient=float(ambient), initial=float(initial), rate=float(rate),
    duration_h=int(duration), profile=profile,
    fans=int(fans), fan_type=fan_type, ac_type=ac_type,
    fixed_speed=float(fixed_speed), fixed_valve=float(fixed_valve_pct/100),
    fixed_ac_fraction=float(fixed_ac_pct/100),
    target_t=float(target_t), target_spread=float(target_spread),
    prediction_minutes=int(prediction_minutes), update_minutes=int(update_minutes),
)

if settings.prediction_minutes < settings.update_minutes:
    with config_col:
        st.error("预测时域不能小于滚动步长，请调整后重新运行。")
    st.stop()

with st.spinner("正在运行三组同工况仿真与双状态预测……"):
    results = calculate(settings, hashlib.sha256(Path(thermal_engine.__file__).read_bytes().replace(b"\r\n",b"\n")).hexdigest())

show_banner("仿真完成")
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




def dash_panel(title, rows):
    content = "".join(f"<div><dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd></div>" for k,v in rows)
    st.markdown(f'<div class="dash-info"><div class="dash-title">{escape(title)}</div><dl>{content}</dl></div>', unsafe_allow_html=True)

def dash_tiles(items, four=False):
    kinds = ("fan","snow","valve","air") if four else ("temp","temp","spread","drop","heat","energy")
    cards = "".join(
        f'<div class="dash-tile {tone}">{tech_icon(kind)}<div class="dash-label">{escape(label)}</div>'
        f'<div class="dash-value">{escape(value)}</div><div class="dash-sub">{escape(sub)}</div></div>'
        for (label,value,sub,tone),kind in zip(items,kinds)
    )
    st.markdown(f'<div class="dash-grid{" four" if four else ""}">{cards}</div>', unsafe_allow_html=True)

def overview_curves(df):
    # Small native vector plots keep the overview independent of Plotly JS.
    import math
    def plot(title, series):
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 550 181" width="100%" role="img" aria-label="{title}" style="display:block;font:12px sans-serif;fill:#cde6fa"><text x="8" y="19" style="font-size:15px;font-weight:bold">{title}</text>']
        lo=math.floor(min(df[c].min() for c,_,_,right in series if not right))
        hi=max(lo+1,math.ceil(max(df[c].max() for c,_,_,right in series if not right)))
        end=df.time_h.iloc[-1]
        x=lambda t:44+458*t/end
        for j in range(5):
            y=145-25*j
            out.append(f'<path d="M44 {y}H502" stroke="#203d55"/><text x="40" y="{y+4}" text-anchor="end">{lo+(hi-lo)*j/4:g}</text>')
        for j in range(7):
            t=df.time_h.iloc[-1]*j/6
            out.append(f'<text x="{x(t):.1f}" y="162" text-anchor="middle">{t:.2g}</text>')
        out.append('<text x="274" y="179" text-anchor="middle">仿真时间（h）</text>')
        for i,(col,label,color,right) in enumerate(series):
            xx=548-104*(len(series)-i)
            out.append(f'<path d="M{xx} 15h13" stroke="{color}" stroke-width="2"/><text x="{xx+16}" y="19">{label}</text>')
            low,high=lo,hi
            if right:
                low=0
                high=max(1,math.ceil(df[col].max()))
                for j in range(5):
                    out.append(f'<text x="507" y="{149-25*j}" fill="{color}">{high*j/4:g}</text>')
            points=" ".join(f"{x(t):.1f},{145-100*(v-low)/(high-low):.2f}" for t,v in zip(df.time_h,df[col]))
            out.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.7" points="{points}"/>')
        # Browser-native hover targets for representative timestamps.
        step=458/len(df)*max(1,len(df)//96)
        for k,t in enumerate(df.time_h):
            if k % max(1,len(df)//96): continue
            info=" · ".join(f"{label} {df[col].iat[k]:.2f}" for col,label,_,_ in series)
            out.append(f'<rect x="{x(t)-step/2:.2f}" y="40" width="{step:.2f}" height="110" fill="transparent"><title>{t:.2f} h · {info}</title></rect>')
        out.append('</svg>')
        return "".join(out)
    return '<div class="overview-curves">'+plot("电池温度分布 (℃)",[("Tmax_C","最高温度","#ffc181",False),("Tmean_C","平均温度","#60bdff",False),("Tmin_C","最低温度","#54dbc8",False)])+plot("PCM 状态趋势",[("PCM_T_C","等效温度 ℃","#c2a0ff",False),("PCM_remaining_MJ","剩余储热 MJ","#48d9c6",True)])+'</div>'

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

if home.open:
    with main_col:
        with st.container(border=True):
            st.markdown(f'<div class="dash-title">{tech_icon("chart",True)} 双状态预测核心指标（当前仿真结果）</div>',unsafe_allow_html=True)
            dash_tiles([
                ("仿真最高温度",f'{mpc["电池最高温度（℃）"]:.2f} ℃',f"目标 ≤ {target_t:.1f} ℃","good" if mpc["电池最高温度（℃）"]<=target_t else "warn"),
                ("仿真平均温度",f'{mpc["平均电池温度（℃）"]:.2f} ℃',"全时域平均值",""),
                ("仿真最大温差",f'{mpc["八区最大温差（℃）"]:.2f} ℃',f"目标 ≤ {target_spread:.1f} ℃","good" if mpc["八区最大温差（℃）"]<=target_spread else "warn"),
                ("PCM末端液相率",f'{mpc["PCM末端液相率（%）"]:.1f} %',"相变进程",""),
                ("PCM剩余储热能力",f'{mpc["PCM剩余储热能力（MJ）"]:.2f} MJ',"剩余潜热",""),
                ("系统总能耗",f'{mpc["系统总能耗（kWh）"]:.2f} kWh',f"较定速节能 {saving_fixed:.1f}%","good" if saving_fixed>0 else "warn")])
        model_col,trend_col=st.columns([1,1.04],gap="small")
        with model_col:
            with st.container(border=True):
                cabin_photo()
                st.markdown(f'<div class="dash-flow"><b>{tech_icon("air",True)} 优化配风</b><span class="sep">›</span><b>{tech_icon("layers",True)} WT-CPCM</b><span class="sep">›</span><b>{tech_icon("chart",True)} 双状态预测</b><span class="sep">›</span><b>{tech_icon("chip",True)} MPC协同控制</b></div>',unsafe_allow_html=True)
        with trend_col:
            with st.container(border=True):
                st.html(overview_curves(mpc_df))
    with home:
        control_col,compare_col,benefit_col=st.columns([5.1,3.5,1.1],gap="small")
        with control_col:
            with st.container(border=True):
                st.markdown(f'<div class="dash-title">{tech_icon("chip",True)} MPC末端控制决策与设备响应</div>',unsafe_allow_html=True)
                dash_tiles([
                    ("风机转速指令",f'{last["fan_speed"]*100:.1f} %',f'累计用电 {last["fan_energy_kWh"]:.2f} kWh',""),
                    ("空调负荷指令",f'{last["ac_fraction"]*100:.1f} %',f'累计用电 {last["ac_energy_kWh"]:.2f} kWh',""),
                    ("风阀开度指令",f'{last["valve_pct"]:.1f} %',"末端控制开度",""),
                    ("末端总风量",f'{last["airflow_m3h"]:.0f} m³/h',f'累计运行 {last["fan_runtime_h"]:.2f} h',"")],four=True)
        with compare_col:
            with st.container(border=True):
                st.markdown(f'<div class="dash-title">{tech_icon("chart",True)} 双状态预测协同调控的综合对比</div>',unsafe_allow_html=True)
                overview_table()
        with benefit_col:
            spread_save=(1-mpc_df.dTmax_C.max()/max(1e-9,results[GROUPS[1]].dTmax_C.max()))*100
            for value,label in [(spread_save,"区域最大温差"),(saving_threshold,"系统总能耗")]:
                negative_class=" negative" if value<0 else ""
                direction="↓" if value>=0 else "↑"
                action="降低" if value>=0 else "增加"
                st.markdown(f'<div class="dash-benefit{negative_class}"><div class="dash-value">{direction} {abs(value):.1f}%</div><div class="dash-label">{label}{action}</div><div class="dash-sub">相对温度阈值控制</div></div>',unsafe_allow_html=True)
        st.caption(f"八区降阶模型 · {ambient} ℃ · {duration} h · 步长 {update_minutes} min · {'默认工况预计算结果' if settings == Settings() else '自定义工况'}")


if not home.open:
    import plotly.graph_objects as go

if prediction.open:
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
            metric_card("仿真最高温度",f'{mpc["电池最高温度（℃）"]:.2f} ℃',f'目标 ≤ {target_t:.1f} ℃',"good" if mpc["电池最高温度（℃）"]<=target_t else "warn")
        with k2:
            metric_card("仿真平均温度",f'{mpc["平均电池温度（℃）"]:.2f} ℃',"全时域平均值")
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
            st.plotly_chart(trend_chart(mpc_df,"Tmax_C","电池最高温度预测趋势","温度（℃）","#ff9b63",target_t),width="stretch",theme=None)
        with b:
            st.plotly_chart(trend_chart(mpc_df,"Tmean_C","电池平均温度预测趋势","温度（℃）","#4fb8ff"),width="stretch",theme=None)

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
        st.plotly_chart(dark_chart(band,330),width="stretch",theme=None)
        st.plotly_chart(zone_heatmap(mpc_df),width="stretch",theme=None)
        st.caption("八区热图来自模型内部八个等效热区状态，不代表CFD空间网格云图或实测温度场。")

        st.markdown('<div class="section-head">05 / PCM储热状态与相变趋势</div>',unsafe_allow_html=True)
        c,d,e = st.columns(3,gap="large")
        with c:
            st.plotly_chart(trend_chart(mpc_df,"PCM_T_C","PCM等效温度","温度（℃）","#b18cff"),width="stretch",theme=None)
        with d:
            st.plotly_chart(trend_chart(mpc_df,"PCM_liquid","PCM液相率 / 相变进程","液相率（0–1）","#ffbf69"),width="stretch",theme=None)
        with e:
            st.plotly_chart(trend_chart(mpc_df,"PCM_remaining_MJ","PCM剩余储热能力","剩余潜热（MJ）","#42d9c2"),width="stretch",theme=None)

if control.open:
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
            st.plotly_chart(trend_chart(mpc_df,"fan_speed","风机转速调节轨迹","转速比例（0–1）","#4fb8ff"),width="stretch",theme=None)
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
            st.plotly_chart(dark_chart(fig,330),width="stretch",theme=None)

        with st.expander("查看三种控制策略说明"):
            st.markdown("""
            - **定速送风：** 风机按固定转速运行，风阀保持固定开度；空调按固定负荷和温度回差启停，不进行预测优化。
            - **温度阈值控制：** 根据当前最高温度分档调节风机与空调，并依据当前八区温差调整风阀开度；利用当前分区温度反馈修正冷量分配，不预测未来状态。
            - **双状态预测协调调控组：** 按设定滚动周期预测八区电池温度与PCM焓/液相状态，联合搜索风机转速、风阀开度和空调负荷；优先压低最高温度、平均温度和温差，再在满足热约束的候选动作中优化系统能耗。
            """)
        st.caption("本页面结果为降阶热网络模型计算值，不是电池实测结果或Fluent CFD验证结果。模型参数仍需通过实验、设备曲线和实物边界条件进一步标定。")

if compare.open:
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
        st.dataframe(table,width="stretch")

        st.caption("八区最大温差：模型把电池舱简化为8个等效热区；每个时刻计算8个热区温度中的最高值减最低值，再取整个仿真时段的最大值。它反映分区温度均匀性，不是144个电芯之间的单体温差。")
        tabs = st.tabs(["① 温度与温差","② 累计能耗","③ 设备响应","④ PCM状态","⑤ 设备参数"])
        with tabs[0]:
            st.plotly_chart(comparison_chart(results,"Tmax_C","电池最高温度变化","温度（℃）",target_t),width="stretch",theme=None)
            st.plotly_chart(comparison_chart(results,"Tmean_C","电池平均温度变化","温度（℃）"),width="stretch",theme=None)
            st.plotly_chart(comparison_chart(results,"dTmax_C","八区最大温差变化","温差（℃）",target_spread),width="stretch",theme=None)
        with tabs[1]:
            st.plotly_chart(comparison_chart(results,"total_energy_kWh","热管理系统累计总能耗","累计能耗（kWh）"),width="stretch",theme=None)
            fig = go.Figure()
            for col,label in [("fan_energy_kWh","风机"),("ac_energy_kWh","空调"),("valve_energy_kWh","风阀"),("aux_energy_kWh","辅助设备")]:
                fig.add_trace(go.Bar(name=label,x=GROUPS,y=[results[n][col].iloc[-1] for n in GROUPS]))
            fig.update_layout(barmode="stack",title="三组系统总能耗构成",yaxis_title="能耗（kWh）")
            st.plotly_chart(dark_chart(fig,360),width="stretch",theme=None)
        with tabs[2]:
            for col,title,unit in [
                ("fan_speed","风机转速指令","比例（0–1）"),
                ("ac_fraction","空调负荷指令","比例（0–1）"),
                ("valve_pct","电动风阀开度","开度（%）"),
                ("airflow_m3h","总送风量","风量（m³/h）"),
            ]:
                st.plotly_chart(comparison_chart(results,col,title,unit),width="stretch",theme=None)
        with tabs[3]:
            st.plotly_chart(comparison_chart(results,"PCM_T_C","PCM等效温度变化","温度（℃）"),width="stretch",theme=None)
            st.plotly_chart(comparison_chart(results,"PCM_liquid","PCM液相率变化","液相率（0–1）"),width="stretch",theme=None)
            st.plotly_chart(comparison_chart(results,"PCM_remaining_MJ","PCM剩余储热能力变化","剩余储热（MJ）"),width="stretch",theme=None)
        with tabs[4]:
            st.subheader("风机参数库")
            st.dataframe(pd.DataFrame(FAN_DB).T,width="stretch")
            st.subheader("空调参数库")
            st.dataframe(pd.DataFrame(AC_DB).T,width="stretch")
            st.subheader("WT-CPCM材料参数")
            st.dataframe(pd.DataFrame([
                ["密度",1100,"kg/m³"],["比热容",1740,"J/(kg·K)"],
                ["导热系数",3.5,"W/(m·K)"],["相变温区","38–43","℃"],
                ["相变潜热",120,"kJ/kg"],
            ],columns=["参数","数值","单位"]),width="stretch")

        st.divider()
        left,right = st.columns(2)
        with left:
            st.download_button(
                "下载三组评价指标 CSV",
                table.to_csv(encoding="utf-8-sig").encode("utf-8-sig"),
                file_name="thermal_management_summary_v22_8.csv",
                mime="text/csv",width="stretch"
            )
        with right:
            all_df = pd.concat([df.assign(控制策略=name) for name,df in results.items()],ignore_index=True)
            st.download_button(
                "下载全时序仿真数据 CSV",
                all_df.to_csv(index=False).encode("utf-8-sig"),
                file_name="thermal_management_timeseries_v22_8.csv",
                mime="text/csv",width="stretch"
            )


if cad192.open:
    from cad192_mpc import (load_cad_assets, run_open_loop, run_closed_loop_mpc,
                            summarize_192, validate_parameter_document,
                            validate_actuator_map, run_synthetic_qa)
    from stage19_3 import audit_manifest
    with cad192:
        st.markdown('<div class="section-head">储能电池舱三维设计效果图</div>',unsafe_allow_html=True)
        cabin_photo(large=True)
        st.caption("用户提供的三维设计效果图（静态），不代表实时仿真温度。")
        with st.expander("查看可旋转的简化结构示意"):
            st.plotly_chart(cabin_view(),width="stretch",theme=None,key="cad_cabin")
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
                    st.plotly_chart(dark_chart(temp_fig,350),width="stretch",theme=None)

                    spread_fig = go.Figure()
                    spread_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.dTmax_C,name="144芯最大温差",line=dict(color="#55d6b0",width=2.8),fill="tozeroy"))
                    spread_fig.add_hline(y=float(target_192_dt),line_dash="dash",line_color="#ffb454",annotation_text="温差目标")
                    spread_fig.update_layout(title="144芯最大温差趋势",xaxis_title="时间（h）",yaxis_title="温差（℃）")
                    st.plotly_chart(dark_chart(spread_fig,300),width="stretch",theme=None)

                    cell_cols = [c for c in result_192.columns if c.startswith("T_") and c.endswith("_C")]
                    if cell_cols:
                        cell_heat = go.Figure(go.Heatmap(
                            x=result_192.time_h,y=cell_cols,z=result_192[cell_cols].to_numpy().T,
                            colorscale=[[0,"#164a70"],[0.45,"#1b9a9b"],[0.72,"#e1a44b"],[1,"#e85d5d"]],
                            colorbar=dict(title="温度（℃）")))
                        cell_heat.update_layout(title="144个电芯温度分布时序图",xaxis_title="时间（h）",yaxis_title="Cell_ID")
                        st.plotly_chart(dark_chart(cell_heat,520,False),width="stretch",theme=None)

                    pcm_cols = [c for c in result_192.columns if c.startswith("TP_PCM_") and c.endswith("_C")]
                    if pcm_cols:
                        pcm_heat = go.Figure(go.Heatmap(
                            x=result_192.time_h,y=pcm_cols,z=result_192[pcm_cols].to_numpy().T,
                            colorscale="Viridis",colorbar=dict(title="温度（℃）")))
                        pcm_heat.update_layout(title="24个PCM区域温度分布",xaxis_title="时间（h）",yaxis_title="PCM区域")
                        st.plotly_chart(dark_chart(pcm_heat,380,False),width="stretch",theme=None)

                    if "total_energy_kWh" in result_192:
                        st.markdown('<div class="section-head">D / 风机—风阀—空调闭环决策</div>',unsafe_allow_html=True)
                        action_fig = go.Figure()
                        action_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.fan_rpm,name="风机转速（rpm）"))
                        action_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.valve_pct,name="风阀开度（%）"))
                        action_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192.ac_load_pct,name="空调负荷（%）"))
                        action_fig.update_layout(title="MPC设备控制指令",xaxis_title="时间（h）",yaxis_title="控制指令")
                        st.plotly_chart(dark_chart(action_fig,330),width="stretch",theme=None)
                        energy_fig = go.Figure()
                        for col,label in [("fan_energy_kWh","风机"),("ac_energy_kWh","空调"),("valve_energy_kWh","风阀"),("aux_energy_kWh","辅助")]:
                            energy_fig.add_trace(go.Scatter(x=result_192.time_h,y=result_192[col],name=label,stackgroup="energy"))
                        energy_fig.update_layout(title="系统累计能耗构成",xaxis_title="时间（h）",yaxis_title="累计能耗（kWh）")
                        st.plotly_chart(dark_chart(energy_fig,330),width="stretch",theme=None)

                    st.dataframe(result_192[[c for c in ["time_h","Tmax_C","Tmean_C","Tmin_C","dTmax_C","PCM_Tmean_C","fan_rpm","valve_pct","ac_load_pct","total_energy_kWh"] if c in result_192.columns]].tail(40),width="stretch",hide_index=True)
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
                st.dataframe(topology["regions"],width="stretch",hide_index=True)
                st.dataframe(topology["inter_pack_gaps"],width="stretch",hide_index=True)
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
