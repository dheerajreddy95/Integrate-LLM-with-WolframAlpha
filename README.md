## LLM + Wolfram|Alpha Router (CLI)

Route queries to Wolfram|Alpha when beneficial and use an LLM to rewrite/merge results.

### Setup
- Create venv and install deps:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

- Create a `.env` in project root:
```
OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-4o-mini
OPENAI_TEMPERATURE=0.2
WOLFRAM_APP_ID=your_wolfram_app_id
```

### Run
```bash
python -m src.main "integrate x^2 sin x"
```

Edit routing heuristics in `src/router.py`.


