# Changelog

## Não lançado

Correções de confiabilidade encontradas ao analisar os arquivos públicos DATATRAN da PRF (2021-2025). Testes em `tests/unit/test_datatran_regressions.py`.

### Corrigido
- **Horário sem data não ganha mais uma data inventada.** Uma coluna como `horario` (`08:30:00`) era lida como data/hora do dia da análise (por exemplo, 12/12/2026). Agora é do tipo `hora`, tratada como atributo de agrupamento, e o motivo do tipo indica usar o tipo Hora no Power BI.
- **Linhas repetidas são contadas no arquivo inteiro**, não só na amostra. Num CSV de 65 mil linhas com 30 colunas, só 8.333 linhas são perfiladas, e a amostra encontrava cerca de 1 em 70 pares repetidos (1 de 50 no teste). A contagem agora é feita durante a leitura de todas as linhas (CSV e Excel), com custo de tempo desprezível, e a unicidade da nota usa o total de linhas.
- **Números de um CSV têm a mesma confiança que números de uma planilha.** Como o CSV é lido como texto (para preservar zeros à esquerda), toda medida de CSV ficava com confiança baixa, e por isso nenhuma página de dashboard era recomendada. Números limpos agora têm confiança média.
- **Latitude e longitude não são mais medidas** (somá-las não responde nenhuma pergunta), e `br`/`rodovia` passam a ser dimensões.

### Adicionado
- **Medida "Quantidade de registros"** (COUNTROWS) em tabelas com dimensões ou datas, para perguntas como "quantos acidentes por UF, por dia da semana, por mês".
- **A nota de qualidade diz o que mede**: é estrutural (preenchimento, tipos, validade, repetições); regras de negócio entre colunas, como uma parte maior que o total, não são verificadas.

## 3.1.0 — 2026-12-12 (Fundação)

Versão de engenharia: o diagnóstico continua o mesmo, mas o código ficou mais fácil e seguro de mudar, e a ferramenta ficou mais fácil de instalar.

### Adicionado
- **`Iniciar BI Knife.bat`**: dois cliques para usar no Windows, sem terminal. Na primeira vez, encontra o Python 3.11+ instalado, cria o ambiente em `.venv` e instala as dependências do lockfile com verificação de hash; depois, inicia o servidor só em `127.0.0.1` e abre o navegador quando ele responde. Se o BI Knife já estiver aberto, só abre o navegador. Reinstala as dependências sozinho quando o lockfile muda. Sem Python, explica como instalar e abre o site oficial. `BI_KNIFE_PORT` troca a porta. A CI roda o arquivo de verdade no Windows a cada pull request.
- **Exportar Markdown** (botão na tela de resultados e `POST /api/report-markdown`): um dossiê da estrutura dos dados pronto para colar em uma IA (ChatGPT, Claude, Gemini, Copilot) e pedir ajuda para montar o dashboard. Inclui instruções para a IA, tabelas e colunas (tipo, papel, % preenchido, cardinalidade, chaves), relacionamentos com % de correspondência, problemas de qualidade, modelo semântico, KPIs, perguntas e páginas sugeridas. **Não contém valores de células, nomes de categorias, exemplos nem estatísticas dos valores**; colunas pessoais aparecem marcadas com 🔒. Com cerca de 2 mil tokens para dois arquivos, ocupa uma fração do JSON (~28 mil).

### Alterado
- **A interface sempre pergunta se a primeira linha de um CSV é cabeçalho**, e não só quando a detecção tem dúvida. Um cabeçalho errado renomeia todas as colunas sem aviso. Quando a detecção é confiante, o diálogo mostra as colunas encontradas (até 8) para confirmar. Confirmar o que já foi detectado não refaz a análise; mudar a resposta reanalisa o lote inteiro, preservando os relacionamentos entre arquivos. Planilhas Excel não são perguntadas: a linha de cabeçalho é detectada em cada aba e pode estar abaixo de um título. A pergunta não aparece quando o cabeçalho é escolhido nas opções de importação. Lógica em `frontend/js/header_choice.js`, com testes em `tests/frontend/header_choice.test.mjs`.

