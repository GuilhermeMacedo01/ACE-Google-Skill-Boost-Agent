# Roadmap faseado

| Fase | Entrega | Status |
|---|---|---|
| 0 | Constituição, specs, fluxograma | ✅ |
| 1 | Fundação: credenciais, parser de runbook, planner, guard, CLI `plan`/`list` (dry-run) | ✅ |
| 2 | Auth real (`gcloud`), executor com redação de segredos, estado/retomada, `run --execute` | ⏳ |
| 3 | Verify por passo + Repair (retry, nomes únicos, dependências) | ⏳ |
| 4 | Cobertura S1–S6: normalizar todos os `_CLI.md` (gerar via agente conversor existente) e testes por runbook | ⏳ |
| 5 | Login automatizado do Qwiklabs (Playwright) e relatório final com evidências | ⏳ |
| 6 | Plug-in LLM para reparo/planejamento de desafios sem runbook | ⏳ |

## Fase 1 — critérios de aceite
- [x] `python -m ace_agent list` lista runbooks.
- [x] `python -m ace_agent plan --challenge S2 --project-id X` imprime passos com variáveis resolvidas.
- [x] Guard bloqueia `gcloud projects delete` e binários fora da allowlist.
- [x] `Credentials` nunca expõe a senha em `repr`/redação.
- [x] `python -m unittest` verde.
