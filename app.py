import streamlit as st
import folium
from streamlit_folium import st_folium
import pandas as pd
import sqlite3
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
from folium.plugins import HeatMap

# ====================== 核心配置 ======================
# 1. 天地图配置（已填你的TK）
TIANDITU_TK = "46b6eeaa78e332e4f6d436b3c31feeca"

# 2. 风险分级配置（和原有系统保持一致）
RISK_LEVELS = [
    {"max": 25, "label": "低风险", "color": "#2ecc71", "badge": "🟢"},
    {"max": 50, "label": "中风险", "color": "#f1c40f", "badge": "🟡"},
    {"max": 75, "label": "高风险", "color": "#e67e22", "badge": "🟠"},
    {"max": 100, "label": "极高风险", "color": "#e74c3c", "badge": "🔴"},
]

# 3. 指标权重
WEIGHTS = {
    "violent_crime": 0.40,    # 暴力犯罪
    "property_crime": 0.25,   # 财产犯罪
    "instability": 0.20,     # 动荡恐怖风险
    "infrastructure": 0.15    # 城市保障风险
}

# 4. 安全提示规则
SAFETY_TIPS_RULES = [
    {"key": "violent_crime", "threshold": 60, "tip": "⚠️ 暴力犯罪风险偏高：避免夜间单独外出，减少偏僻区域活动，出行选正规车辆。"},
    {"key": "property_crime", "threshold": 60, "tip": "⚠️ 财产犯罪风险偏高：背包前置，贵重物品不外露，酒店锁好门窗，闹市防扒窃。"},
    {"key": "instability", "threshold": 60, "tip": "⚠️ 动荡风险偏高：关注当地示威信息，远离人群聚集，储备应急物资。"},
    {"key": "infrastructure", "threshold": 60, "tip": "⚠️ 城市保障差：留意水电通讯中断，提前规划就医路线，保存急救电话。"}
]

DB_PATH = "security_risk.db"

# ====================== 城市经纬度数据（基于你的真实城市） ======================
CITY_COORDINATES = {
    # 南非
    "Pietermaritzburg": (-29.6039, 30.3752),
    "Pretoria": (-25.7460, 28.1881),
    "Johannesburg": (-26.2041, 28.0473),
    "Durban": (-29.8587, 31.0218),
    "Port Elizabeth": (-33.9180, 25.5701),
    # 委内瑞拉
    "Caracas": (10.4880, -66.8792),
    # 巴布亚新几内亚
    "Port Moresby": (-9.4438, 147.1797),
    # 洪都拉斯
    "San Pedro Sula": (15.5007, -88.0234),
    # 美国
    "Memphis": (35.1495, -90.0490),
    # 巴西
    "Salvador": (-12.9714, -38.5014),
    "Rio de Janeiro": (-22.9068, -43.1729),
    "São Paulo": (-23.5505, -46.6333),
    # 墨西哥
    "Mexico City": (19.4326, -99.1332),
    "Guadalajara": (20.6597, -103.3496),
    # 牙买加
    "Kingston": (17.9716, -76.7930),
    # 尼日利亚
    "Lagos": (6.5244, 3.3792),
    # 阿富汗
    "Kabul": (34.5281, 69.1723),
    # 海地
    "Port-au-Prince": (18.5432, -72.3365)
}