- **Configurações validadas na inicialização** (`app/core/config.py`, pydantic-settings). As variáveis `BI_*` continuam as mesmas, mas um valor inválido (`BI_MAX_FILE_SIZE_MB=cem`, `0`, um percentil acima de 100, `BI_ENABLE_SAMPLING=talvez`) agora impede o servidor de iniciar com uma mensagem que nomeia a configuração, em vez de falhar no meio de uma análise. `BI_ENABLE_SAMPLING` passa a aceitar também `1/0`, `yes/no` e `on/off`, e recusa outros valores (antes, qualquer valor diferente de `true` desligava a amostragem). Versão, extensões permitidas e pasta do frontend deixam de ser configuráveis por ambiente. Nova dependência: `pydantic-settings`.

- **Logs gravados em arquivo local, com filtro de privacidade** (`app/core/logging_setup.py`). Ficam em `%LOCALAPPDATA%\BIKnife\logs\bi-knife.log` no Windows, com rotação (3 × 1 MB); `BI_LOG_DIR` muda a pasta e `BI_LOG_TO_FILE=false` desliga. O filtro vale para tudo o que chega ao log, inclusive pandas e uvicorn: dos rastreamentos de erro fica só o tipo da exceção, e e-mails, CPF, CNPJ, telefones e caminhos são substituídos. Teste canário: `tests/security/test_log_privacy.py`.

### Corrigido
- **CSV de uma coluna com vírgula decimal era recusado:** o Excel BR salva uma planilha de uma coluna sem nenhum delimitador, então a vírgula decimal (`10,5`) era confundida com separador de colunas e o arquivo era rejeitado como "estrutura inconsistente". Agora, quando as únicas vírgulas do arquivo estão entre dígitos e há no máximo uma por linha, o arquivo é lido como uma coluna com decimal `,`. CSVs realmente desalinhados continuam sendo recusados. Teste: `test_single_column_csv_with_decimal_comma_is_not_split_on_the_comma`.
- **Colunas de indicador com acento viravam chave de relacionamento:** `índice_preço` era sugerido como relacionamento de confiança alta, enquanto `indice_preco` era corretamente descartado. Os nomes passaram a ser comparados sem acento, e `código_produto` × `codigo_produto` agora contam como o mesmo nome. Testes: `tests/unit/test_relationship_names.py`.
- **Colunas `Código` e `Número` não eram reconhecidas como identificador pelo tipo:** com acento, o nome era quebrado em pedaços (`c`, `digo`) e o tipo exibido era "inteiro" ou "numérico (texto)", com a explicação "confirme a regra de negócio". Sem acento, `Codigo` já era "identificador". Agora as duas grafias dão o mesmo resultado. Teste: `test_accented_identifier_names_are_identifiers_not_measures`.
- **Relacionamentos entre arquivos sumiam depois do diálogo de cabeçalho:** ao responder "a primeira linha é cabeçalho", a interface reanalisava só aquele arquivo, isolado. Agora reanalisa o lote inteiro com uma escolha por arquivo (`header_modes`), mantendo relações como `clientes.cliente_id → vendas.cliente_id`.

