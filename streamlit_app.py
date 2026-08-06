"""
app.py — Business Case Dashboard
---------------------------------
Dashboard de análisis estratégico de revenue (Streamlit + Plotly).

Cómo ejecutar:
    streamlit run app.py

Fuente de datos esperada: data/master_table.csv, con columnas
(al menos): orderDate, title, category, brand, country, retailerType,
priceSegment, status, revenue, stock, rating

Si tu ETL (.ipynb) exporta con otro nombre/ruta, cambia DATA_PATH abajo.
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from etl import get_master_table

# ------------------------------------------------------------------
# Configuración general de la página
# ------------------------------------------------------------------
st.set_page_config(
    page_title="Business Case Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ------------------------------------------------------------------
# Paleta de colores: blanco / negro / gris + pasteles (cyan, salmón)
# ------------------------------------------------------------------
COLOR_BLACK = "#111111"
COLOR_WHITE = "#FFFFFF"
COLOR_GRAY_DARK = "#4D4D4D"
COLOR_GRAY_MED = "#8C8C8C"
COLOR_GRAY_LIGHT = "#E8E8E8"
COLOR_CYAN = "#7FDBDA"
COLOR_SALMON = "#FFAFA0"

PLOTLY_TEMPLATE = dict(
    layout=go.Layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLOR_BLACK, family="Helvetica, Arial, sans-serif"),
        xaxis=dict(gridcolor=COLOR_GRAY_LIGHT, zerolinecolor=COLOR_GRAY_LIGHT,
                    title_font=dict(color=COLOR_BLACK), tickfont=dict(color=COLOR_BLACK)),
        yaxis=dict(gridcolor=COLOR_GRAY_LIGHT, zerolinecolor=COLOR_GRAY_LIGHT,
                    title_font=dict(color=COLOR_BLACK), tickfont=dict(color=COLOR_BLACK)),
        margin=dict(l=30, r=20, t=40, b=30),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=COLOR_BLACK)),
    )
)

# ------------------------------------------------------------------
# CSS: fondo blanco general; negro solo en banner + filtros
# ------------------------------------------------------------------
st.markdown(
    f"""
    <style>
        /* Fuerza fondo blanco en toda la app, sin depender del tema
           claro/oscuro por defecto de Streamlit Cloud */
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
            background-color: {COLOR_WHITE};
        }}
        body, p, span, label, .stMarkdown {{
            color: {COLOR_GRAY_DARK};
        }}

        .block-container {{ padding-top: 1.2rem; padding-bottom: 2rem; }}
        #MainMenu, footer {{ visibility: hidden; }}

        .dashboard-banner {{
            background-color: {COLOR_BLACK};
            padding: 2.2rem 1rem 1.6rem 1rem;
            border-radius: 6px;
            margin-bottom: 1.4rem;
            text-align: center;
            position: relative;
        }}
        /* 3 rayas blancas estilo logo Adidas, esquina superior izquierda */
        .adidas-stripes {{
            position: absolute;
            top: 20px;
            left: 24px;
            display: flex;
            align-items: flex-end;
            gap: 7px;
            height: 52px;
            z-index: 2;
        }}
        .adidas-stripes span {{
            display: inline-block;
            width: 11px;
            background-color: {COLOR_WHITE};
            transform: skewX(-18deg);
        }}
        .adidas-stripes span:nth-child(1) {{ height: 28px; }}
        .adidas-stripes span:nth-child(2) {{ height: 40px; }}
        .adidas-stripes span:nth-child(3) {{ height: 52px; }}
        .dashboard-banner h1 {{
            color: {COLOR_WHITE};
            font-size: 2.1rem;
            font-weight: 700;
            letter-spacing: 1px;
            margin: 0;
        }}
        .dashboard-banner p {{
            color: {COLOR_GRAY_LIGHT};
            font-size: 1rem;
            font-weight: 400;
            letter-spacing: 2px;
            text-transform: uppercase;
            margin: 0.35rem 0 0 0;
        }}

        /* Caja negra que envuelve la sección de filtros */
        .filters-box {{
            background-color: {COLOR_BLACK};
            padding: 1.2rem 1rem 1.4rem 1rem;
            border-radius: 6px;
            margin-bottom: 1.4rem;
        }}
        .filters-box .section-label-dark {{
            color: {COLOR_GRAY_LIGHT};
            font-size: 0.85rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            border-bottom: 2px solid {COLOR_GRAY_DARK};
            padding-bottom: 0.3rem;
            margin: 0 0 0.9rem 0;
        }}
        /* Labels de los widgets (Category, Brand, etc.) en blanco dentro de la caja negra */
        .filters-box [data-testid="stWidgetLabel"] p {{
            color: {COLOR_WHITE} !important;
            font-weight: 500;
        }}
        .filters-box [data-testid="stDateInputField"],
        .filters-box [data-baseweb="select"] {{
            background-color: {COLOR_WHITE};
            border-radius: 4px;
        }}

        .section-label {{
            color: {COLOR_GRAY_DARK};
            font-size: 0.85rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            border-bottom: 2px solid {COLOR_GRAY_LIGHT};
            padding-bottom: 0.3rem;
            margin: 1.2rem 0 0.8rem 0;
        }}

        div[data-testid="stMetricValue"] {{ color: {COLOR_BLACK}; }}
        div[data-testid="stMetricLabel"] p {{ color: {COLOR_BLACK} !important; font-weight: 600; }}
        /* Los "títulos" de gráficas y tablas usan st.caption; el tema
           por defecto los pinta en gris, aquí se fuerzan a negro */
        [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
            color: {COLOR_BLACK} !important;
            font-weight: 600;
        }}
    </style>

    <div class="dashboard-banner">
        <div class="adidas-stripes"><span></span><span></span><span></span></div>
        <h1>Business Case Dashboard</h1>
        <p>Strategical Analysis Carts Revenue</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------
