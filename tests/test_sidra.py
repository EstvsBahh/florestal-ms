import math

import pandas as pd

from florestal import sidra

CAB = {
    "NC": "Nível Territorial (Código)", "NN": "Nível Territorial",
    "MC": "Unidade de Medida (Código)", "MN": "Unidade de Medida", "V": "Valor",
    "D1C": "Município (Código)", "D1N": "Município",
    "D2C": "Variável (Código)", "D2N": "Variável",
    "D3C": "Ano (Código)", "D3N": "Ano",
    "D4C": "Tipo de produto da silvicultura (Código)", "D4N": "Tipo de produto da silvicultura",
}


def linha(mun_cod, mun_nome, var, unidade, ano, prod, valor):
    return {
        "NC": "6", "NN": "Município", "MC": "0", "MN": unidade, "V": valor,
        "D1C": mun_cod, "D1N": mun_nome, "D2C": var, "D2N": "x",
        "D3C": str(ano), "D3N": str(ano), "D4C": prod, "D4N": "x",
    }


RESPOSTA = [
    CAB,
    linha("5002704", "Campo Grande - MS", "142", "Metros cúbicos", 2023, "3458", "1500"),
    linha("5002704", "Campo Grande - MS", "143", "Mil Reais", 2023, "3458", "900"),
    linha("5008305", "Três Lagoas - MS", "142", "Metros cúbicos", 2023, "3458", "-"),
    linha("5008305", "Três Lagoas - MS", "143", "Mil Reais", 2023, "3458", "X"),
]


def test_montar_url_tem_tabela_municipios_e_periodos():
    url = sidra.montar_url([2022, 2023])
    assert "/t/291/" in url
    assert "n6/in%20n3%2050" in url
    assert "/p/2022,2023/" in url
    assert "3457" not in url  # grupo agregado fica de fora para não duplicar


def test_parse_converte_tipos_e_limpa_nome():
    longo = sidra.parse_resposta(RESPOSTA)
    assert len(longo) == 4
    assert set(longo["municipio"]) == {"Campo Grande", "Três Lagoas"}
    assert longo["ano"].tolist() == [2023] * 4
    assert longo["cod_municipio"].iloc[0] == 5002704


def test_parse_trata_valores_especiais_do_ibge():
    longo = sidra.parse_resposta(RESPOSTA).set_index(["cod_municipio", "variavel"])["valor"]
    assert longo[(5008305, "142")] == 0.0  # "-" é zero
    assert math.isnan(longo[(5008305, "143")])  # "X" é omitido


def test_parse_acha_colunas_pelo_rotulo_mesmo_com_ordem_diferente():
    cab = {
        **CAB,
        "D1C": "Ano (Código)", "D1N": "Ano",
        "D3C": "Município (Código)", "D3N": "Município",
    }
    resposta = [cab] + [
        {**r, "D1C": r["D3C"], "D1N": r["D3N"], "D3C": r["D1C"], "D3N": r["D1N"]} for r in RESPOSTA[1:]
    ]
    longo = sidra.parse_resposta(resposta)
    assert longo["ano"].iloc[0] == 2023
    assert longo["cod_municipio"].iloc[0] == 5002704


def test_resposta_vazia_gera_tabela_vazia():
    assert sidra.parse_resposta([CAB]).empty


def test_organizar_junta_quantidade_e_valor():
    df = sidra.organizar(sidra.parse_resposta(RESPOSTA))
    assert len(df) == 2
    cg = df[df["municipio"] == "Campo Grande"].iloc[0]
    assert cg["produto"] == "Madeira em tora para papel e celulose"
    assert cg["quantidade"] == 1500 and cg["valor_mil_reais"] == 900
    assert cg["unidade"] == "Metros cúbicos"
    assert isinstance(df, pd.DataFrame)
