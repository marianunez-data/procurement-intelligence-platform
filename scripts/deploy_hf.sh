#!/usr/bin/env bash
# Publish the dashboard to a Hugging Face Space (Docker SDK, free CPU).
# Usage: HF_USER=<user> HF_SPACE=procurement-intelligence-platform HF_TOKEN=<token> bash scripts/deploy_hf.sh
set -euo pipefail
: "${HF_USER:?set HF_USER}" "${HF_TOKEN:?set HF_TOKEN}"
SPACE="${HF_SPACE:-procurement-intelligence-platform}"
TMP=$(mktemp -d)
git clone "https://${HF_USER}:${HF_TOKEN}@huggingface.co/spaces/${HF_USER}/${SPACE}" "$TMP"
rsync -a --delete --exclude .git \
  --include 'Dockerfile' --include 'requirements.txt' --include '.streamlit/***' --include 'src/***' --include 'app/***' \
  --include 'data/' --include 'data/app/***' --include 'docs/' --include 'docs/knowledge_base/***' --exclude '*' ./ "$TMP/"
cp deploy/huggingface/README.md "$TMP/README.md"
cd "$TMP"
git lfs install >/dev/null 2>&1 || true
git lfs track "*.duckdb" "*.parquet" >/dev/null
git add -A && git commit -m "Deploy dashboard" && git push
echo "Deployed: https://huggingface.co/spaces/${HF_USER}/${SPACE}"
