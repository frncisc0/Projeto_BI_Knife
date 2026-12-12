# Registros de decisão de arquitetura (ADR)

Cada arquivo registra uma decisão: o contexto, o que foi decidido, as alternativas descartadas e as consequências. Uma decisão só muda por um novo ADR que a substitui; o antigo fica, marcado como substituído.

A tabela resumida está em [`docs/03_ARQUITETURA.md`](../03_ARQUITETURA.md) (seção 4) e no [MASTER PLAN](../../BI_KNIFE_MASTER_PLAN.md) (seção 3).

| ADR | Decisão | Situação |
|---|---|---|
| [001](001-corrigir-antes-de-construir.md) | Corrigir antes de construir | Implementada (v3.0.1 a v3.0.3) |
| [002](002-reorganizar-incrementalmente.md) | Reorganizar incrementalmente, sem reescrever | Em andamento (v3.1.0) |
| [003](003-limpeza-como-script-m.md) | Limpeza = correções sugeridas que viram script M e arquivo limpo | Planejada (v4.0.0) |
| [004](004-duckdb-como-engine.md) | DuckDB como engine de perfil e transformação | Planejada (v3.3.0) |
| [005](005-ui-web-local-empacotada.md) | UI web local empacotada com PyInstaller e pywebview | Planejada (v4.3.0) |
| [006](006-previa-mascarada.md) | Prévia de dados só na tela, opt-in e mascarada | Planejada (v3.3.0) |
| [007](007-sem-ia-no-mvp.md) | Sem IA no MVP | Implementada (`NoAIProvider`) |
| [008](008-gerar-m-e-dax.md) | Gerar Power Query M e DAX por templates, não .pbix | Planejada (v4.0.0 e v4.1.0) |
| [009](009-api-local-protegida.md) | API local protegida: 127.0.0.1, verificação de Host, porta aleatória e token | Parcial: bind local e verificação de Host feitos (v3.0.1); porta aleatória e token na v4.3.0 |
| [010](010-sensiveis-em-tres-niveis.md) | Política de dados sensíveis em 3 níveis, com ajuste do usuário | Parcial: lista de sensíveis ampliada (v3.0.1); níveis e ajuste na v3.2.0 |
| [011](011-configuracao-validada.md) | Configuração validada na inicialização (pydantic-settings) | Implementada (v3.1.0) |
| [012](012-logs-locais-com-filtro.md) | Logs em arquivo local com filtro de privacidade | Implementada (v3.1.0) |
| [013](013-sempre-perguntar-cabecalho-csv.md) | Sempre perguntar se a primeira linha de um CSV é cabeçalho | Implementada (v3.1.0) |

## Modelo para um novo ADR

```markdown
# ADR-NNN: Título curto

**Status:** Proposta | Aceita | Substituída por ADR-NNN · **Situação:** Planejada | Parcial | Implementada

## Contexto
## Decisão
## Alternativas descartadas
## Consequências
```
