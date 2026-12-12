# ADR-001: Corrigir antes de construir

**Status:** Aceita · **Situação:** Implementada (v3.0.1 a v3.0.3)

## Contexto
A auditoria técnica (doc 01) encontrou defeitos que tornavam o diagnóstico falso: datas ISO com dia e mês trocados, códigos tratados como número, milhar brasileiro lido errado, dados sensíveis expostos e amostragem enviesada. O produto vende confiança no diagnóstico.

## Decisão
Corrigir os defeitos D1 a D7, cada um com um teste que falha antes da correção, antes de qualquer funcionalidade nova.

## Alternativas descartadas
Começar pelas funcionalidades novas (limpeza, script M) e corrigir depois.

## Consequências
Funcionalidade nova construída sobre resultado errado multiplica o erro. Cada correção virou teste de regressão em `tests/unit/test_v301_regressions.py`, e o conjunto-ouro (`tests/golden`) passou a servir de oráculo.
