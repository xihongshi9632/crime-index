import streamlit as st
import folium
from folium.plugins import HeatMap
from streamlit_folium import st_folium
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# ===================== 配置 =====================
TIANDITU_TK = "46b6eeaa78e332e4f6d436b3c31feeca"

RISK_LEVELS = [
    {"max": 25, "label": "低风险", "color": "#2ecc71", "badge": "🟢"},
    {"max": 50, "label": "中风险", "color": "#f1c40f", "badge": "🟡"},
    {"max": 75, "label": "高风险", "color": "#e67e22", "badge": "🟠"},
    {"max": 100, "label": "极高风险", "color": "#e74c3c", "badge": "🔴"},
]

WEIGHTS = {
    "violent_crime": 0.40,
    "property_crime": 0.25,
    "instability": 0.20,
    "infrastructure": 0.15,
}

SAFETY_TIPS_RULES = [
    {"key": "violent_crime", "threshold": 60, "tip": "⚠️ 暴力犯罪风险偏高：避免夜间单独外出，减少偏僻区域活动。"},
    {"key": "property_crime", "threshold": 60, "tip": "⚠️ 财产犯罪风险偏高：背包前置，贵重物品不外露，闹市防扒窃。"},
    {"key": "instability", "threshold": 60, "tip": "⚠️ 动荡风险偏高：关注当地集会和安全通知，远离人群聚集区域。"},
    {"key": "infrastructure", "threshold": 60, "tip": "⚠️ 城市保障风险偏高：提前确认就医、通讯和交通应急方案。"},
]

# ===================== 内置城市数据 =====================
CITY_DATA = [
    {"country": "South Africa", "city": "Pietermaritzburg", "lat": -29.6039, "lon": 30.3752, "crime_index": 72.5},
    {"country": "South Africa", "city": "Pretoria", "lat": -25.7460, "lon": 28.1881, "crime_index": 69.0},
    {"country": "South Africa", "city": "Johannesburg", "lat": -26.2041, "lon": 28.0473, "crime_index": 74.8},
    {"country": "South Africa", "city": "Durban", "lat": -29.8587, "lon": 31.0218, "crime_index": 68.3},
    {"country": "South Africa", "city": "Port Elizabeth", "lat": -33.9180, "lon": 25.5701, "crime_index": 64.7},
    {"country": "Venezuela", "city": "Caracas", "lat": 10.4880, "lon": -66.8792, "crime_index": 84.2},
    {"country": "Papua New Guinea", "city": "Port Moresby", "lat": -9.4438, "lon": 147.1797, "crime_index": 77.9},
    {"country": "Honduras", "city": "San Pedro Sula", "lat": 15.5007, "lon": -88.0234, "crime_index": 79.6},
    {"country": "USA", "city": "Memphis", "lat": 35.1495, "lon": -90.0490, "crime_index": 65.4},
    {"country": "Brazil", "city": "Salvador", "lat": -12.9714, "lon": -38.5014, "crime_index": 70.1},
    {"country": "Brazil", "city": "Rio de Janeiro", "lat": -22.9068, "lon": -43.1729, "crime_index": 72.3},
    {"country": "Brazil", "city": "São Paulo", "lat": -23.5505, "lon": -46.6333, "crime_index": 66.8},
    {"country": "Mexico", "city": "Mexico City", "lat": 19.4326, "lon": -99.1332, "crime_index": 63.5},
    {"country": "Mexico", "city": "Guadalajara", "lat": 20.6597, "lon": -103.3496, "crime_index": 61.2},
    {"country": "Jamaica", "city": "Kingston", "lat": 17.9716, "lon": -76.7930, "crime_index": 75.4},
    {"country": "Nigeria", "city": "Lagos", "lat": 6.5244, "lon": 3.3792, "crime_index": 68.9},
    {"country": "Afghanistan", "city": "Kabul", "lat": 34.5281, "lon": 69.1723, "crime_index": 82.1},
    {"country": "Haiti", "city": "Port-au-Prince", "lat": 18.5432, "lon": -72.3365, "crime_index": 80.4},
]

df = pd.DataFrame(CITY_DATA)

# ===================== 风险指标计算 =====================
HIGH_RISK_COUNTRIES = ["Afghanistan", "Venezuela", "Haiti", "South Africa"]

def calc_indicators(row):
    idx = row["crime_index"]
    violent = min(max(idx * 0.92, 0), 100)
    property_c = min(max(idx * 0.78, 0), 100)
    if row["country"] in HIGH_RISK_COUNTRIES:
        instability = min(max(idx * 0.86, 50), 100)
    else:
        instability = min(max(idx * 0.62, 30), 100)
    infrastructure = min(max(100 - idx * 0.72, 0), 100)
    return pd.Series([violent, property_c, instability, infrastructure])

df[["violent_crime", "property_crime", "instability", "infrastructure"]] = df.apply(calc_indicators, axis=1)

