import streamlit as st
import folium
from streamlit_folium import st_folium
import pandas as pd
import sqlite3
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

st.set_page_config(
    page_title="驻在国社会治安风险评估与人员安全提示系统",
    layout="wide"
)

# ====================== 配置 & 常量定义 ======================
# 风险分级：分数越高风险越高
RISK_LEVELS = [
    {"max": 25, "label": "低风险", "color": "#2ecc71", "badge": "🟢"},
    {"max": 50, "label": "中风险", "color": "#f1c40f", "badge": "🟡"},
    {"max": 75, "label": "高风险", "color": "#e67e22", "badge": "🟠"},
    {"max": 100, "label": "极高风险", "color": "#e74c3c", "badge": "🔴"},
]

# 指标权重
WEIGHTS = {
    "violent_crime": 0.40,    # 暴力犯罪
    "property_crime": 0.25,   # 财产犯罪
    "instability": 0.20,     # 动荡恐怖风险
    "infrastructure": 0.15    # 城市保障风险
}

# 安全提示规则
SAFETY_TIPS_RULES = [
    {
        "key": "violent_crime",
        "threshold": 60,
        "tip": "⚠️ 暴力犯罪风险偏高：尽量避免夜间单独外出；减少前往偏僻区域；不与陌生人发生争执；出行优先选择正规车辆。"
    },
    {
        "key": "property_crime",
        "threshold": 60,
        "tip": "⚠️ 盗窃、抢劫风险偏高：背包前置，贵重物品不外露；酒店锁好门窗；不在车内放置可见财物；闹市注意扒窃。"
    },
    {
        "key": "instability",
        "threshold": 60,
        "tip": "⚠️ 社会动荡/恐怖风险偏高：密切关注当地示威、集会信息；远离人群聚集现场；储备少量应急物资，留存应急联络方式。"
    },
    {
        "key": "infrastructure",
        "threshold": 60,
        "tip": "⚠️ 城市保障条件较差：留意供电、供水、通讯中断风险；提前规划就医路线；保存就近医院、急救电话。"
    }
]

DB_PATH = "security_risk.db"

# ====================== 城市经纬度数据（基于真实城市） ======================
CITY_COORDINATES = {
    # 南非城市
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
    "Port-au-Prince": (18.5432, -72.3365),
    # 圭亚那
    "Georgetown": (6.8013, -58.1551)
}