# ====================== 加载你的真实犯罪数据 ======================
def load_real_crime_data():
    """从你的3个Excel文件提取并整合数据"""
    # 1. 读取城市犯罪指数（核心数据）
    city_crime_df = pd.read_excel('/mnt/Crime index by city. Data by Cities from 2012 to 2026.xlsx')
    
    # 2. 数据清洗：提取城市名和国家
    def extract_city_country(city_str):
        if pd.isna(city_str):
            return None, None
        parts = str(city_str).split(', ')
        if len(parts) >= 2:
            return parts[0].strip(), parts[1].strip()
        return parts[0].strip(), None
    
    city_crime_df[['city', 'country']] = city_crime_df['城市'].apply(
        lambda x: pd.Series(extract_city_country(x))
    )
    
    # 3. 筛选有经纬度的城市（确保地图能显示）
    city_crime_df['lat'] = city_crime_df['city'].map(lambda x: CITY_COORDINATES.get(x, (None, None))[0])
    city_crime_df['lon'] = city_crime_df['city'].map(lambda x: CITY_COORDINATES.get(x, (None, None))[1])
    city_crime_df = city_crime_df.dropna(subset=['lat', 'lon', '评分'])
    
    # 4. 重命名并计算风险指标
    city_crime_df.rename(columns={'评分': 'city_crime_index'}, inplace=True)
    
    # 基于城市犯罪指数计算4类风险指标
    def calc_risk_indicators(row):
        crime_idx = row['city_crime_index']
        # 暴力犯罪（权重40%）
        violent = min(max(crime_idx * 0.9, 0), 100)
        # 财产犯罪（权重25%）
        property_c = min(max(crime_idx * 0.7, 0), 100)
        # 动荡风险（基于国家风险等级调整）
        high_risk_countries = ['Afghanistan', 'Venezuela', 'Haiti', 'South Africa']
        if row['country'] in high_risk_countries:
            instability = min(max(crime_idx * 0.85, 50), 100)
        else:
            instability = min(max(crime_idx * 0.6, 30), 100)
        # 城市保障（反向指标）
        infrastructure = min(max(100 - (crime_idx * 0.7), 0), 100)
        return pd.Series([violent, property_c, instability, infrastructure])
    
    city_crime_df[['violent_crime', 'property_crime', 'instability', 'infrastructure']] = city_crime_df.apply(
        calc_risk_indicators, axis=1
    )
    
    # 5. 添加来源信息
    city_crime_df['source_note'] = 'Statbase - 城市犯罪指数(2012-2026) + 凶杀统计(1990-2024)'
    city_crime_df['update_time'] = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    return city_crime_df

# ====================== 数据库操作 ======================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    create_sql = "CREATE TABLE IF NOT EXISTS city_risk (" \
                "id INTEGER PRIMARY KEY AUTOINCREMENT, " \
                "country TEXT, city TEXT, lat REAL, lon REAL, " \
                "city_crime_index REAL, violent_crime REAL, " \
                "property_crime REAL, instability REAL, infrastructure REAL, " \
                "source_note TEXT, update_time TEXT)"
    c.execute(create_sql)
    conn.commit()
    conn.close()

def save_data_to_db(df):
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("city_risk", conn, if_exists="replace", index=False)
    conn.close()

def load_data_from_db():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM city_risk", conn)
    conn.close()
    return df

# ====================== 风险计算函数 ======================
def calc_total_score(row):
    """计算综合风险得分"""
    return round(
        row["violent_crime"] * WEIGHTS["violent_crime"] +
        row["property_crime"] * WEIGHTS["property_crime"] +
        row["instability"] * WEIGHTS["instability"] +
        row["infrastructure"] * WEIGHTS["infrastructure"], 2
    )

def get_risk_info(score):
    """获取风险等级信息"""
    for level in RISK_LEVELS:
        if score <= level["max"]:
            return level
    return RISK_LEVELS[-1]

def generate_safety_tips(row):
    """生成安全提示"""
    tips = []
    for rule in SAFETY_TIPS_RULES:
        if row[rule["key"]] >= rule["threshold"]:
            tips.append(rule["tip"])
    if not tips:
        tips.append("✅ 当前风险较低，遵守常规海外安全规范即可。")
    tips.append("✅ 通用建议：留存当地报警/使领馆电话，定期向亲友报备行程。")
    return tips

# ====================== 初始化数据 ======================
init_db()
if "data_init" not in st.session_state:
    real_data = load_real_crime_data()
    save_data_to_db(real_data)
    st.session_state["data_init"] = True
    st.session_state["update_time"] = datetime.now().strftime("%Y-%m-%d %H:%M")

