# ADR-004: DuckDB como engine de perfil e transformação

**Status:** Aceita · **Situação:** Planejada (v3.3.0)

## Contexto
O pandas perfila uma amostra porque o arquivo inteiro precisa caber na memória. Um CSV de 1 milhão de linhas é amostrado.

## Decisão
Adotar DuckDB (out-of-core, SQL, sem servidor, wheel para Windows) atrás de uma interface `DataEngine`, mantendo o pandas nas heurísticas atuais durante a transição. Os dois rodam em paralelo no conjunto-ouro até a troca.

## Alternativas descartadas
Polars (2ª opção: muito rápido, mas tradução operação → SQL menos direta); pandas com pyarrow; manter só o pandas.

## Consequências
Perfil de 100% das linhas; meta de 1 milhão de linhas em menos de 20 s. Uma dependência nova.
