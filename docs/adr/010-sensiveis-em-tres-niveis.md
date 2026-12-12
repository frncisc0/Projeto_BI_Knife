# ADR-010: Política de dados sensíveis em 3 níveis, com ajuste do usuário

**Status:** Aceita · **Situação:** Parcial: lista de sensíveis ampliada (v3.0.1); níveis e ajuste na v3.2.0

## Contexto
O SECURITY.md prometia proteger salário, nome e dados bancários, mas a lista era curta. A LGPD exige tratamento proporcional.

## Decisão
Classificar colunas em três níveis de sensibilidade, com estatísticas suprimidas conforme o nível, e permitir que o usuário corrija a classificação.

## Alternativas descartadas
Manter a lista curta original.

## Consequências
Cada categoria precisa de teste. A heurística por nome continua sendo a base; o ajuste do usuário cobre os erros dela.
