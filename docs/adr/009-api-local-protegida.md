# ADR-009: API local protegida: 127.0.0.1, verificação de Host, porta aleatória e token

**Status:** Aceita · **Situação:** Parcial: bind local e verificação de Host feitos (v3.0.1); porta aleatória e token na v4.3.0

## Contexto
Qualquer página aberta no navegador pode tentar chamar `http://127.0.0.1:8000` (CSRF, DNS rebinding).

## Decisão
Servir só em `127.0.0.1`; aceitar só cabeçalhos Host locais (`TrustedHostMiddleware`, `BI_ALLOWED_HOSTS`); no executável, usar porta aleatória e um token de sessão na URL.

## Alternativas descartadas
Sem proteção (como era até a v3.0.0).

## Consequências
A verificação de Host já impede o DNS rebinding. Porta aleatória e token dependem do launcher (ADR-005).
