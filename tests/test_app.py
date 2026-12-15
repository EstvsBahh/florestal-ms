import json
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
MUNICIPIOS = {5002704: "Campo Grande", 5008305: "Três Lagoas", 5003207: "Corumbá"}


@pytest.fixture
def dados(tmp_path, monkeypatch):
    linhas = []
    for cod, nome in MUNICIPIOS.items():
        for ano in range(2019, 2024):
            for produto, unidade in [("Lenha", "Metros cúbicos"), ("Carvão vegetal", "Toneladas")]:
                linhas.append(
                    {
                        "cod_municipio": cod, "municipio": nome, "ano": ano, "produto": produto,
                        "quantidade": (cod % 1000) * (ano - 2018), "unidade": unidade,
                        "valor_mil_reais": (cod % 100) * (ano - 2018),
                    }
                )
    csv = tmp_path / "silvicultura_ms.csv"
    pd.DataFrame(linhas).to_csv(csv, index=False)

    quadrado = lambda x: {"type": "Polygon", "coordinates": [[[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]]}  # noqa: E731
    geo = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"codarea": str(c)}, "geometry": quadrado(i)}
            for i, c in enumerate(MUNICIPIOS)
        ],
    }
    arquivo_geo = tmp_path / "municipios_ms.geojson"
    arquivo_geo.write_text(json.dumps(geo))

    monkeypatch.setenv("FLORESTAL_DADOS", str(csv))
    monkeypatch.setenv("FLORESTAL_GEO", str(arquivo_geo))
    return csv


def test_app_renderiza_sem_erros_com_mapa(dados):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert len(at.metric) == 4
    assert at.metric[1].value == "3"  # três municípios produtores


def test_app_muda_filtros_sem_erros(dados):
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.selectbox[0].select("Lenha").run()
    at.sidebar.radio[0].set_value("Valor da produção").run()
    assert not at.exception


def test_app_sem_mapa_continua_funcionando(dados, monkeypatch, tmp_path):
    monkeypatch.setenv("FLORESTAL_GEO", str(tmp_path / "nao_existe.geojson"))
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception


def test_app_sem_dados_mostra_instrucao(monkeypatch, tmp_path):
    monkeypatch.setenv("FLORESTAL_DADOS", str(tmp_path / "nao_existe.csv"))
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert len(at.error) == 1