def calc_total_score(row):
    return round(
        row["violent_crime"] * WEIGHTS["violent_crime"] +
        row["property_crime"] * WEIGHTS["property_crime"] +
        row["instability"] * WEIGHTS["instability"] +
        row["infrastructure"] * WEIGHTS["infrastructure"], 2
    )

def get_risk_info(score):
    for level in RISK_LEVELS:
        if score <= level["max"]:
            return level
    return RISK_LEVELS[-1]

df["total_score"] = df.apply(calc_total_score, axis=1)
df["risk_info"] = df["total_score"].apply(get_risk_info)
df["risk_label"] = df["risk_info"].apply(lambda x: x["label"])
df["risk_color"] = df["risk_info"].apply(lambda x: x["color"])
df["risk_badge"] = df["risk_info"].apply(lambda x: x["badge"])
df["update_time"] = datetime.now().strftime("%Y-%m-%d %H:%M")

# ===================== 页面设置 =====================
st.set_page_config(page_title="城市犯罪风险评估系统", layout="wide")
st.title("🌍 城市犯罪风险评估系统")
st.warning("本系统基于公开犯罪统计数据进行风险建模，结果仅作参考，不构成正式安保决策依据。")

# ===================== 侧边栏筛选与权重 =====================
with st.sidebar:
    st.header("🔍 筛选条件")
    countries = sorted(df["country"].unique())
    selected_countries = st.multiselect("选择国家", countries, default=countries[:5])

    st.divider()
    st.subheader("⚖️ 风险权重调整")
    w1 = st.slider("暴力犯罪权重", 0.0, 0.7, 0.40, 0.05)
    w2 = st.slider("财产犯罪权重", 0.0, 0.7, 0.25, 0.05)
    w3 = st.slider("动荡风险权重", 0.0, 0.7, 0.20, 0.05)
    w4 = st.slider("城市保障权重", 0.0, 0.7, 0.15, 0.05)

    total_w = w1 + w2 + w3 + w4
    if total_w <= 0.01:
        st.error("权重总和不能为0")
    else:
        WEIGHTS["violent_crime"] = w1 / total_w
        WEIGHTS["property_crime"] = w2 / total_w
        WEIGHTS["instability"] = w3 / total_w
        WEIGHTS["infrastructure"] = w4 / total_w
        df["total_score"] = df.apply(calc_total_score, axis=1)
        df["risk_info"] = df["total_score"].apply(get_risk_info)
        df["risk_label"] = df["risk_info"].apply(lambda x: x["label"])
        df["risk_color"] = df["risk_info"].apply(lambda x: x["color"])

df_filtered = df[df["country"].isin(selected_countries)].copy()

# ===================== Tabs =====================
tab_map, tab_analysis, tab_detail, tab_report = st.tabs([
    "🗺️ 风险地图",
    "📊 风险分析",
    "📋 指标明细",
    "📄 评估报告"
])

# ---- 地图 Tab ----
with tab_map:
    st.subheader("风险分布地图")

    if df_filtered.empty:
        st.info("请在侧边栏选择国家")
    else:
        map_center = [df_filtered["lat"].mean(), df_filtered["lon"].mean()]

        m = folium.Map(
            location=map_center,
            zoom_start=3,
            control_scale=True
        )

        # 天地图图层
        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/img_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=img&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="🛰️ 卫星影像图",
            attr="天地图"
        ).add_to(m)

        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/ter_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ter&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="⛰️ 地形晕渲图",
            attr="天地图"
        ).add_to(m)

        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/vec_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=vec&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="🗺️ 矢量行政区划图",
            attr="天地图"
        ).add_to(m)

        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/cva_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=cva&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="📝 地名注记",
            attr="天地图",
            overlay=True
        ).add_to(m)

        # 热力图
        heat_data = df_filtered[["lat", "lon", "crime_index"]].values.tolist()
        HeatMap(
            heat_data,
            name="🔥 风险热力图",
            min_opacity=0.4,
            max_val=100,
            radius=18,
            blur=12,
            overlay=True
        ).add_to(m)

        # 点位标记
        for _, row in df_filtered.iterrows():
            popup_html = f"""
            <div style="width:260px">
                <h4 style="color:{row['risk_color']};margin:0 0 6px 0">{row['risk_badge']} {row['city']}</h4>
                <p><strong>国家：</strong>{row['country']}</p>
                <p><strong>综合风险分：</strong>{row['total_score']}</p>
                <p><strong>犯罪指数：</strong>{row['crime_index']}</p>
                <hr>
                <p><strong>暴力犯罪：</strong>{row['violent_crime']:.1f}</p>
                <p><strong>财产犯罪：</strong>{row['property_crime']:.1f}</p>
                <p><strong>动荡风险：</strong>{row['instability']:.1f}</p>
                <p><strong>城市保障：</strong>{row['infrastructure']:.1f}</p>
            </div>
            """
            folium.CircleMarker(
                location=[row["lat"], row["lon"]],
                radius=8,
                color=row["risk_color"],
                fill=True,
                fill_color=row["risk_color"],
                fill_opacity=0.85,
                popup=folium.Popup(popup_html, max_width=300)
            ).add_to(m)

        folium.LayerControl(collapsed=False).add_to(m)
        st_folium(m, width="100%", height=650)

