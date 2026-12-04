# Spec de Produto

## Problema
Os desafios do Google Cloud Skills Boost (trilha Associate Cloud Engineer, S1–S6) exigem muitos passos manuais. A pasta `google-skill-boost/` já contém enunciados e versões `_CLI.md` com comandos.

## Objetivo
Um agente CLI que, dado **apenas as credenciais do lab**, executa o desafio ponta a ponta com `gcloud`, verifica os critérios e reporta o resultado.

## Entradas do usuário
| Campo | Origem | Obrigatório |
|---|---|---|
| `LAB_PROJECT_ID` | env / prompt | sim |
| `LAB_USERNAME` | env / prompt | sim |
| `LAB_PASSWORD` | env / prompt (oculto) | sim |
| `--challenge` (ex.: `S2`) | flag | não (agente lista/pergunta) |
| `LAB_REGION`/`LAB_ZONE` | env | não (extraído do enunciado) |

## Fluxo agêntico (resumo; detalhes em `02-architecture.md`)
intake → auth → resolve runbook → parse → plan → (guard → execute → verify → repair)* → report

## Requisitos funcionais
- **RF1** Coletar credenciais sem ecoá-las.
- **RF2** Autenticar `gcloud` e fixar projeto/região/zona.
- **RF3** Carregar runbook, extraí-lo em passos ordenados (título, comandos, variáveis).
- **RF4** Substituir variáveis (ex.: `PROJECT_ID`) pelos valores do lab.
- **RF5** Executar passo a passo com guard de segurança, capturando stdout/stderr redigidos.
- **RF6** Verificar cada passo (comandos de validação do runbook) e o desafio ao final.
- **RF7** Em falha, tentar reparo (retry, correção de nome/dependência) até N tentativas; depois parar e reportar.
- **RF8** Persistir estado (`.ace/state.json`, sem segredos) para retomar execução.
- **RF9** Relatório final em Markdown por execução.

## Requisitos não funcionais
Python 3.11+, sem dependências obrigatórias na Fase 1, testes com `unittest`.

## Critérios de aceite (MVP)
- `ace-agent run --challenge S2 --dry-run` imprime o plano completo sem executar nada.
- Segredos nunca aparecem em saída/log/estado.
- Comando fora do escopo é bloqueado pelo guard.
- Execução interrompida retoma do último passo concluído.

## Riscos
- **Login do Qwiklabs** usa conta temporária (`student-...@qwiklabs.net`) que normalmente exige fluxo de browser → Fase 2 (automação de login via Playwright ou `gcloud auth login --no-launch-browser`).
- Runbooks com valores de sessão antiga (ex.: project ID fixo) → sempre reescritos pelo agente.
- Nomes globais de bucket colidindo → passo de reparo gera sufixo.
- Checagem oficial do lab ("Check my progress") é na UI; o agente aproxima via `describe/list`.
