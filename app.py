import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np
import sys
import os

sys.path.append(os.path.dirname(__file__))
from database.db_operator import DatabaseOperator
from models.preprocess import load_merged_data, get_missing_stats, fill_missing_values
from models.correlation import calc_correlation_matrix
from models.predictor import train_model

st.set_page_config(
    page_title="浙江省空气质量可视化分析平台",
    page_icon="🌤️",
    layout="wide"
)

@st.cache_resource
def init_db():
    return DatabaseOperator()

db = init_db()

@st.cache_data
def load_data():
    df = load_merged_data(db)
    df = fill_missing_values(df)
    return df

df = load_data()

st.sidebar.title("🌤️ 导航菜单")
page = st.sidebar.selectbox("请选择功能页面：", [
    "数据浏览", "数据预处理", "时空可视化", "相关性分析", "AQI预测"
])

if page == "数据浏览":
    st.title("📊 全部空气质量数据")

    col1, col2 = st.columns(2)
    with col1:
        selected_city = st.multiselect("选择城市", df["city"].unique(), default=["杭州", "宁波", "温州"])
    with col2:
        date_range = st.date_input("选择日期范围",
            value=(df["date"].min(), df["date"].max()),
            min_value=df["date"].min(),
            max_value=df["date"].max())

    mask = (df["city"].isin(selected_city)) & \
           (df["date"].dt.date >= date_range[0]) & \
           (df["date"].dt.date <= date_range[1])
    filtered_df = df[mask]

    st.dataframe(filtered_df, use_container_width=True, hide_index=True)
    st.caption(f"共 {len(filtered_df)} 条记录")

    csv = filtered_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button("下载CSV数据", csv, "air_quality_data.csv", "text/csv")

elif page == "数据预处理":
    st.title("🧹 数据预处理工具")

    st.subheader("缺失值统计")
    missing_stats = get_missing_stats(df)
    st.dataframe(missing_stats, use_container_width=True, hide_index=True)

    st.subheader("数据概览")
    col1, col2 = st.columns(2)
    with col1:
        st.metric("总记录数", len(df))
        st.metric("覆盖城市数", df["city"].nunique())
    with col2:
        st.metric("时间跨度", f"{df['date'].dt.year.nunique()} 年")
        st.metric("字段数量", len(df.columns))

    st.subheader("描述性统计")
    numeric_cols = ["aqi", "pm2_5", "pm10", "so2", "no2", "co", "o3"]
    st.dataframe(df[numeric_cols].describe().round(2), use_container_width=True)

elif page == "时空可视化":
    st.title("🗺️ 空气质量时空可视化")

    tab1, tab2, tab3 = st.tabs(["城市排名", "时间趋势", "区域热力图"])

    with tab1:
        st.subheader("城市年均AQI排名")
        city_avg = df.groupby("city")["aqi"].mean().reset_index()
        city_avg = city_avg.sort_values("aqi", ascending=False)

        fig = px.bar(city_avg, x="city", y="aqi", color="aqi",
                     color_continuous_scale="RdYlGn_r",
                     title="浙江省各城市年均AQI对比",
                     labels={"aqi": "年均AQI", "city": "城市"})
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        st.subheader("AQI时间变化趋势")
        selected_cities = st.multiselect("选择对比城市",
            df["city"].unique(), default=["杭州", "丽水", "舟山"])

        trend_df = df[df["city"].isin(selected_cities)].copy()
        trend_df["month"] = trend_df["date"].dt.to_period("M").astype(str)
        monthly_avg = trend_df.groupby(["month", "city"])["aqi"].mean().reset_index()

        fig = px.line(monthly_avg, x="month", y="aqi", color="city",
                      title="月度AQI变化趋势", markers=True)
        st.plotly_chart(fig, use_container_width=True)

        season_avg = df.groupby(["season", "city"])["aqi"].mean().reset_index()
        fig2 = px.box(season_avg, x="season", y="aqi", color="season",
                      title="四季AQI分布对比",
                      category_orders={"season": ["春季", "夏季", "秋季", "冬季"]})
        st.plotly_chart(fig2, use_container_width=True)

    with tab3:
        st.subheader("全省空气质量热力图")
        city_year = df.groupby("city")["aqi"].mean().reset_index()
        city_year = city_year.sort_values("aqi")

        fig = px.imshow([city_year["aqi"].values],
                        x=city_year["city"],
                        color_continuous_scale="RdYlGn_r",
                        labels=dict(x="城市", color="年均AQI"),
                        title="浙江省城市AQI热力分布")
        fig.update_yaxes(visible=False)
        st.plotly_chart(fig, use_container_width=True)

        st.info("💡 可接入Plotly Choropleth + 浙江省GeoJSON实现真实地理热力图")

elif page == "相关性分析":
    st.title("🔗 污染物-气象因子相关性分析")

    season = st.selectbox("选择季节", ["全年", "春季", "夏季", "秋季", "冬季"])

    if season == "全年":
        corr_df = calc_correlation_matrix(df)
    else:
        corr_df = calc_correlation_matrix(df[df["season"] == season])

    fig = px.imshow(corr_df, text_auto=".2f",
                    color_continuous_scale="RdBu_r",
                    zmin=-1, zmax=1,
                    title=f"{season} 污染物与气象因子相关系数矩阵")
    fig.update_layout(height=600)
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("""
    **解读说明：**
    - 正值表示正相关，负值表示负相关，绝对值越大相关性越强
    - 风速与颗粒物通常呈负相关（大风利于扩散）
    - 气温与臭氧通常呈正相关（高温促进光化学反应）
    """)

elif page == "AQI预测":
    st.title("📈 AQI预测模型与评估")

    if st.button("重新训练模型"):
        st.cache_data.clear()

    with st.spinner("模型训练中..."):
        model, metrics_df, pred_df = train_model(df)

    st.subheader("模型性能对比")
    st.dataframe(metrics_df, use_container_width=True)

    tab1, tab2, tab3 = st.tabs(["预测值对比", "误差分布", "典型案例"])

    with tab1:
        st.subheader("真实值 vs 预测值散点图")
        fig = px.scatter(pred_df, x="true_aqi", y="predicted_aqi",
                         color="city", opacity=0.6,
                         title="真实AQI vs 预测AQI",
                         labels={"true_aqi": "真实AQI", "predicted_aqi": "预测AQI"})
        fig.add_trace(go.Scatter(x=[0, 200], y=[0, 200],
                                 mode="lines", name="理想线",
                                 line=dict(color="blue", dash="dash")))
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        st.subheader("误差分布")
        pred_df["error"] = pred_df["predicted_aqi"] - pred_df["true_aqi"]
        pred_df["abs_error"] = pred_df["error"].abs()

        col1, col2 = st.columns(2)
        with col1:
            fig1 = px.histogram(pred_df, x="abs_error", nbins=30,
                                title="绝对误差分布")
            st.plotly_chart(fig1, use_container_width=True)
        with col2:
            fig2 = px.box(pred_df, y="error", color="city",
                          title="各城市预测误差箱线图")
            st.plotly_chart(fig2, use_container_width=True)

    with tab3:
        st.subheader("典型案例")
        top_errors = pred_df.sort_values("abs_error", ascending=False).head(5)
        st.write("预测误差较大的样本：")
        st.dataframe(top_errors, use_container_width=True, hide_index=True)

st.sidebar.divider()
st.sidebar.caption("数据可视化课程大作业")
st.sidebar.caption("[GitHub仓库](https://github.com/yourname/repo)")