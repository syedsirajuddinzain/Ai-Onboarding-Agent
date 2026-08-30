# Backend

See the root [README.md](../README.md) for full setup instructions. Quick reference:

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Tests: `pytest tests/ -v` (requires a `nexora_test` database — see root README).
