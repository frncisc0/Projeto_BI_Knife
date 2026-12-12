# ADR-006: Prévia de dados só na tela, opt-in e mascarada

**Status:** Aceita · **Situação:** Planejada (v3.3.0)

## Contexto
Corrigir dados sem vê-los é inviável, mas o relatório sem valores de células é um diferencial de privacidade.

## Decisão
Prévia local, só na tela, ativada pelo usuário, com colunas sensíveis mascaradas (`•••`). Nunca entra em relatório exportado (JSON, HTML, PDF, Markdown).

## Alternativas descartadas
Manter "nenhuma célula visível"; prévia livre sem máscara.

## Consequências
O teste canário de relatórios continua valendo; a prévia precisa de seu próprio teste de máscara.
