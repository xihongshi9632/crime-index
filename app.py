import streamlit as st
import folium
from streamlit_folium import st_folium
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sqlite3
from datetime import datetime

# ===================== 天地图密钥（已经填好你的tk）=====================
TIANDITU_TK = "46b6eeaa78e332e4f6d436b3c31feeca"
# ======================================================================

st.set_page_config(page_title="基于犯罪统计与城市数据的风险评估系统", layout="wide")
st.title("🗺️ 基于犯罪统计与城市数据的风险评估系统")

# ---------------------- 天地图瓦片配置 ----------------------
tile_satellite = {
    "name": "🛰️ 卫星影像图",
    "tiles": f"http://t0.tianditu.gov.cn/img_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=img&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
    "attr": "天地图 | 国家地理信息公共服务平台"
}
tile_terrain = {
    "name": "⛰️ 地形晕渲图",
    "tiles": f"http://t0.tianditu.gov.cn/ter_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ter&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
    "attr": "天地图 | 国家地理信息公共服务平台"
}
tile_vec = {
    "name": "🗺️ 矢量行政区划图",
    "tiles": f"http://t0.tianditu.gov.cn/vec_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=vec&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
    "attr": "天地图 | 国家地理信息公共服务平台"
}
tile_anno = {
    "name": "📝 地名注记（叠加层）",
    "tiles": f"http://t0.tianditu.gov.cn/cva_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=cva&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
    "attr": "天地图 | 国家地理信息公共服务平台"
}

# ---------------------- 创建地图（默认中心点可自行修改经纬度） ----------------------
m = folium.Map(
    location=[36.0, 114.0],
    zoom_start=5,
    control_scale=True
)
folium.TileLayer(**tile_satellite).add_to(m)
folium.TileLayer(**tile_terrain).add_to(m)
folium.TileLayer(**tile_vec).add_to(m)
folium.TileLayer(**tile_anno, overlay=True).add_to(m)
folium.LayerControl(collapsed=False).add_to(m)

# ===================== 这里你后续可以在这里添加犯罪点位标记、热力图、行政区面 =====================
# 示例标记，你可以删掉或者批量替换成你的真实数据
# folium.Marker([39.9042,116.4074], popup="北京｜风险点位").add_to(m)

st.subheader("📍 风险分布地图（切换图层：卫星/地形/行政区划）")
map_data = st_folium(m, width="100%", height=650)

# ---------------------- 下面是原有系统区域，你可以按需修改、增删 ----------------------
st.divider()
st.subheader("📊 数据统计面板")

# ============ 示例测试数据，你后续替换成数据库读取 ============
df = pd.DataFrame({
    "城市":["北京","上海","广州","深圳","石家庄"],
    "风险指数":[72,65,58,61,45],
    "案件数量":[124,98,86,92,56]
})

col1, col2 = st.columns(2)
with col1:
    fig1 = px.bar(df, x="城市", y="案件数量", title="各城市案件统计")
    st.plotly_chart(fig1, use_container_width=True)
with col2:
    fig2 = px.scatter(df, x="城市", y="风险指数", size="风险指数", title="城市风险指数")
    st.plotly_chart(fig2, use_container_width=True)

st.dataframe(df, use_container_width=True)