# Carga de datos: ejecuta el ETL (etl.py) y cachea el resultado.
# @st.cache_data evita re-correr el ETL en cada interacción con los
# filtros; solo se re-ejecuta si cambia el código de get_master_table
# o si llamas st.cache_data.clear() / reinicias la app.
# Si necesitas refrescar datos periódicamente, usa el parámetro ttl,
# por ejemplo: @st.cache_data(ttl=3600) para recachear cada hora.
# ------------------------------------------------------------------
@st.cache_data
def load_data() -> pd.DataFrame:
    df = get_master_table()
    required_cols = [
        "orderDate", "title", "category", "brand", "country",
        "retailerType", "priceSegment", "status", "revenue",
    ]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        st.error(f"Faltan columnas en la tabla maestra: {missing}")
        st.stop()
    if not pd.api.types.is_datetime64_any_dtype(df["orderDate"]):
        df["orderDate"] = pd.to_datetime(df["orderDate"])
    return df


try:
    df_raw = load_data()
except Exception as e:
    st.error(f"Error ejecutando el ETL: {e}")
    st.stop()


# ------------------------------------------------------------------
# Filtros (debajo del banner) — envueltos en caja negra
# ------------------------------------------------------------------
st.markdown('<div class="filters-box"><p class="section-label-dark">Filtros</p>', unsafe_allow_html=True)

f1, f2, f3, f4 = st.columns(4)
with f1:
    min_date, max_date = df_raw["orderDate"].min(), df_raw["orderDate"].max()
    date_range = st.date_input(
        "Order Date",
        value=(min_date.date(), max_date.date()),
        min_value=min_date.date(),
        max_value=max_date.date(),
    )
with f2:
    category_sel = st.multiselect("Category", sorted(df_raw["category"].unique()))
with f3:
    brand_sel = st.multiselect("Brand", sorted(df_raw["brand"].unique()))
with f4:
    country_sel = st.multiselect("Country", sorted(df_raw["country"].unique()))

f5, f6, f7, f8 = st.columns(4)
with f5:
    retailer_sel = st.multiselect("Retailer Type", sorted(df_raw["retailerType"].unique()))
with f6:
    price_seg_sel = st.multiselect("Price Segment", sorted(df_raw["priceSegment"].unique()))
with f7:
    status_sel = st.multiselect("Status", sorted(df_raw["status"].unique()))
with f8:
    title_sel = st.multiselect("Title", sorted(df_raw["title"].unique()))

st.markdown('</div>', unsafe_allow_html=True)


def apply_filters(data: pd.DataFrame) -> pd.DataFrame:
    out = data.copy()
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = date_range
        out = out[(out["orderDate"].dt.date >= start) & (out["orderDate"].dt.date <= end)]
    if category_sel:
        out = out[out["category"].isin(category_sel)]
    if brand_sel:
        out = out[out["brand"].isin(brand_sel)]
    if country_sel:
        out = out[out["country"].isin(country_sel)]
    if retailer_sel:
        out = out[out["retailerType"].isin(retailer_sel)]
    if price_seg_sel:
        out = out[out["priceSegment"].isin(price_seg_sel)]
    if status_sel:
        out = out[out["status"].isin(status_sel)]
    if title_sel:
        out = out[out["title"].isin(title_sel)]
    return out


df = apply_filters(df_raw)

if df.empty:
    st.warning("No hay datos para la combinación de filtros seleccionada.")
    st.stop()


# ------------------------------------------------------------------
# Marcadores: total de revenue + 1 por cada categoría de status
# (antes era el gráfico de pie; ahora va como KPIs entre filtros y gráficas)
# ------------------------------------------------------------------
st.markdown('<div class="section-label">Revenue Summary</div>', unsafe_allow_html=True)

status_revenue = df.groupby("status")["revenue"].sum().sort_values(ascending=False)
total_revenue = df["revenue"].sum()

