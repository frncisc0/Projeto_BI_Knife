# ADR-011: Configuração validada na inicialização (pydantic-settings)

**Status:** Aceita · **Situação:** Implementada (v3.1.0)

## Contexto
As variáveis `BI_*` eram lidas na importação do módulo, sem validação: um valor inválido derrubava o app com erro genérico, e os testes não conseguiam mudar um limite sem reimportar.

## Decisão
`app/core/config.py` usa pydantic-settings: tipos e faixas validados na inicialização, constantes (versão, extensões) fora do alcance de variáveis de ambiente, e `get_settings()` como ponto único de acesso.

## Alternativas descartadas
Manter `os.getenv` em atributos de classe; arquivo `.env`.

## Consequências
Erro de configuração aparece ao iniciar, nomeando a variável. Nova dependência: `pydantic-settings`.