### Interno
- **Camadas com fronteiras verificadas:** a orquestração do lote (validação, análise, orçamento de relacionamentos, relacionamentos entre arquivos e nota de integridade) saiu de `routes.py` para o caso de uso `BatchAnalysis` (`app/services/batch_analysis_service.py`); a API ficou só com HTTP. `tests/architecture/test_layers.py` impede que a interface importe o domínio diretamente, que o domínio importe serviços e que algo fora da interface importe FastAPI. Mapa das camadas em `docs/03_ARQUITETURA.md`.
- **Lockfiles com hashes** (`requirements.lock` e `requirements-dev.lock`, gerados com `uv pip compile --universal`): versões exatas e hashes para Windows e Linux. A CI e o README passam a instalar com `--require-hashes`, e a auditoria de vulnerabilidades roda sobre o lock. Como atualizar: seção "Dependências" do README.
- Decisões de arquitetura registradas em `docs/adr/` (ADR-001 a 013), cada uma com contexto, alternativas, consequências e situação atual. Inclui a decisão de sempre perguntar o cabeçalho do CSV (ADR-013).
- `_analyze_batch_impl` (lote de arquivos) decomposta de 122 para 30 linhas: análise de um arquivo, anexação dos relacionamentos e estado do lote em funções próprias. A validação da requisição, que era copiada em `/analyze-batch` e `/analyze-progress`, ficou em um só lugar.
- `render_pdf_report` decomposta de 325 para 31 linhas: uma função por seção do PDF. O texto dos PDFs do conjunto-ouro ficou idêntico ao de antes.
- `build_human_summary` decomposta de 89 para 21 linhas.
- Leitura de arquivos decomposta: `read_tables` (101 → 25 linhas) e `_read_xlsx` (94 → 22) separam leitura de aba, amostragem de linhas, contagem e amostragem do CSV.
- `build_semantic_model` decomposta de 104 para 18 linhas (classificação de cada coluna, tabela semântica, relacionamentos, domínios de negócio).
- `build_dashboard_blueprint` decomposta de 131 para 36 linhas (seleção da Visão Geral, páginas temáticas, filtros e interações).
- `discover_insights` decomposta de 178 para 28 linhas: uma função por tipo de sugestão (KPI, anomalia, dimensão × medida, segmentação, tendência, detalhamento, razão), na mesma ordem de antes.
- Remoção de acentos feita em um único lugar (`app/core/text.py`); `schema_analyzer` e `structure/builder` tinham cópias manuais.
- Detecção do delimitador CSV unificada em `app/core/csv_dialect.py` (era duplicada na validação do upload e no leitor).
- `analyze_file` decomposta de 293 para 60 linhas: orquestrador de etapas com responsabilidade única. Chaves, score de qualidade e classificação de tabela foram para módulos próprios (`app/analyzers/keys.py`, `quality_score.py`, `table_kind.py`). Os snapshots de caracterização permaneceram idênticos.
- Normalização de texto centralizada em `app/core/text.py` (3 cópias idênticas removidas); a regra de classificação da qualidade deixou de ser repetida em `routes.py`.

## 3.0.3 — 2026-11-08

### Corrigido
- **CSV com mais de 50 mil linhas falhava na interface** com "O arquivo foi validado, mas não pôde ser analisado". O cálculo da barra de progresso pedia a posição do leitor (`tell()`), o que o pandas não permite durante a leitura em blocos. Agora o progresso é medido pelas linhas lidas. O bug existia desde a 3.0.0 e afetava só o fluxo com progresso, que é o usado pela interface. Teste: `test_v303_csv_larger_than_one_chunk_with_progress_callback`.

### Adicionado
- **Conjunto-ouro** (`tests/golden`): 12 arquivos pequenos com valores esperados calculados à mão (CSV padrão Excel BR em cp1252, CSV internacional, datas ISO, moeda BR, códigos, RH com dados sensíveis, duplicados e nulos, XLSX com título e várias abas, modelo estrela entre CSVs). Funcionalidades ainda inexistentes ficam marcadas como `xfail` com a versão prevista.
- **Testes de caracterização** (`tests/characterization`): snapshot do relatório completo de cada arquivo do conjunto-ouro, para garantir que a refatoração da v3.1.0 não altere resultados.
- `.gitattributes` preservando os bytes dos arquivos de teste no Windows.

## 3.0.2 — 2026-11-08

Correção urgente de uma regressão introduzida na 3.0.1, encontrada pelo novo conjunto-ouro de testes. Também passa a valer a integração contínua.