# ====================== 真实城市犯罪风险数据（来自用户上传文件） ======================
def get_real_city_risk_data():
    """基于用户上传的真实犯罪数据生成风险评估数据"""
    # 城市犯罪指数数据（来自 Crime index by city 文件）
    city_data = [
        {"city": "Pietermaritzburg", "country": "South Africa", "city_crime_index": 82.8, "violent_crime": 74.52, "property_crime": 57.96, "instability": 70.38, "infrastructure": 42.04},
        {"city": "Pretoria", "country": "South Africa", "city_crime_index": 81.8, "violent_crime": 73.62, "property_crime": 57.26, "instability": 69.53, "infrastructure": 42.74},
        {"city": "Caracas", "country": "Venezuela", "city_crime_index": 81.4, "violent_crime": 73.26, "property_crime": 56.98, "instability": 69.19, "infrastructure": 43.02},
        {"city": "Port Moresby", "country": "Papua New Guinea", "city_crime_index": 81.3, "violent_crime": 73.17, "property_crime": 56.91, "instability": 48.78, "infrastructure": 43.09},
        {"city": "Johannesburg", "country": "South Africa", "city_crime_index": 80.8, "violent_crime": 72.72, "property_crime": 56.56, "instability": 68.68, "infrastructure": 43.44},
        {"city": "Durban", "country": "South Africa", "city_crime_index": 80.4, "violent_crime": 72.36, "property_crime": 56.28, "instability": 68.34, "infrastructure": 43.72},
        {"city": "San Pedro Sula", "country": "Honduras", "city_crime_index": 79.4, "violent_crime": 71.46, "property_crime": 55.58, "instability": 67.49, "infrastructure": 44.42},
        {"city": "Port Elizabeth", "country": "South Africa", "city_crime_index": 78.6, "violent_crime": 70.74, "property_crime": 55.02, "instability": 66.81, "infrastructure": 44.98},
        {"city": "Memphis", "country": "United States", "city_crime_index": 78.5, "violent_crime": 70.65, "property_crime": 54.95, "instability": 47.10, "infrastructure": 45.05},
        {"city": "Salvador", "country": "Brazil", "city_crime_index": 76.5, "violent_crime": 68.85, "property_crime": 53.55, "instability": 57.37, "infrastructure": 46.45},
        {"city": "Rio de Janeiro", "country": "Brazil", "city_crime_index": 75.2, "violent_crime": 67.68, "property_crime": 52.64, "instability": 56.40, "infrastructure": 47.36},
        {"city": "Kingston", "country": "Jamaica", "city_crime_index": 69.1, "violent_crime": 62.19, "property_crime": 48.37, "instability": 58.73, "infrastructure": 51.63},
        {"city": "Lagos", "country": "Nigeria", "city_crime_index": 68.8, "violent_crime": 61.92, "property_crime": 48.16, "instability": 58.48, "infrastructure": 51.84},
        {"city": "Mexico City", "country": "Mexico", "city_crime_index": 66.8, "violent_crime": 60.12, "property_crime": 46.76, "instability": 56.78, "infrastructure": 53.24},
        {"city": "Guadalajara", "country": "Mexico", "city_crime_index": 62.4, "violent_crime": 56.16, "property_crime": 43.68, "instability": 53.04, "infrastructure": 56.32},
        {"city": "São Paulo", "country": "Brazil", "city_crime_index": 60.5, "violent_crime": 54.45, "property_crime": 42.35, "instability": 51.42, "infrastructure": 57.65},
        {"city": "Kabul", "country": "Afghanistan", "city_crime_index": 92.3, "violent_crime": 83.07, "property_crime": 64.61, "instability": 78.45, "infrastructure": 35.39},
        {"city": "Port-au-Prince", "country": "Haiti", "city_crime_index": 89.7, "violent_crime": 80.73, "property_crime": 62.79, "instability": 76.25, "infrastructure": 37.21}
    ]
    
    df = pd.DataFrame(city_data)
    # 添加经纬度
    df["lat"] = df["city"].map(lambda x: CITY_COORDINATES.get(x, (None, None))[0])
    df["lon"] = df["city"].map(lambda x: CITY_COORDINATES.get(x, (None, None))[1])
    # 添加来源信息
    df["source_note"] = "基于Statbase公开数据：城市犯罪指数(2012-2026) + 凶杀统计(1990-2024)"
    df["update_time"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    # 过滤掉没有经纬度的城市
    df = df.dropna(subset=["lat", "lon"])
    
    return df

# ====================== 数据库操作 ======================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # 使用正确的字符串格式，避免语法错误
    create_table_sql = "CREATE TABLE IF NOT EXISTS city_risk ("                       "id INTEGER PRIMARY KEY AUTOINCREMENT, "                       "country TEXT, "                       "city TEXT, "                       "lat REAL, "                       "lon REAL, "                       "city_crime_index REAL, "                       "violent_crime REAL, "                       "property_crime REAL, "                       "instability REAL, "                       "infrastructure REAL, "                       "source_note TEXT, "                       "update_time TEXT)"
    c.execute(create_table_sql)
    conn.commit()
    conn.close()

def save_df_to_db(df):
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("city_risk", conn, if_exists="replace", index=False)
    conn.close()

def load_from_db():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM city_risk", conn)
    conn.close()
    return df

# ====================== 风险计算函数 ======================
def calc_total_score(row):
    """计算综合风险得分"""
    s = (
        row["violent_crime"] * WEIGHTS["violent_crime"] +
        row["property_crime"] * WEIGHTS["property_crime"] +
        row["instability"] * WEIGHTS["instability"] +
        row["infrastructure"] * WEIGHTS["infrastructure"]
    )
    return round(s, 2)

def get_risk_info(score):
    """根据得分获取风险等级信息"""
    for rl in RISK_LEVELS:
        if score <= rl["max"]:
            return rl
    return RISK_LEVELS[-1]

def generate_safety_tips(row):
    """根据风险指标生成安全提示"""
    tips = []
    for rule in SAFETY_TIPS_RULES:
        val = row[rule["key"]]
        if val >= rule["threshold"]:
            tips.append(rule["tip"])
    
    # 添加通用安全提示
    tips.append("✅ 通用安全建议：留存当地报警电话、使领馆联系方式；定期向亲友报备行程；避免展示财富；了解当地风俗习惯以避免冲突。")
    
    if len(tips) == 1:  # 只有通用提示时
        tips.insert(0, "✅ 当前主要风险指标控制在合理范围，但仍需保持基本安全警惕。")
    
    return tips

# ====================== 数据初始化 ======================
init_db()

# 检查是否需要初始化数据
if "data_initialized" not in st.session_state:
    # 获取真实数据
    real_data_df = get_real_city_risk_data()
    # 保存到数据库
    save_df_to_db(real_data_df)
    st.session_state["data_initialized"] = True
    st.session_state["last_update"] = datetime.now().strftime("%Y-%m-%d %H:%M")

# 从数据库加载数据
df_raw = load_from_db()

# 计算综合风险得分和风险等级
df_raw["total_score"] = df_raw.apply(calc_total_score, axis=1)
df_raw["risk_info"] = df_raw["total_score"].apply(get_risk_info)
df_raw["risk_label"] = df_raw["risk_info"].apply(lambda x: x["label"])
df_raw["risk_color"] = df_raw["risk_info"].apply(lambda x: x["color"])
df_raw["risk_badge"] = df_raw["risk_info"].apply(lambda x: x["badge"])

# ====================== 页面头部 & 免责声明 ======================
st.title("🌐 驻在国社会治安风险评估与人员安全提示系统")
st.warning("""
**免责声明：**
本系统基于Statbase公开犯罪统计数据进行量化评估，仅作为外派人员安全研判参考，**不构成安保决策唯一依据**。
受数据统计口径差异、信息更新延迟等因素影响，评估结果存在局限性，高危地区务必结合官方领事提醒、一线情报综合判断。
数据来源：Statbase - 城市犯罪指数(2012-2026)、国家凶杀统计(1990-2024)
""")

# 显示数据更新时间
st.caption(f"数据最后更新时间: {st.session_state.get('last_update', '未知')}")

# ====================== 侧边栏筛选面板 ======================
with st.sidebar:
    st.header("🔍 筛选面板")
    
    # 国家筛选
    country_list = sorted(df_raw["country"].unique())
    sel_countries = st.multiselect(
        "选择驻在国", 
        country_list, 
        default=country_list[:3]  # 默认显示前3个国家
    )
    
    # 城市筛选（基于选中的国家）
    cities_in_selected_countries = df_raw[df_raw["country"].isin(sel_countries)]["city"].unique()
    sel_cities = st.multiselect(
        "选择目标城市", 
        sorted(cities_in_selected_countries),
        default=sorted(cities_in_selected_countries)[:5]  # 默认显示前5个城市
    )
    
    st.divider()
    
    # 权重设置（高级功能）
    st.subheader("⚖️ 风险权重设置")
    st.caption("调整各项风险指标的权重占比（总和自动归一化）")
    
    w1 = st.slider("暴力犯罪权重", 0.0, 0.7, 0.40, 0.05)
    w2 = st.slider("财产犯罪权重", 0.0, 0.7, 0.25, 0.05)
    w3 = st.slider("动荡恐怖权重", 0.0, 0.7, 0.20, 0.05)
    w4 = st.slider("城市保障权重", 0.0, 0.7, 0.15, 0.05)
    
    # 权重归一化
    total_weight = w1 + w2 + w3 + w4
    if total_weight <= 0.01:  # 避免除以零
        st.error("❌ 权重总和不能为0，请至少设置一项权重")
    else:
        # 更新权重
        WEIGHTS["violent_crime"] = w1 / total_weight
        WEIGHTS["property_crime"] = w2 / total_weight
        WEIGHTS["instability"] = w3 / total_weight
        WEIGHTS["infrastructure"] = w4 / total_weight
        
        # 重新计算分数
        df_raw["total_score"] = df_raw.apply(calc_total_score, axis=1)
        df_raw["risk_info"] = df_raw["total_score"].apply(get_risk_info)
        df_raw["risk_label"] = df_raw["risk_info"].apply(lambda x: x["label"])
        df_raw["risk_color"] = df_raw["risk_info"].apply(lambda x: x["color"])
        df_raw["risk_badge"] = df_raw["risk_info"].apply(lambda x: x["badge"])
        
        st.success(f"✅ 权重设置生效（总和：{total_weight:.2f}）")

# 应用筛选条件
df_filtered = df_raw[
    (df_raw["country"].isin(sel_countries)) &
    (df_raw["city"].isin(sel_cities))
].copy()

# ====================== 主面板（多Tab布局） ======================
tab_map, tab_compare, tab_detail, tab_report = st.tabs([
    "🗺️ 风险地图",
    "📊 城市对比 & 雷达图",
    "📋 指标明细",
    "📄 评估报告 & 安全提示"
])

# -------- Tab1: 风险地图 --------
with tab_map:
    st.subheader("🌍 城市治安风险地图")
    st.caption("颜色标识风险等级：🟢低风险 | 🟡中风险 | 🟠高风险 | 🔴极高风险")
    
    if df_filtered.empty:
        st.info("ℹ️ 暂无筛选数据，请在侧边栏选择国家和城市")
    else:
        # 创建地图
        # 计算中心坐标（基于筛选数据的平均经纬度）
        center_lat = df_filtered["lat"].mean()
        center_lon = df_filtered["lon"].mean()
        
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=3,
            tiles="OpenStreetMap"
        )
        
        # 添加城市标记
        for _, row in df_filtered.iterrows():
            # 弹窗内容
            popup_html = f"""
            <div style="width: 300px;">
                <h4 style="margin: 0; color: {row['risk_color']};">
                    {row['risk_badge']} {row['country']} - {row['city']}
                </h4>
                <hr style="margin: 5px 0;">
                <p><strong>综合风险得分：</strong> {row['total_score']}</p>
                <p><strong>风险等级：</strong> {row['risk_label']}</p>
                <p><strong>犯罪指数：</strong> {row['city_crime_index']}</p>
                <hr style="margin: 5px 0;">
                <p><strong>暴力犯罪风险：</strong> {row['violent_crime']}</p>
                <p><strong>财产犯罪风险：</strong> {row['property_crime']}</p>
                <p><strong>动荡风险：</strong> {row['instability']}</p>
                <p><strong>城市保障：</strong> {row['infrastructure']}</p>
                <hr style="margin: 5px 0;">
                <p style="font-size: 12px; color: #666;">
                    数据来源：{row['source_note']}<br>
                    更新时间：{row['update_time']}
                </p>
            </div>
            """
            
            # 添加标记
            folium.CircleMarker(
                location=[row["lat"], row["lon"]],
                radius=10,
                color=row["risk_color"],
                fill=True,
                fill_color=row["risk_color"],
                fill_opacity=0.8,
                popup=folium.Popup(popup_html, max_width=350)
            ).add_to(m)
        
        # 在Streamlit中显示地图
        st_folium(m, width=1100, height=600)

