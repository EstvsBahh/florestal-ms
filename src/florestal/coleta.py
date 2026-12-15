"""Baixa os dados do IBGE e grava os arquivos que o dashboard lê.

Uso:
    python -m florestal.coleta
    python -m florestal.coleta --inicio 2010 --saida data/processed
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from florestal import sidra


def coletar(inicio: int, saida: Path) -> pd.DataFrame:
    saida.mkdir(parents=True, exist_ok=True)

    anos = [a for a in sidra.anos_disponiveis() if a >= inicio]
    print(f"Anos disponíveis a partir de {inicio}: {anos[0]} a {anos[-1]}")

    # Blocos de 10 anos para ficar abaixo do limite de valores por consulta da API.
    partes = []
    for i in range(0, len(anos), 10):
        bloco = anos[i : i + 10]
        print(f"Consultando {bloco[0]}-{bloco[-1]}...")
        partes.append(sidra.buscar(bloco))
    df = sidra.organizar(pd.concat(partes, ignore_index=True))

    destino = saida / "silvicultura_ms.csv"
    df.to_csv(destino, index=False)
    print(f"{len(df)} linhas gravadas em {destino}")

    try:
        malha = sidra.buscar_malha_ms()
        (saida / "municipios_ms.geojson").write_text(json.dumps(malha), encoding="utf-8")
        print("Malha municipal gravada")
    except Exception as erro:  # o mapa é opcional; o resto do dashboard funciona sem ele
        print(f"Aviso: não foi possível baixar a malha municipal ({erro})")
    return df


def main() -> None:
    p = argparse.ArgumentParser(description="Coleta da silvicultura de MS (IBGE/PEVS)")
    p.add_argument("--inicio", type=int, default=2000, help="Primeiro ano (padrão 2000)")
    p.add_argument("--saida", type=Path, default=Path("data/processed"), help="Pasta de saída")
    a = p.parse_args()
    coletar(a.inicio, a.saida)


if __name__ == "__main__":
    main()
