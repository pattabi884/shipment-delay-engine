# Shipment Delay Engine

Predicts whether an order will arrive late, and by how much, using the public Olist Brazilian e-commerce dataset.

Status: R1 (walking skeleton) in progress.

## Run locally

```bash
cp .env.example .env
docker compose up -d          # Postgres on localhost:5433
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

More sections (architecture, results, decisions) are added with each release.
