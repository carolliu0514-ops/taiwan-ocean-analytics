from __future__ import annotations

from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from ocean_data import LOCATIONS, VARIABLES, fetch_location, make_insights, summarize

st.set_page_config(page_title="Taiwan Ocean Analytics｜台灣近海分析", page_icon="🌊", layout="wide")

st.markdown("""
<style>
.stApp {background: linear-gradient(180deg,#f2f8fc 0%,#ffffff 36%); color:#102a43}
.block-container {max-width:1200px; padding-top:2rem; padding-bottom:3rem}
.hero {background:linear-gradient(120deg,#062b4f,#087eaa); color:white; padding:1.7rem 2rem; border-radius:18px; margin-bottom:1.1rem}
.hero h1 {color:white; margin:0 0 .25rem 0; font-size:2.2rem}
.hero p {color:#d8f3ff; margin:0; font-size:1.04rem}
.source-note {font-size:.86rem; color:#496579}
div[data-testid="stMetric"] {background:#fff; border:1px solid #d5e7f1; border-radius:14px; padding:14px 16px; box-shadow:0 3px 12px #0b39540d}
div[data-testid="stMetricLabel"] {color:#36566b}
</style>
<div class="hero"><h1>🌊 Taiwan Ocean Analytics</h1><p>台灣近海環境分析平台｜比較北部、東部與南部的七日海洋模型預報</p></div>
""", unsafe_allow_html=True)

st.markdown("""本平台以 Open-Meteo Marine API 的逐時數值模式預報，探索基隆、花蓮與高雄近海的浪況及海表溫度。資料代表模型預報，不是浮標或測站現場實測。""")

with st.sidebar:
    st.header("分析設定")
    selected = st.multiselect("研究地區", list(LOCATIONS), default=list(LOCATIONS))
    if not selected:
        st.warning("請至少選擇一個研究地區。")
        st.stop()
    metric = st.selectbox("時間序列圖表變數", list(VARIABLES.values()))
    refresh = st.button("重新取得最新預報", type="primary", use_container_width=True)
    st.caption("預報範圍：API 提供的未來 7 日逐時資料（台灣時間）。")

if refresh:
    st.cache_data.clear()

@st.cache_data(ttl=1800, show_spinner=False)
def load_data(names: tuple[str, ...]) -> tuple[pd.DataFrame, dict[str, str], str]:
    frames: list[pd.DataFrame] = []
    errors: dict[str, str] = {}
    for name in names:
        try:
            frames.append(fetch_location(name))
        except Exception as exc:  # Keep the dashboard usable when one point fails.
            errors[name] = str(exc)
    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return combined, errors, datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

with st.spinner("正在向 Open-Meteo 取得逐時海洋預報…"):
    data, errors, fetched_at = load_data(tuple(selected))

for place, reason in errors.items():
    st.error(f"{place}資料取得失敗：{reason}。請檢查網路連線，稍後再試；此地區不會以假資料補上。")
if data.empty:
    st.error("目前無法取得任何所選地區的真實預報資料。請稍後重試，或確認網路是否可連線至 Open-Meteo Marine API。")
    st.stop()

st.caption(f"資料來源：Open-Meteo Marine API｜本次 API 請求時間：{fetched_at}｜時間顯示：Asia/Taipei")
st.info("預報性質：海洋數值模式預報，可能因模式更新、網格解析度及近岸地形而與實況不同；不可視為現場觀測或長期氣候常態。")

summary = summarize(data)
st.subheader("七日概況")
cols = st.columns(3)
for col, label in zip(cols, VARIABLES.values()):
    values = data[label].dropna()
    unit = "m" if label.startswith("海浪高度") else ("秒" if label.startswith("海浪週期") else "°C")
    col.metric(f"所選資料平均｜{label}", f"{values.mean():.2f} {unit}" if not values.empty else "無資料")

st.subheader("逐時變化")
plot_data = data.dropna(subset=[metric])
if plot_data.empty:
    st.warning(f"目前所選地區沒有「{metric}」有效值；請改選變數或地區。")
else:
    fig = px.line(plot_data, x="時間", y=metric, color="地區", markers=False,
                  labels={"時間": "台灣時間", metric: metric, "地區": "研究地區"},
                  color_discrete_sequence=["#087eaa", "#1b998b", "#f08a4b"])
    fig.update_layout(template="plotly_white", hovermode="x unified", legend_title="研究地區",
                      margin=dict(l=12,r=12,t=20,b=12), height=430)
    fig.update_xaxes(showgrid=True, gridcolor="#e7eff4")
    fig.update_yaxes(showgrid=True, gridcolor="#e7eff4")
    st.plotly_chart(fig, width="stretch")

st.subheader("地區統計比較")
st.caption("平均、最大值與標準差均由上方同一批 API 資料計算；每個變數各自忽略缺值。")
display = summary.copy()
for label in VARIABLES.values():
    for suffix in ("平均", "最大", "標準差"):
        display[f"{label}{suffix}"] = display[f"{label}{suffix}"].map(lambda v: "—" if pd.isna(v) else f"{v:.2f}")
st.dataframe(display, width="stretch", hide_index=True)

st.subheader("自動分析摘要")
for insight in make_insights(summary):
    st.markdown(f"- {insight}")
st.caption("摘要只描述本次所選座標與七日預報期間的數值，不代表長期區域氣候差異，也不推論因果關係。")

st.subheader("下載逐時資料")
csv = data.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
st.download_button("下載 CSV（Excel 可讀）", csv, "taiwan_ocean_forecast_7day.csv", "text/csv", type="primary")

with st.expander("資料來源、缺值與研究限制"):
    st.markdown("""
- **來源**：[Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api)，海浪模式預報約為公里級網格；實際解析度和可用變數依來源模式而異。
- **時間**：API 請求使用 `Asia/Taipei`，頁面標示的是本次請求時間；預報會隨模式更新而改變。
- **缺值**：若 API 對某變數回傳空值，統計會略過該值；若某地區請求失敗，頁面會明確顯示錯誤，不使用模擬資料代替。
- **限制**：三個座標是區域代表點，不等同整段海岸；近岸地形、海流、風暴及模型網格可能造成差異。七日預報不能代表長期氣候。
- **重現性**：資料會快取 30 分鐘，可按側欄按鈕重新請求。不同時間下載的 CSV 可能不同。
""")