# ---- 分析 Tab ----
with tab_analysis:
    st.subheader("风险分析面板")

    if df_filtered.empty:
        st.info("请在侧边栏选择国家")
    else:
        col1, col2 = st.columns(2)

        with col1:
            fig_bar = px.bar(
                df_filtered,
                x="city",
                y="total_score",
                color="risk_label",
                color_discrete_map={
                    "低风险": "#2ecc71",
                    "中风险": "#f1c40f",
                    "高风险": "#e67e22",
                    "极高风险": "#e74c3c",
                },
                title="各城市综合风险得分",
                labels={"total_score": "综合风险分", "city": "城市"}
            )
            fig_bar.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig_bar, use_container_width=True)

        with col2:
            fig_scatter = px.scatter(
                df_filtered,
                x="crime_index",
                y="total_score",
                color="country",
                size="total_score",
                title="犯罪指数与综合风险关系",
                labels={"crime_index": "犯罪指数", "total_score": "综合风险分"}
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

        st.subheader("单城市风险雷达图")
        selected_city = st.selectbox("选择城市", df_filtered["city"].tolist())
        city_data = df_filtered[df_filtered["city"] == selected_city].iloc[0]

        fig_radar = go.Figure(go.Scatterpolar(
            r=[
                city_data["violent_crime"],
                city_data["property_crime"],
                city_data["instability"],
                city_data["infrastructure"],
            ],
            theta=["暴力犯罪", "财产犯罪", "动荡风险", "城市保障"],
            fill="toself",
            name=selected_city,
            line_color=city_data["risk_color"],
            fill_color=city_data["risk_color"],
            fill_opacity=0.35,
        ))

        fig_radar.update_layout(
            polar=dict(radialaxis=dict(range=[0, 100])),
            title=f"{city_data['country']} - {city_data['city']} 风险分项",
            height=450,
        )
        st.plotly_chart(fig_radar, use_container_width=True)

# ---- 明细 Tab ----
with tab_detail:
    st.subheader("风险指标明细表")

    if df_filtered.empty:
        st.info("请在侧边栏选择国家")
    else:
        detail_df = df_filtered[[
            "country", "city", "crime_index", "total_score", "risk_label",
            "violent_crime", "property_crime", "instability", "infrastructure", "update_time"
        ]].rename(columns={
            "country": "国家",
            "city": "城市",
            "crime_index": "犯罪指数",
            "total_score": "综合风险分",
            "risk_label": "风险等级",
            "violent_crime": "暴力犯罪",
            "property_crime": "财产犯罪",
            "instability": "动荡风险",
            "infrastructure": "城市保障",
            "update_time": "更新时间",
        })

        st.dataframe(detail_df, use_container_width=True)

        csv_data = detail_df.to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="导出CSV",
            data=csv_data,
            file_name=f"city_risk_data_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
        )

# ---- 报告 Tab ----
with tab_report:
    st.subheader("风险评估报告与安全提示")

    if df_filtered.empty:
        st.info("请在侧边栏选择国家")
    else:
        for country in selected_countries:
            country_data = df_filtered[df_filtered["country"] == country]
            if country_data.empty:
                continue

            st.markdown(f"## {country}")
            avg_score = country_data["total_score"].mean()
            risk_info = get_risk_info(avg_score)

            st.markdown(f"""
            - **整体风险等级**：{risk_info['badge']} {risk_info['label']}
            - **平均综合风险分**：{avg_score:.2f}
            - **风险最高城市**：{country_data.loc[country_data['total_score'].idxmax(), 'city']}
            - **风险最低城市**：{country_data.loc[country_data['total_score'].idxmin(), 'city']}
            """)

            for _, row in country_data.iterrows():
                tips = []
                for rule in SAFETY_TIPS_RULES:
                    if row[rule["key"]] >= rule["threshold"]:
                        tips.append(rule["tip"])
                if not tips:
                    tips.append("当前风险较低，保持常规安全防范即可。")

                with st.expander(f"{row['risk_badge']} {row['city']} ｜ 综合风险分：{row['total_score']}"):
                    st.markdown(f"""
                    - 国家：{row['country']}
                    - 犯罪指数：{row['crime_index']}
                    - 暴力犯罪：{row['violent_crime']:.1f}
                    - 财产犯罪：{row['property_crime']:.1f}
                    - 动荡风险：{row['instability']:.1f}
                    - 城市保障：{row['infrastructure']:.1f}
                    """)
                    st.markdown("**安全提示：**")
                    for tip in tips:
                        st.markdown(f"- {tip}")

st.caption("地图支持滚轮放大、拖拽和图层切换；右侧可切换卫星影像、地形晕渲、行政区划和地名注记。")