### Corrigido
- **Análise interrompida por "datas" fora do intervalo:** desde a 3.0.1, uma coluna com valores como `00123` (interpretado como ano 123) fazia a análise do arquivo inteiro falhar com `OutOfBoundsDatetime`. Esses valores agora são tratados como datas inválidas (`app/analyzers/date_parsing.py`). Teste: `test_v302_out_of_range_date_candidates_do_not_crash_analysis`.
- A exportação HTML usava sintaxe de f-string exclusiva do Python 3.12; no Python 3.11 o módulo nem carregava (8 arquivos de teste falhavam na importação).
- O callback de progresso do lote agora fixa os valores do laço (aviso B023).

### Adicionado
- Integração contínua (GitHub Actions): lint com ruff, testes em Windows e Linux (Python 3.11 e 3.12), testes do frontend, cobertura e `pip-audit`. O `master` exige esses checks para aceitar merge.
- `pyproject.toml` centralizando a configuração de pytest, cobertura e ruff.

### Interno
- Imports ordenados e código morto removido (variáveis nunca usadas, comparação de tipo frágil).

## 3.0.1 — 2026-11-08

Versão de correção baseada na auditoria técnica (`docs/01_DIAGNOSTICO_TECNICO.md`). Cada defeito tem teste de regressão em `tests/unit/test_v301_regressions.py`.

### Corrigido
- **Datas ISO** (`2024-01-10`) tinham dia e mês trocados quando o dia era ≤ 12. A conversão agora fica centralizada em `app/analyzers/date_parsing.py`.
- **Datas `dd/mm/aaaa`** eram classificadas como número (`10/01/2024` → `10012024`).
- **Códigos alfanuméricos** (`P12`, `AB-1001`) eram tratados como número.
- **Milhar brasileiro**: `R$ 1.234` era lido como 1,234 e `1.234.567` como inválido.
- **Dados sensíveis**: nome de pessoa, salário, dados bancários, nascimento, endereço e mais documentos passam a ter as estatísticas suprimidas, como o SECURITY.md já prometia.
- **Amostragem de CSV**: era feita pelas primeiras linhas (com viés) e rotulada como `none`. Agora é aleatória e uniforme (semente fixa), rotulada `uniform_random`.
- **Servidor travado**: `/api/analyze` e `/api/analyze-batch` agora processam fora do event loop.

### Segurança
- Só são aceitos cabeçalhos Host locais (`TrustedHostMiddleware`, configurável por `BI_ALLOWED_HOSTS`).

### Alterado (intencional)
- Colunas `nome` e `salario` deixam de ter estatísticas no relatório. Antes um teste afirmava o contrário, em conflito com o SECURITY.md.
- A amostragem uniforme de CSV grande custa uma leitura adicional do arquivo (1 milhão de linhas: ~8 s → ~14 s). Isso será eliminado na v3.3.0 (engine DuckDB).

### Documentação
- README com instruções de execução e testes.
- Auditoria, PRD, arquitetura, roadmap por versões e Master Plan (`docs/01`–`docs/14`, `BI_KNIFE_MASTER_PLAN.md`).
- `requirements-dev.txt` separando as dependências de teste.

## 3.0.0 — 2026-10-06

- Nova camada Human-Centered BI no mesmo payload, derivada do AnalysisResult e dos blocos de descoberta já calculados.
- Visão Geral, Descobertas e Análises possíveis apresentam qualidade, achados e avisos em linguagem clara antes dos detalhes técnicos.
- Dashboard Architect agrupa insights finais em páginas por tema, limita visuais e KPIs, seleciona filtros relevantes e registra interações somente quando há relação de alta confiança.
- PDF e HTML começam pelo resumo executivo, qualidade, descobertas, pontos de atenção, oportunidades e dashboard; diagnósticos completos continuam disponíveis como camada técnica.
- Interface V3.0 separa entendimento, análise, dashboard, detalhes técnicos e segurança.
- Roadmap alinhado a V1 Data Analyzer, V2 Semantic Intelligence, V3 Human-Centered BI, V4 Power BI Assistant e V5 Private BI Intelligence/Automation.

