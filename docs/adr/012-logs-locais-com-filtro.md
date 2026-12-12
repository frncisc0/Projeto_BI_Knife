# ADR-012: Logs em arquivo local com filtro de privacidade

**Status:** Aceita · **Situação:** Implementada (v3.1.0)

## Contexto
Sem log em arquivo não há como diagnosticar um problema relatado por um usuário. Mas mensagens de exceção do pandas citam valores de células.

## Decisão
Log rotativo em `%LOCALAPPDATA%\BIKnife\logs` (3 × 1 MB). Um `PrivacyFilter` em todos os handlers, inclusive os do uvicorn, mantém só o tipo da exceção nos rastreamentos e substitui e-mails, CPF, CNPJ, telefones e caminhos. O código da aplicação continua registrando só tipos de erro; o filtro é a segunda camada.

## Alternativas descartadas
Log só no console; log sem filtro.

## Consequências
Teste canário em `tests/security/test_log_privacy.py`. `BI_LOG_TO_FILE=false` desliga a gravação.
