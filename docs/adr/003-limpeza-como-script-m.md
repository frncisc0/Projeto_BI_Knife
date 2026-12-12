# ADR-003: Limpeza = correções sugeridas que viram script M e arquivo limpo

**Status:** Aceita · **Situação:** Planejada (v4.0.0)

## Contexto
O analista de BI vive no Power BI. Um editor de transformação completo competiria com o Power Query e não caberia no prazo de um desenvolvedor.

## Decisão
Cada correção aceita pelo usuário vira uma operação declarativa de um pipeline que gera, ao mesmo tempo, o dado corrigido, o script Power Query M equivalente e um log. O arquivo original nunca é alterado.

## Alternativas descartadas
Editor de transformação completo (módulo M5 do PRD).

## Consequências
Exige equivalência verificada entre o resultado local e o do Power BI para cada operação. Mantém o produto como complemento do Power Query.