## 2.2.0 — 2026-10-05

- Scoring composto de relevância com pesos explícitos para aderência semântica, importância da medida, utilidade, qualidade, cardinalidade, sinal de negócio e confiança.
- Dedupe semântico de análises e KPIs equivalentes entre abas, mantendo a sugestão de maior qualidade.
- Prioridade HIGH/MEDIUM/LOW considera confiança, qualidade e força das evidências; KPIs auxiliares fracos deixam de ocupar a seleção principal.
- Visão de insights limitada a Top 12 com opção para consultar demais resultados deduplicados; Blueprint executivo limitado aos cinco melhores.
- Perguntas de negócio refinadas e justificativas ampliadas com evidências semânticas e de preenchimento.
- Testes para scoring, deduplicação, prioridade e seleção do Blueprint.

## 2.1.0 — 2026-10-04

- Interface com navegação para visão geral, diagnóstico, semântica, análises, KPIs, blueprint e segurança.
- Insights ordenados por relevance score heurístico, com filtros de prioridade e tipo e perguntas de negócio mais específicas.
- Tendências condicionadas a cobertura mensal, número de datas distintas e completude; outliers sugeridos somente quando presentes no AnalysisResult.
- Candidatos a cálculos e Dashboard Blueprint visíveis na interface sem execução de fórmulas ou DAX.

## 0.3.0 — 2026-10-02

### Added
- XLSX/XLSM with detected macros, connection definitions, external links, ActiveX or embedded objects can be profiled without executing those contents; DTD/ENTITY and invalid packages remain rejected.
- Excel reports include security metadata and per-worksheet processing status, allowing partial results when one sheet fails.
- Excel profiling has a configurable combined cell cap across worksheets to bound retained samples.
- Excel ingestion policy documented in `docs/xlsx-ingestion.md`.
- Diagnóstico estruturado com qualidade, confiança de tipos, chaves simples/compostas e sugestões de tabela.
- Estatísticas agregadas, sazonalidade de datas e detecção explicável de outliers IQR.
- Limites de linhas, colunas, células, timeout e tamanho de relatório; relatórios identificam amostragem.
- Confiança de possíveis relacionamentos é reduzida quando a cobertura usa tabelas ou valores amostrados.
- Configuração de delimitador, separador decimal e cabeçalho CSV.
- Detecção conservadora evita publicar valores da primeira linha como nomes de colunas quando o cabeçalho é ambíguo.
- Escolha explícita de cabeçalho para CSVs ambíguos e inferência reforçada por sinais de schema e tipos estáveis.
- Tipos físicos e inferidos separados de papéis semânticos heurísticos.
- Qualidade exibe dimensões e motivos; valores ausentes são descritos como itens para avaliar, não como erro automático.
- Relacionamentos podem ser verificados entre CSVs do mesmo lote com limite temporário de memória e exclusão de campos sensíveis.
- Exportação JSON, CSV-resumo e HTML sem valores de células ou rótulos de categoria.
- Proteção de estatísticas para colunas com nomes que sugerem dado pessoal/financeiro e testes de privacidade/logs.
- Leitura XLSX read-only, sem recalcular fórmulas ou seguir relações externas; provedor NoAI padrão.
- Validação em fluxo recusa declarações DTD/ENTITY em partes XML de XLSX antes da leitura.

## 0.2.0 — 2026-10-02

### Added
- Seleção e análise de múltiplos arquivos CSV/XLSX, incluindo pastas arrastadas ou selecionadas.
- Relatório de lote com erros por arquivo, limites configuráveis e exportação JSON agrupada.

## 0.1.0 — 2026-10-02

### Added
- Aplicação local com upload de CSV/XLSX e interface de diagnóstico.
- Perfil de colunas, estatísticas básicas, qualidade e sugestões de relacionamento.
- Exportação de relatório JSON.
- Documentação inicial de arquitetura, segurança e roadmap.
- Testes com dados sintéticos.
