# ADR-013: Sempre perguntar se a primeira linha de um CSV é cabeçalho

**Status:** Aceita · **Situação:** Implementada (v3.1.0)

## Contexto
Um cabeçalho detectado errado renomeia todas as colunas sem aviso (dados viram nomes, ou nomes viram dados). A detecção automática pergunta só quando tem dúvida, e o plano era perguntar cada vez menos (BK-025).

## Decisão
Decisão do dono do produto: a interface pergunta em todo CSV. Com detecção confiante, o diálogo mostra as colunas encontradas para confirmar. XLSX não é perguntado: o cabeçalho é detectado por aba e pode estar abaixo de um título. Escolher o cabeçalho nas opções de importação dispensa a pergunta.

## Alternativas descartadas
Perguntar só nos casos ambíguos (comportamento anterior); melhorar a detecção para nunca perguntar.

## Consequências
Um clique a mais por CSV. Melhorar a detecção (BK-025) continua útil, porque melhora o que o diálogo apresenta como detectado, mas deixa de eliminar a pergunta. Lógica em `frontend/js/header_choice.js`.
