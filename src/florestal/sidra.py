"""Acesso à API SIDRA do IBGE: tabela 291 (silvicultura) para os municípios de MS.

Tabela 291: quantidade produzida e valor da produção na silvicultura,
por tipo de produto. Pesquisa PEVS (Produção da Extração Vegetal e da Silvicultura).
"""
import re
import time

import pandas as pd
import requests

BASE = "https://apisidra.ibge.gov.br/values"
API_AGREGADOS = "https://servicodados.ibge.gov.br/api/v3/agregados"
API_MALHAS = "https://servicodados.ibge.gov.br/api/v3/malhas/estados"

TABELA = 291
UF_MS = "50"
VAR_QUANTIDADE = "142"
VAR_VALOR = "143"

# Grupos de produtos sem sobreposição (3457 é a soma de 3458 e 3459, então fica de fora).
PRODUTOS = {
    "3455": "Carvão vegetal",
    "3456": "Lenha",
    "3458": "Madeira em tora para papel e celulose",
    "3459": "Madeira em tora para outras finalidades",
    "3460": "Outros produtos",
}

CHAVES = ["cod_municipio", "municipio", "ano", "produto"]


def montar_url(anos: list[int]) -> str:
    periodos = ",".join(str(a) for a in anos)
    return (
        f"{BASE}/t/{TABELA}/n6/in%20n3%20{UF_MS}"
        f"/v/{VAR_QUANTIDADE},{VAR_VALOR}/p/{periodos}/c194/{','.join(PRODUTOS)}"
    )


def _numero(texto: str) -> float:
    """'-' é zero na convenção do IBGE; '..', '...' e 'X' são dados indisponíveis ou omitidos."""
    if texto == "-":
        return 0.0
    try:
        return float(texto)
    except (TypeError, ValueError):
        return float("nan")


def _coluna(cabecalho: dict, rotulo: str) -> str:
    """Acha a coluna de código (D1C, D2C...) pelo rótulo do cabeçalho, já que a ordem pode variar."""
    for chave, texto in cabecalho.items():
        if re.fullmatch(r"D\d+C", chave) and texto.startswith(rotulo):
            return chave
    raise ValueError(f"Dimensão '{rotulo}' não encontrada na resposta do SIDRA")


def parse_resposta(dados: list[dict]) -> pd.DataFrame:
    """Converte a resposta JSON do SIDRA (primeira linha é o cabeçalho) em formato longo."""
    if len(dados) < 2:
        return pd.DataFrame(columns=["cod_municipio", "municipio", "ano", "cod_produto", "variavel", "unidade", "valor"])
    cab, linhas = dados[0], pd.DataFrame(dados[1:])
    mun, var, ano, prod = (
        _coluna(cab, "Município"),
        _coluna(cab, "Variável"),
        _coluna(cab, "Ano"),
        _coluna(cab, "Tipo de produto"),
    )
    return pd.DataFrame(
        {
            "cod_municipio": linhas[mun].astype(int),
            "municipio": linhas[mun[:-1] + "N"].str.replace(r"\s*-\s*MS$", "", regex=True),
            "ano": linhas[ano].astype(int),
            "cod_produto": linhas[prod].astype(str),
            "variavel": linhas[var].astype(str),
            "unidade": linhas["MN"],
            "valor": linhas["V"].map(_numero),
        }
    )


def organizar(longo: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por município, ano e produto, com quantidade e valor lado a lado."""
    longo = longo.assign(produto=longo["cod_produto"].map(PRODUTOS))
    qtd = longo[longo["variavel"] == VAR_QUANTIDADE].rename(columns={"valor": "quantidade"})
    val = longo[longo["variavel"] == VAR_VALOR].rename(columns={"valor": "valor_mil_reais"})
    df = qtd[CHAVES + ["quantidade", "unidade"]].merge(
        val[CHAVES + ["valor_mil_reais"]], on=CHAVES, how="outer"
    )
    df["unidade"] = df.groupby("produto")["unidade"].transform(lambda s: s.ffill().bfill())
    return df.sort_values(["ano", "produto", "municipio"]).reset_index(drop=True)


CABECALHOS = {"User-Agent": "florestal-ms/1.0 (https://github.com/EstvsBahh/florestal-ms)"}


def _get(url: str, tentativas: int = 3, **kwargs):
    for i in range(tentativas):
        try:
            r = requests.get(url, timeout=90, headers=CABECALHOS, **kwargs)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if i == tentativas - 1:
                raise
            time.sleep(2 * (i + 1))


def anos_disponiveis() -> list[int]:
    periodos = _get(f"{API_AGREGADOS}/{TABELA}/periodos").json()
    return sorted(int(p["id"]) for p in periodos)


def buscar(anos: list[int]) -> pd.DataFrame:
    return parse_resposta(_get(montar_url(anos)).json())


def buscar_malha_ms() -> dict:
    """GeoJSON dos municípios de MS (campo properties.codarea = código IBGE do município)."""
    r = _get(
        f"{API_MALHAS}/{UF_MS}",
        params={"formato": "application/vnd.geo+json", "qualidade": "minima", "intrarregiao": "municipio"},
    )
    return r.json()