kpi_cols = st.columns(len(status_revenue) + 1)
with kpi_cols[0]:
    st.metric("Total", f"${total_revenue:,.0f}")
for col, (status, value) in zip(kpi_cols[1:], status_revenue.items()):
    with col:
        pct = (value / total_revenue * 100) if total_revenue else 0
        st.metric(str(status).title(), f"${value:,.0f}", f"{pct:.1f}% del total", delta_color="off")


# ------------------------------------------------------------------
# Fila 1: 4 gráficas de línea (tiempo, category, brand, country)
# ------------------------------------------------------------------
st.markdown('<div class="section-label">Revenue Overview</div>', unsafe_allow_html=True)
c1, c2, c3, c4 = st.columns(4)

with c1:
    st.caption("Revenue over Time")
    ts = df.groupby(df["orderDate"].dt.date)["revenue"].sum().reset_index()
    fig1 = px.line(ts, x="orderDate", y="revenue")
    fig1.update_traces(line_color=COLOR_BLACK)
    fig1.update_layout(PLOTLY_TEMPLATE["layout"], height=280, xaxis_title=None, yaxis_title="Revenue")
    st.plotly_chart(fig1, use_container_width=True)

with c2:
    st.caption("Revenue by Category")
    by_cat = df.groupby("category")["revenue"].sum().reset_index().sort_values("revenue", ascending=False)
    fig2 = px.line(by_cat, x="category", y="revenue", markers=True)
    fig2.update_traces(line_color=COLOR_SALMON, marker=dict(size=8, color=COLOR_SALMON))
    fig2.update_layout(PLOTLY_TEMPLATE["layout"], height=280, xaxis_title=None, yaxis_title="Revenue")
    st.plotly_chart(fig2, use_container_width=True)

with c3:
    st.caption("Revenue by Brand")
    by_brand = df.groupby("brand")["revenue"].sum().reset_index().sort_values("revenue", ascending=False)
    fig3 = px.line(by_brand, x="brand", y="revenue", markers=True)
    fig3.update_traces(line_color=COLOR_CYAN, marker=dict(size=8, color="#3AA9A8"))
    fig3.update_layout(PLOTLY_TEMPLATE["layout"], height=280, xaxis_title=None, yaxis_title="Revenue")
    st.plotly_chart(fig3, use_container_width=True)

with c4:
    st.caption("Revenue by Country")
    by_country = df.groupby("country")["revenue"].sum().reset_index().sort_values("revenue", ascending=False)
    fig4 = px.line(by_country, x="country", y="revenue", markers=True)
    fig4.update_traces(line_color=COLOR_GRAY_MED, marker=dict(size=8, color=COLOR_GRAY_MED))
    fig4.update_layout(PLOTLY_TEMPLATE["layout"], height=280, xaxis_title=None, yaxis_title="Revenue")
    st.plotly_chart(fig4, use_container_width=True)


# ------------------------------------------------------------------
# Fila 2: 3 tablas
# ------------------------------------------------------------------
st.markdown('<div class="section-label">Product Detail</div>', unsafe_allow_html=True)
t1, t2, t3 = st.columns(3)

STOCK_THRESHOLD = 126.25

with t1:
    st.caption(f"Products with Stock < {STOCK_THRESHOLD} (avg. by Title)")
    stock_avg = df.groupby("title")["stock"].mean().reset_index()
    stock_avg.columns = ["Product", "Stock"]
    low_stock = stock_avg[stock_avg["Stock"] < STOCK_THRESHOLD].sort_values("Stock")
    st.dataframe(
        low_stock.style.format({"Stock": "{:.1f}"}),
        use_container_width=True,
        hide_index=True,
        height=320,
    )

with t2:
    st.caption("Revenue by Product")
    rev_by_title = df.groupby("title")["revenue"].sum().reset_index()
    rev_by_title.columns = ["Product", "Revenue"]
    rev_by_title = rev_by_title.sort_values("Revenue", ascending=False)
    st.dataframe(
        rev_by_title.style.format({"Revenue": "${:,.2f}"}),
        use_container_width=True,
        hide_index=True,
        height=320,
    )

with t3:
    st.caption("Revenue & Avg. Rating by Product")
    if "rating" in df.columns:
        rev_rating = df.groupby("title").agg(
            total_revenue=("revenue", "sum"),
            avg_rating=("rating", "mean"),
        ).reset_index().sort_values("total_revenue", ascending=False)
        rev_rating.columns = ["Product", "Revenue", "Rating"]
        st.dataframe(
            rev_rating.style.format({"Revenue": "${:,.2f}", "Rating": "{:.2f}"}),
            use_container_width=True,
            hide_index=True,
            height=320,
        )
    else:
        st.info("La columna 'rating' no está en la tabla maestra.")

st.caption(
    "💡 Tip: puedes ordenar cualquier tabla haciendo clic en el encabezado de la columna."
)