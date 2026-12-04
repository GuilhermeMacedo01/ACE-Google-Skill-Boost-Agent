# ACE Google Skill Boost Agent

Projeto SDD: agente que completa os desafios do Google Cloud Skills Boost (Associate Cloud Engineer) via `gcloud`, recebendo do usuário **apenas as credenciais do lab**.

- Specs: [`specs/`](specs/) (constituição, produto, arquitetura/fluxograma, roadmap)
- Runbooks: [`runbooks/`](runbooks/) (derivados de `google-skill-boost/`)

## Uso (Fase 1 – dry-run)
```bash
export LAB_PROJECT_ID="qwiklabs-gcp-..."
PYTHONPATH=src python3 -m ace_agent list
PYTHONPATH=src python3 -m ace_agent plan --challenge S2
python3 -m unittest discover -s tests
```
