# E-Commerce Marketplace Operations & Customer Experience Analytics

Olist Brazilian E-Commerce dataset. Scope is frozen in [docs/scope_v1.md](docs/scope_v1.md); decisions are in `.decisions/`.

Status: setup complete, Phase 1 not started.

## Setup

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
```

Data: download https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce and unzip the 9 CSVs into `data/raw/` (gitignored).