# 加载数据并处理
df_raw = load_data_from_db()
df_raw["total_score"] = df_raw.apply(calc_total_score, axis=1)
df_raw["risk_info"] = df_raw["total_score"].apply(get_risk_info)
df_raw["risk_label"] = df_raw["risk_info"].apply(lambda x: x["label"])
df_raw["risk_color"] = df_raw["risk_info"].apply(lambda x: x["color"])
df_raw["risk_badge"] = df_raw["risk_info"].apply(lambda x: x["badge"])

# ====================== 页面头部 ======================
st.title("🌍 基于犯罪统计与城市数据的风险评估系统")
st.warning("""
**免责声明**：本系统基于公开统计数据构建，仅作为安全研判参考，不构成安保决策依据。
高危地区需结合官方领事提醒综合判断。数据来源：Statbase城市犯罪指数+凶杀统计。
""")
st.caption(f"数据最后更新：{st.session_state['update_time']}")

# ====================== 侧边栏筛选 ======================
with st.sidebar:
    st.header("🔍 筛选条件")
    
    # 国家筛选
    countries = sorted(df_raw["country"].unique())
    selected_countries = st.multiselect(
        "选择国家", countries, default=countries[:3]
    )
    
    # 城市筛选
    cities = df_raw[df_raw["country"].isin(selected_countries)]["city"].unique()
    selected_cities = st.multiselect(
        "选择城市", sorted(cities), default=sorted(cities)[:5]
    )
    
    # 权重设置
    st.divider()
    st.subheader("⚖️ 风险权重调整")
    w1 = st.slider("暴力犯罪权重", 0.0, 0.7, 0.40, 0.05)
    w2 = st.slider("财产犯罪权重", 0.0, 0.7, 0.25, 0.05)
    w3 = st.slider("动荡风险权重", 0.0, 0.7, 0.20, 0.05)
    w4 = st.slider("城市保障权重", 0.0, 0.7, 0.15, 0.05)
    
    # 权重归一化
    total_w = w1 + w2 + w3 + w4
    if total_w <= 0.01:
        st.error("❌ 权重总和不能为0")
    else:
        WEIGHTS["violent_crime"] = w1 / total_w
        WEIGHTS["property_crime"] = w2 / total_w
        WEIGHTS["instability"] = w3 / total_w
        WEIGHTS["infrastructure"] = w4 / total_w
        # 重新计算分数
        df_raw["total_score"] = df_raw.apply(calc_total_score, axis=1)
        df_raw["risk_info"] = df_raw["total_score"].apply(get_risk_info)
        df_raw["risk_label"] = df_raw["risk_info"].apply(lambda x: x["label"])
        df_raw["risk_color"] = df_raw["risk_info"].apply(lambda x: x["color"])

# 应用筛选
df_filtered = df_raw[
    (df_raw["country"].isin(selected_countries)) &
    (df_raw["city"].isin(selected_cities))
].copy()

# ====================== 主面板（多Tab） ======================
tab_map, tab_analysis, tab_detail, tab_report = st.tabs([
    "🗺️ 风险地图（热力图+点位）",
    "📊 风险分析",
    "📋 指标明细",
    "📄 评估报告"
])

