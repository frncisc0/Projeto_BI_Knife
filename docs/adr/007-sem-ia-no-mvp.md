# ADR-007: Sem IA no MVP

**Status:** Aceita · **Situação:** Implementada (`NoAIProvider`)

## Contexto
Tipos, qualidade, anomalias e relacionamentos se resolvem com regras e estatística. A premissa do produto é que nada sai do computador.

## Decisão
Nenhum modelo de IA no MVP. `app/ai/provider.py` mantém um `NoAIProvider`. IA local (Ollama) fica como opção futura, opt-in, só para redigir explicações. Para quem quer IA, o botão Exportar Markdown gera um dossiê só com a estrutura (sem valores) para o próprio usuário colar onde quiser.

## Alternativas descartadas
LLM em nuvem; IA para tipagem e anomalias.

## Consequências
Resultados determinísticos e explicáveis; nenhuma chamada de rede.
