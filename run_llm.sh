#!/usr/bin/env bash
# Runs the two agents with a real model on NVIDIA's API. The key is never written to disk.
set -euo pipefail
cd "$(dirname "$0")"

export LLM_BASE_URL="${LLM_BASE_URL:-https://integrate.api.nvidia.com/v1}"
if [ -z "${LLM_API_KEY:-}" ]; then
    read -rsp "NVIDIA API key (input hidden): " LLM_API_KEY; echo
    export LLM_API_KEY
fi

LLM_MODEL=$(python3 pick_model.py)   # set LLM_MODEL beforehand to force one
export LLM_MODEL

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

env -u LLM_API_KEY python3 esb/supplier.py 2> supplier.log & S=$!
env -u LLM_API_KEY python3 esb/esb.py 2> esb.log & B=$!
trap 'kill $S $B 2>/dev/null || true' EXIT
sleep 1

{ echo "model: $LLM_MODEL"; .venv/bin/python mcp_agents/agents.py; echo; grep "supplier got" supplier.log || true; } 2>&1 | tee llm_run.txt
