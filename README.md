# SOA assignment: ESB and MCP agents

| Folder | Content |
|---|---|
| `esb/` | A small ESB modelled on Apache Synapse, a stand-in XML supplier and tests |
| `wso2/` | The same JSON-to-XML flow as a WSO2 Integrator: MI 4.6.0 API |
| `mcp_agents/` | Two MCP servers (inventory, orders) and two agents |

`sample_run.txt` is the output of the agents in offline rule mode.

## Run

    pip install -r requirements.txt
    cd esb && python -m unittest -v        # tests
    python supplier.py                     # terminal 1
    python esb.py                          # terminal 2
    python ../mcp_agents/agents.py         # terminal 3

LLM mode: `bash run_llm.sh` asks for an NVIDIA API key and runs `nvidia/nemotron-3.5-super-vl-120b-a12b` (output of one run: `sample_llm_run.txt`).
For another OpenAI-compatible API, set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`.
Without a key, fixed rules replace the model.

## WSO2

Copy `wso2/OrderAPI.xml` to `repository/deployment/server/synapse-configs/default/api/` (create the `api` folder if it is missing),
run `bin/micro-integrator.sh`, start `esb/supplier.py`, then:

    curl -i http://127.0.0.1:8290/orders -H "Content-Type: application/json" \
         -d '{"item":"laptop","quantity":7}'
