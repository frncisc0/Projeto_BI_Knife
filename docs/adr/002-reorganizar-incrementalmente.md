# ADR-002: Reorganizar incrementalmente, sem reescrever

**Status:** Aceita · **Situação:** Em andamento (v3.1.0)

## Contexto
O código tinha ~7.800 linhas, 131 testes e heurísticas maduras, mas uma função central de ~300 linhas e lógica duplicada.

## Decisão
Refatorar em passos pequenos, protegidos por testes de caracterização (snapshot do relatório completo de cada arquivo do conjunto-ouro). Critério da v3.1.0: nenhuma função acima de 80 linhas e JSON de saída idêntico.

## Alternativas descartadas
Reescrita total.

## Consequências
Os snapshots em `tests/characterization` precisam continuar idênticos a cada refatoração; uma mudança de comportamento exige atualizar o snapshot de propósito (`BI_UPDATE_SNAPSHOTS=1`) e revisar o diff no PR.
