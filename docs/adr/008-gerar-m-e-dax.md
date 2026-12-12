# ADR-008: Gerar Power Query M e DAX por templates, não .pbix

**Status:** Aceita · **Situação:** Planejada (v4.0.0 e v4.1.0)

## Contexto
O formato PBIX/PBIT é fechado e muda a cada versão do Power BI.

## Decisão
Gerar texto: script Power Query M e medidas DAX a partir de templates, para o usuário colar no Power BI.

## Alternativas descartadas
Escrever `.pbix` ou `.pbit`.

## Consequências
Saída estável, auditável e versionável. Cada template precisa de validação manual registrada no Power BI.
