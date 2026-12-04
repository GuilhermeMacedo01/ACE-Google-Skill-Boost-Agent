# Constituição do Projeto

Princípios inegociáveis (toda spec e código devem respeitá-los):

1. **Spec primeiro**: nenhuma feature é implementada sem spec em `specs/` com critérios de aceite.
2. **Usuário só entrega credenciais**: tudo o mais (auth, escolha de runbook, execução, verificação, reparo) é do agente.
3. **gcloud CLI como único executor**: recursos são criados via `gcloud`/`gsutil`/`bq`/`kubectl`/`terraform`; sem console web (exceto login do lab, se inevitável).
4. **Segredos nunca persistem**: credenciais vêm de variáveis de ambiente ou prompt; não são gravadas em log, estado ou git. Logs passam por redação.
5. **Escopo restrito ao lab**: o agente só opera no projeto do lab informado; recusa comandos fora dele (ex.: `projects delete`, outros projetos).
6. **Idempotência e verificação**: cada passo tem pré-checagem e pós-validação; reexecutar não duplica recursos.
7. **Humano no controle**: modo `--dry-run` padrão; `--execute` exige opt-in explícito.
8. **Runbooks são a fonte da verdade**: o agente deriva o plano de `runbooks/*_CLI.md` (originados de `google-skill-boost/`), não inventa passos.
