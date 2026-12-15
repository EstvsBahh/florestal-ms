# Silvicultura em Mato Grosso do Sul: dashboard com dados abertos do IBGE

Dashboard interativo sobre a produção da silvicultura (carvão vegetal, lenha, madeira em tora e outros produtos) nos municípios de Mato Grosso do Sul. Os dados vêm da pesquisa **PEVS** do IBGE, coletados automaticamente pela API SIDRA.

MS é um dos principais polos de celulose do país, e este painel ajuda a entender onde a produção está concentrada e como ela evoluiu.

## O que o painel mostra

- **Visão geral:** total do estado no ano escolhido, variação sobre o ano anterior, número de municípios produtores, município líder e sua participação, evolução histórica e ranking dos 10 maiores.
- **Municípios:** mapa coroplético por município e comparação da evolução entre municípios escolhidos.
- **Dados:** tabela do ano selecionado e download do CSV completo.

Filtros: produto, indicador (quantidade produzida ou valor da produção) e ano.

## Fonte dos dados

| Item | Detalhe |
|---|---|
| Pesquisa | PEVS, Produção da Extração Vegetal e da Silvicultura (IBGE) |
| Tabela SIDRA | 291, quantidade produzida e valor da produção na silvicultura, por tipo de produto |
| Nível | Município (todos os de MS) |
| Periodicidade | Anual |
| Malha municipal | API de malhas do IBGE |

Produtos considerados: carvão vegetal, lenha, madeira em tora para papel e celulose, madeira em tora para outras finalidades e outros produtos. A madeira em tora total foi deixada de fora de propósito, porque é a soma de duas categorias já incluídas e duplicaria os números.

## Como rodar

Requer Python 3.10 ou superior.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m florestal.coleta       # baixa os dados do IBGE para data/processed/
streamlit run app.py             # abre o painel
pytest                           # roda os testes
```

A coleta aceita `--inicio 2010` para escolher o primeiro ano e `--saida` para mudar a pasta.

No GitHub, a coleta também roda sozinha: aba **Actions > atualizar-dados > Run workflow**. Ela baixa os dados, confere o resultado e salva os arquivos no repositório.

Os arquivos em `data/processed/` podem ser versionados, o que permite publicar o painel (por exemplo, no Streamlit Community Cloud) sem depender da API do IBGE em tempo de execução.

## Como funciona

```
API SIDRA (IBGE)  ->  coleta.py  ->  data/processed/silvicultura_ms.csv  ->  app.py (Streamlit)
API de malhas     ->            ->  data/processed/municipios_ms.geojson ->
```

```
src/florestal/
  sidra.py     # montagem da consulta, leitura da resposta e organização dos dados
  coleta.py    # baixa por blocos de 10 anos e grava os arquivos
app.py         # dashboard
tests/         # testes da leitura do SIDRA e do painel
```

## Detalhes que fazem diferença

- **Leitura robusta da API.** O SIDRA devolve uma lista cuja primeira linha é o cabeçalho. O código localiza as colunas pelo rótulo (município, variável, ano, produto) em vez de depender da posição.
- **Valores especiais do IBGE.** O símbolo `-` significa zero e `..`, `...` e `X` significam dado indisponível ou omitido. Cada caso é tratado de forma diferente, em vez de virar tudo zero ou tudo vazio.
- **Unidades diferentes.** A quantidade vem em toneladas ou metros cúbicos conforme o produto. Por isso o painel mostra um produto por vez e exibe a unidade em cada gráfico.
- **Anos disponíveis automáticos.** A coleta consulta quais anos a tabela tem, então continua funcionando quando o IBGE publica um ano novo.
- **O mapa é opcional.** Sem a malha municipal, o resto do painel funciona normalmente.

## Testes

Os testes cobrem a leitura da resposta do SIDRA (incluindo valores especiais e ordem diferente de colunas) e a renderização do painel com e sem mapa, com e sem dados, e ao trocar os filtros.

## Próximos passos

- Incluir a área plantada (outra tabela do IBGE) e calcular produtividade.
- Cruzar com dados de focos de queimadas do INPE.
- Publicar o painel online e colocar o link aqui.