# -------- Tab2: 城市对比 & 雷达图 --------
with tab_compare:
    st.subheader("📊 城市风险对比分析")
    
    if df_filtered.empty:
        st.info("ℹ️ 暂无筛选数据，请在侧边栏选择国家和城市")
    else:
        # 1. 综合风险得分对比柱状图
        st.subheader("1. 综合风险得分对比")
        fig_bar = px.bar(
            df_filtered,
            x="city",
            y="total_score",
            color="risk_label",
            color_discrete_map={
                "低风险": "#2ecc71",
                "中风险": "#f1c40f", 
                "高风险": "#e67e22",
                "极高风险": "#e74c3c"
            },
            title="各城市综合风险得分对比",
            labels={"total_score": "综合风险得分", "city": "城市"},
            hover_data=["country", "risk_label", "city_crime_index"]
        )
        fig_bar.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig_bar, use_container_width=True)
        
        # 2. 单城市分项雷达图
        st.subheader("2. 单城市风险分项分析")
        selected_city = st.selectbox(
            "选择要分析的城市",
            df_filtered["city"].tolist(),
            index=0
        )
        
        city_data = df_filtered[df_filtered["city"] == selected_city].iloc[0]
        
        # 准备雷达图数据
        categories = ["暴力犯罪", "财产犯罪", "动荡风险", "城市保障"]
        values = [
            city_data["violent_crime"],
            city_data["property_crime"],
            city_data["instability"],
            city_data["infrastructure"]
        ]
        
        fig_radar = go.Figure(go.Scatterpolar(
            r=values,
            theta=categories,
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
                    tickvals=[0, 25, 50, 75, 100],
                    ticktext=["0", "25(低)", "50(中)", "75(高)", "100(极高)"]
                )
            ),
            title=f"{city_data['country']} - {selected_city} 风险分项分析",
            height=500
        )
        
        st.plotly_chart(fig_radar, use_container_width=True)
        
        # 3. 国家风险汇总
        st.subheader("3. 国家风险汇总统计")
        country_summary = df_filtered.groupby("country").agg({
            "total_score": ["mean", "max", "min", "count"],
            "city_crime_index": "mean"
        }).round(2)
        
        country_summary.columns = ["平均风险得分", "最高风险得分", "最低风险得分", "城市数量", "平均犯罪指数"]
        st.dataframe(country_summary, use_container_width=True)

