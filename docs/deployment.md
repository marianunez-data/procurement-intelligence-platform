# Deployment (free, no credit card)

The dashboard ships with prebuilt artifacts in `data/app/` (a compact DuckDB file and parquet files), so hosting it only needs
`requirements.txt`. The heavy laboratory stack (PyTorch, Prophet, dbt) is not required in production.

## 1. GitHub

```bash
git init && git add . && git commit -m "Procurement Intelligence Platform"
git branch -M main
git remote add origin https://github.com/marianunez-data/procurement-intelligence-platform.git
git push -u origin main
```

CI (`.github/workflows/ci.yml`) then generates the data, builds and tests the warehouse, runs the test suite and the agent evaluation on
every push.

## 2. Streamlit Community Cloud (main demo)

1. Go to share.streamlit.io and sign in with GitHub.
2. Create app: repository `procurement-intelligence-platform`, branch `main`, main file `app/streamlit_app.py`.
3. Advanced settings: Python 3.12.
4. Optional, for the live agent: in *Secrets* add `GROQ_API_KEY = "..."` (free key from console.groq.com) or `GEMINI_API_KEY = "..."`
   (free key from aistudio.google.com). Without a key the agent runs in offline demo mode.

The app sleeps after a period without visitors and wakes up on the next visit.

## 3. Hugging Face Spaces (mirror)

1. Create a new Space, SDK **Docker**, hardware **CPU basic (free)**, name `procurement-intelligence-platform`.
2. Create an access token with write permission (Settings, Access Tokens).
3. Run:

```bash
HF_USER=<your-hf-user> HF_TOKEN=<token> bash scripts/deploy_hf.sh
```

The script copies only what the app needs, adds the Space README (`deploy/huggingface/README.md`) and pushes. Add API keys under the
Space's *Settings, Variables and secrets* if you want the live agent.

## 4. dbt documentation on GitHub Pages

In the repository settings, *Pages*, choose source **GitHub Actions**. The `dbt-docs` job in the CI workflow publishes the dbt
documentation site (models, columns, tests, lineage) on every push to `main`.

## 5. Docker anywhere

```bash
docker build -t procurement-intelligence .
docker run -p 7860:7860 -e GROQ_API_KEY=... procurement-intelligence
```

## About Google Cloud

A standard Google Cloud project needs a billing account (credit card) to deploy to Cloud Run, even within the free tier. The no-card
"Starter Tier" only covers apps deployed through Google AI Studio, which does not fit a custom Streamlit app. Streamlit Community Cloud and
Hugging Face Spaces cover the free hosting; the architecture notes in `docs/architecture.md` describe how the warehouse would move to
BigQuery and the app to Cloud Run when a billing account is available.

## Refreshing the artifacts

After changing data or models:

```bash
make data warehouse experiments artifacts evals
git add data/app reports && git commit -m "Refresh artifacts" && git push
```
