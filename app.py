"""Dashboard da silvicultura em Mato Grosso do Sul (IBGE/PEVS)."""
import json
import math
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DADOS = Path(os.getenv("FLORESTAL_DADOS", "data/processed/silvicultura_ms.csv"))
GEO = Path(os.getenv("FLORESTAL_GEO", "data/processed/municipios_ms.geojson"))
MAP_STYLE = os.getenv("FLORESTAL_MAP_STYLE", "carto-positron")  # "white-bg" funciona sem internet

st.set_page_config(page_title="Silvicultura em MS", page_icon="🌲", layout="wide")


@st.cache_data
def carregar(caminho: str) -> pd.DataFrame:
    return pd.read_csv(caminho)


@st.cache_data
def carregar_geo(caminho: str) -> dict:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def limites(geo: dict) -> tuple[float, float, float, float]:
    """Menor e maior longitude e latitude de um GeoJSON."""
    xs, ys = [], []

    def percorrer(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0])
            ys.append(c[1])
        else:
            for item in c:
                percorrer(item)

    for f in geo["features"]:
        percorrer(f["geometry"]["coordinates"])
    return min(xs), max(xs), min(ys), max(ys)


def fmt(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".")


st.title("🌲 Silvicultura em Mato Grosso do Sul")
st.caption(
    "Fonte: IBGE, Produção da Extração Vegetal e da Silvicultura (PEVS), tabela 291 do SIDRA. "
    "Dados anuais por município."
)

if not DADOS.exists():
    st.error(f"Arquivo de dados não encontrado: {DADOS}")
    st.code("python -m florestal.coleta", language="bash")
    st.stop()

df = carregar(str(DADOS))

# ---------- filtros ----------
produto = st.sidebar.selectbox("Produto", sorted(df["produto"].unique()))
indicador = st.sidebar.radio("Indicador", ["Quantidade produzida", "Valor da produção"])
anos = sorted(df["ano"].unique())
ano = st.sidebar.select_slider("Ano", options=anos, value=anos[-1])

dp = df[df["produto"] == produto]
if indicador == "Quantidade produzida":
    col = "quantidade"
    unidade = dp["unidade"].dropna().iloc[0] if dp["unidade"].notna().any() else ""
else:
    col, unidade = "valor_mil_reais", "Mil Reais"

st.subheader(f"{produto} · {indicador.lower()} ({unidade})")

serie = dp.groupby("ano", as_index=False)[col].sum(min_count=1)  # ano sem nenhum dado vira vazio, não zero
do_ano = dp[dp["ano"] == ano].dropna(subset=[col])
total = float(do_ano[col].sum())

tab_geral, tab_mun, tab_dados = st.tabs(["Visão geral", "Municípios", "Dados"])

# ---------- visão geral ----------
with tab_geral:
    anterior = serie.loc[serie["ano"] == ano - 1, col]
    ant = float(anterior.iloc[0]) if len(anterior) else None
    var_pct = (total / ant - 1) * 100 if ant and pd.notna(ant) else None
    produtores = int((do_ano[col] > 0).sum())
    lider = do_ano.sort_values(col, ascending=False).head(1)

    c1, c2, c3, c4 = st.columns([1, 1, 1.8, 1])
    c1.metric(f"Total em {ano}", fmt(total), f"{var_pct:+.1f}% vs {ano - 1}" if var_pct is not None else None)
    c2.metric("Municípios produtores", produtores)
    if len(lider) and total > 0:
        c3.metric("Maior município", lider["municipio"].iloc[0])
        c4.metric("Participação do líder", f"{100 * lider[col].iloc[0] / total:.1f}%")

    g1, g2 = st.columns(2)
    with g1:
        fig = px.area(serie, x="ano", y=col, title="Evolução no estado", labels={col: unidade, "ano": ""})
        fig.update_traces(line_color="#1b6b3a", fillcolor="rgba(27,107,58,0.25)")
        st.plotly_chart(fig, use_container_width=True)
    with g2:
        top = do_ano.sort_values(col, ascending=False).head(10).sort_values(col)
        fig = px.bar(
            top, x=col, y="municipio", orientation="h", title=f"Top 10 municípios em {ano}",
            labels={col: unidade, "municipio": ""},
        )
        fig.update_traces(marker_color="#1b6b3a")
        st.plotly_chart(fig, use_container_width=True)

# ---------- municípios ----------
with tab_mun:
    if GEO.exists():
        try:
            geo = carregar_geo(str(GEO))
            x0, x1, y0, y1 = limites(geo)
            zoom = max(1.0, min(9.0, math.log2(360 / max(x1 - x0, y1 - y0)) - 0.2))
            mapa = do_ano.assign(cod=do_ano["cod_municipio"].astype(str))
            fig = px.choropleth_map(
                mapa, geojson=geo, locations="cod", featureidkey="properties.codarea",
                color=col, hover_name="municipio", color_continuous_scale="Greens",
                labels={col: unidade}, title=f"Mapa por município em {ano}",
                center={"lon": (x0 + x1) / 2, "lat": (y0 + y1) / 2}, zoom=zoom,
                opacity=0.8, map_style=MAP_STYLE, height=560,
            )
            fig.update_layout(margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(fig, use_container_width=True)
        except Exception as erro:
            st.info(f"Não foi possível desenhar o mapa: {erro}")
    else:
        st.info("Mapa indisponível: rode a coleta para baixar a malha municipal.")

    padrao = do_ano.sort_values(col, ascending=False)["municipio"].head(3).tolist()
    escolhidos = st.multiselect("Comparar municípios", sorted(dp["municipio"].unique()), default=padrao)
    if escolhidos:
        comp = dp[dp["municipio"].isin(escolhidos)]
        fig = px.line(
            comp, x="ano", y=col, color="municipio", markers=True,
            title="Evolução por município", labels={col: unidade, "ano": ""},
        )
        st.plotly_chart(fig, use_container_width=True)

# ---------- dados ----------
with tab_dados:
    tabela = dp[dp["ano"] == ano].sort_values(col, ascending=False)
    st.dataframe(tabela, use_container_width=True, hide_index=True)
    st.download_button(
        "Baixar todos os dados (CSV)", df.to_csv(index=False).encode("utf-8"),
        file_name="silvicultura_ms.csv", mime="text/csv",
    )
    st.markdown(
        "**Notas.** Valores `-` na fonte (zero) foram mantidos como 0; dados indisponíveis ou omitidos pelo "
        "IBGE ficam vazios. A unidade da quantidade varia por produto (toneladas ou metros cúbicos), por isso "
        "o painel mostra um produto por vez."
    )