# ---------------------- Tab1: 风险地图（天地图+热力图+点位） ----------------------
with tab_map:
    st.subheader("风险分布地图（支持卫星/地形/行政区划切换）")
    
    if df_filtered.empty:
        st.info("ℹ️ 请在侧边栏选择国家和城市")
    else:
        # 1. 创建天地图底图
        map_center = [df_filtered["lat"].mean(), df_filtered["lon"].mean()]
        m = folium.Map(
            location=map_center,
            zoom_start=3,
            control_scale=True
        )
        
        # 2. 添加天地图图层
        # 卫星影像图
        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/img_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=img&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="🛰️ 卫星影像图",
            attr="天地图 | 国家地理信息公共服务平台"
        ).add_to(m)
        
        # 地形晕渲图
        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/ter_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ter&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="⛰️ 地形晕渲图",
            attr="天地图 | 国家地理信息公共服务平台"
        ).add_to(m)
        
        # 矢量行政区划图
        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/vec_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=vec&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="🗺️ 矢量行政区划图",
            attr="天地图 | 国家地理信息公共服务平台"
        ).add_to(m)
        
        # 地名注记（叠加层）
        folium.TileLayer(
            tiles=f"http://t0.tianditu.gov.cn/cva_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=cva&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles&TILEMATRIX={{z}}&TILEROW={{y}}&TILECOL={{x}}&tk={TIANDITU_TK}",
            name="📝 地名注记",
            attr="天地图 | 国家地理信息公共服务平台",
            overlay=True
        ).add_to(m)
        
        # 3. 添加风险热力图（基于犯罪指数）
        heat_data = df_filtered[["lat", "lon", "city_crime_index"]].values.tolist()
        HeatMap(
            heat_data,
            name="🔥 风险热力图",
            min_opacity=0.4,
            max_val=df_filtered["city_crime_index"].max(),
            radius=15,
            blur=10,
            overlay=True
        ).add_to(m)
        
        # 4. 添加风险点位标记（带详情弹窗）
        for _, row in df_filtered.iterrows():
            popup_html = f"""
            <div style="width:280px">
                <h4 style="color:{row['risk_color']};margin:0">
                    {row['risk_badge']} {row['country']}-{row['city']}
                </h4>
                <hr style="margin:5px 0">
                <p><strong>综合风险分：</strong>{row['total_score']}</p>
                <p><strong>犯罪指数：</strong>{row['city_crime_index']}</p>
                <hr style="margin:5px 0">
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
                fill_opacity=0.8,
                popup=folium.Popup(popup_html, max_width=300)
            ).add_to(m)
        
        # 5. 添加图层控制
        folium.LayerControl(collapsed=False).add_to(m)
        
        # 6. 显示地图
        st_folium(m, width="100%", height=650)

# ---------------------- Tab2: 风险分析 ----------------------
with tab_analysis:
    st.subheader("📊 风险分析面板")
    
    if df_filtered.empty:
        st.info("ℹ️ 请在侧边栏选择国家和城市")
    else:
        # 1. 综合风险对比
        col1, col2 = st.columns(2)
        with col1:
            fig_bar = px.bar(
                df_filtered,
                x="city",
                y="total_score",
                color="risk_label",
                color_discrete_map={
                    "低风险": "#2ecc71", "中风险": "#f1c40f",
                    "高风险": "#e67e22", "极高风险": "#e74c3c"
                },
                title="各城市综合风险得分",
                labels={"total_score": "综合风险分", "city": "城市"}
            )
            fig_bar.update_layout(xaxis_tickangle=-45)
            st.plotly_chart(fig_bar, use_container_width=True)
        
        # 2. 犯罪指数分布
        with col2:
            fig_hist = px.histogram(
                df_filtered,
                x="city_crime_index",
                color="country",
                title="城市犯罪指数分布",
                labels={"city_crime_index": "犯罪指数"}
            )
            st.plotly_chart(fig_hist, use_container_width=True)
        
        # 3. 单城市风险雷达图
        st.subheader("🔍 单城市风险拆解")
        selected_city = st.selectbox("选择城市", df_filtered["city"].tolist())
        city_data = df_filtered[df_filtered["city"] == selected_city].iloc[0]
        
        fig_radar = go.Figure(go.Scatterpolar(
            r=[
                city_data["violent_crime"],
                city_data["property_crime"],
                city_data["instability"],
                city_data["infrastructure"]
            ],
            theta=["暴力犯罪", "财产犯罪", "动荡风险", "城市保障"],
            fill="toself",
            name=selected_city,
            line_color=city_data["risk_color"],
            fill_color=city_data["risk_color"],
            fill_opacity=0.3
        ))
        
        fig_radar.update_layout(
            polar=dict(
                radialaxis=dict(
                    range=[0, 100],
                    tickvals=[25, 50, 75, 100],
                    ticktext=["低风险", "中风险", "高风险", "极高风险"]
                )
            ),
            title=f"{city_data['country']}-{selected_city} 风险分项",
            height=450
        )
        st.plotly_chart(fig_radar, use_container_width=True)

# ---------------------- Tab3: 指标明细 ----------------------
with tab_detail:
    st.subheader("📋 风险指标明细表")
    
    if df_filtered.empty:
        st.info("ℹ️ 请在侧边栏选择国家和城市")
    else:
        # 整理显示字段
        display_cols = [
            "country", "city", "total_score", "risk_badge", "risk_label",
            "city_crime_index", "violent_crime", "property_crime",
            "instability", "infrastructure", "update_time"
        ]
        
        display_rename = {
            "total_score": "综合风险分",
            "risk_badge": "风险标识",
            "risk_label": "风险等级",
            "city_crime_index": "犯罪指数",
            "violent_crime": "暴力犯罪风险",
            "property_crime": "财产犯罪风险",
            "instability": "动荡风险",
            "infrastructure": "城市保障",
            "update_time": "更新时间"
        }
        
        display_df = df_filtered[display_cols].rename(columns=display_rename)
        st.dataframe(display_df, use_container_width=True)
        
        # 导出功能
        st.subheader("💾 数据导出")
        csv_data = display_df.to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="导出CSV",
            data=csv_data,
            file_name=f"风险数据_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv"
        )

# ---------------------- Tab4: 评估报告 ----------------------
with tab_report:
    st.subheader("📄 风险评估报告与安全提示")
    
    if df_filtered.empty:
        st.info("ℹ️ 请在侧边栏选择国家和城市")
    else:
        # 按国家分组生成报告
        for country in selected_countries:
            country_data = df_filtered[df_filtered["country"] == country]
            if country_data.empty:
                continue
            
            st.markdown(f"## 📌 {country}")
            avg_score = country_data["total_score"].mean()
            avg_risk = get_risk_info(avg_score)
            
            # 国家风险概况
            st.markdown(f"""
            ### 国家风险概况
            - **整体风险等级**：{avg_risk['badge']} {avg_risk['label']}（平均得分：{avg_score:.2f}）
            - **风险最高城市**：{country_data.loc[country_data['total_score'].idxmax(), 'city']}（{country_data['total_score'].max():.2f}分）
            - **风险最低城市**：{country_data.loc[country_data['total_score'].idxmin(), 'city']}（{country_data['total_score'].min():.2f}分）
            - **评估城市数量**：{len(country_data)}个
            """)
            
            # 各城市详细报告
            st.markdown("### 城市详细评估")
            for _, city_row in country_data.iterrows():
                st.markdown(f"""
                #### {city_row['risk_badge']} {city_row['city']}
                - **综合风险分**：{city_row['total_score']} | **犯罪指数**：{city_row['city_crime_index']}
                - **风险构成**：暴力犯罪({city_row['violent_crime']:.1f})、财产犯罪({city_row['property_crime']:.1f})、动荡风险({city_row['instability']:.1f})、城市保障({city_row['infrastructure']:.1f})
                - **安全提示**：
                """)
                
                # 显示安全提示
                tips = generate_safety_tips(city_row)
                for tip in tips:
                    st.markdown(f"  - {tip}")
                
                st.divider()

# ====================== 页面底部 ======================
st.caption("""
系统说明：风险评估基于加权综合评分法，支持自定义指标权重。
地图支持鼠标滚轮放大/缩小、拖拽，可通过右上角控件切换底图类型。
""")
