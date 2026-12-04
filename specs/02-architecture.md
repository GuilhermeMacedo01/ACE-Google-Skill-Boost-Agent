# Arquitetura

## Fluxograma agêntico

```mermaid
flowchart TD
    A[Intake: credenciais] --> B[Auth: gcloud login + set project]
    B -->|falha| Z[Report: erro de auth]
    B --> C[Resolve runbook do desafio]
    C --> D[Parse: passos, comandos, variáveis]
    D --> E[Plan: ordenar e resolver variáveis]
    E --> F{Há próximo passo?}
    F -->|não| V[Verify final do desafio]
    F -->|sim| G[Guard: política de segurança]
    G -->|bloqueado| R[Report: bloqueio]
    G --> H[Execute: gcloud]
    H --> I[Verify do passo]
    I -->|ok| J[Salvar estado] --> F
    I -->|falha| K[Repair: retry / correção]
    K -->|tentativas restantes| H
    K -->|esgotado| R
    V --> R[Report final]
```

## Nós (módulos em `src/ace_agent/`)
| Nó | Módulo | Responsabilidade |
|---|---|---|
| Intake | `credentials.py` | Lê env/prompt; `Credentials` com `repr` mascarado |
| Auth | `gcp.py` | `gcloud auth`, `config set` |
| Resolve/Parse | `runbook.py` | Extrai passos de `runbooks/*_CLI.md` |
| Plan | `planner.py` | Substitui variáveis, ordena |
| Guard | `guard.py` | Allowlist de binários, bloqueio de comandos destrutivos fora do escopo |
| Execute | `executor.py` | Roda comando, timeout, redação de segredos |
| Verify/Repair | `verifier.py`, `repair.py` | Fase 3 |
| Estado | `state.py` | JSON em `.ace/state.json` |
| Orquestração | `graph.py` | Máquina de estados com transições acima |
| CLI | `cli.py` | `ace-agent run/plan/list` |

## Decisões
- Grafo implementado como máquina de estados própria (sem framework) para manter o MVP simples; interface de nós permite plugar LangGraph depois.
- Reparo "inteligente" (LLM) é um plug-in opcional na Fase 3; o núcleo é determinístico.