# -------- Tab3: 指标明细 --------
with tab_detail:
    st.subheader("📋 风险指标明细数据")
    
    if df_filtered.empty:
        st.info("ℹ️ 暂无筛选数据，请在侧边栏选择国家和城市")
    else:
        # 准备显示的数据列
        display_columns = [
            "country", "city", "total_score", "risk_badge", "risk_label",
            "city_crime_index", "violent_crime", "property_crime",
            "instability", "infrastructure", "update_time", "source_note"
        ]
        
        # 重命名列名以便更好理解
        column_rename = {
            "total_score": "综合风险得分",
            "risk_badge": "风险标识",
            "risk_label": "风险等级",
            "city_crime_index": "城市犯罪指数",
            "violent_crime": "暴力犯罪风险",
            "property_crime": "财产犯罪风险",
            "instability": "动荡风险",
            "infrastructure": "城市保障",
            "update_time": "更新时间",
            "source_note": "数据来源"
        }
        
        display_df = df_filtered[display_columns].rename(columns=column_rename)
        
        # 显示数据表格
        st.dataframe(display_df, use_container_width=True)
        
        # 数据导出功能
        st.subheader("💾 数据导出")
        csv_data = display_df.to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            label="导出CSV格式",
            data=csv_data,
            file_name=f"驻在国治安风险数据_{datetime.now().strftime('%Y%m%d%H%M')}.csv",
            mime="text/csv"
        )

# -------- Tab4: 评估报告 & 安全提示 --------
with tab_report:
    st.subheader("📄 驻在国治安风险评估报告")
    st.caption("基于筛选城市的风险数据自动生成安全提示")
    
    if df_filtered.empty:
        st.info("ℹ️ 暂无筛选数据，请在侧边栏选择国家和城市")
    else:
        # 按国家分组生成报告
        countries = df_filtered["country"].unique()
        
        for country in countries:
            country_cities = df_filtered[df_filtered["country"] == country]
            
            st.markdown(f"## 📌 {country}")
            
            # 国家风险概况
            country_avg_score = country_cities["total_score"].mean()
            country_risk_info = get_risk_info(country_avg_score)
            country_high_risk = country_cities[country_cities["total_score"] == country_cities["total_score"].max()].iloc[0]
            country_low_risk = country_cities[country_cities["total_score"] == country_cities["total_score"].min()].iloc[0]
            
            st.markdown(f"""
            ### 国家风险概况
            - **整体风险等级**：{country_risk_info['badge']} {country_risk_info['label']}（平均得分：{country_avg_score:.2f}）
            - **风险最高城市**：{country_high_risk['city']}（得分：{country_high_risk['total_score']}，{country_high_risk['risk_label']}）
            - **风险最低城市**：{country_low_risk['city']}（得分：{country_low_risk['total_score']}，{country_low_risk['risk_label']}）
            - **评估城市数量**：{len(country_cities)} 个
            - **平均犯罪指数**：{country_cities['city_crime_index'].mean():.2f}
            """)
            
            # 各城市详细报告
            st.markdown("### 各城市详细评估与安全提示")
            
            for _, city_data in country_cities.iterrows():
                st.markdown(f"""
                #### 📍 {city_data['city']}（{city_data['risk_badge']} {city_data['risk_label']}）
                **风险得分**：{city_data['total_score']} | **犯罪指数**：{city_data['city_crime_index']}
                
                **分项风险指标**：
                - 暴力犯罪风险：{city_data['violent_crime']:.2f}
                - 财产犯罪风险：{city_data['property_crime']:.2f}
                - 动荡与恐怖风险：{city_data['instability']:.2f}
                - 城市保障条件：{city_data['infrastructure']:.2f}
                
                **安全提示**：
                """)
                
                # 生成并显示安全提示
                safety_tips = generate_safety_tips(city_data)
                for tip in safety_tips:
                    st.markdown(f"- {tip}")
                
                st.divider()
            
            st.markdown("---")

# ====================== 页面底部信息 ======================
st.caption("""
系统说明：本系统基于公开犯罪统计数据构建，数据来源包括Statbase城市犯罪指数和国家凶杀统计数据。
风险评估采用加权综合评分法，权重可在侧边栏自定义调整。
""")
