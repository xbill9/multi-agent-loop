# ADK 2.0 and A2A 1.x: What changed for a multi-agent system on Google Cloud

By William McLean (xbill), Google Cloud Ambassador and Google Developer Expert for Cloud and AI/ML.

This article walks through the changes between the previous releases of the Agent Development Kit (ADK) for Python (google-adk 1.x) and the Python SDK for the Agent2Agent (A2A) protocol (a2a-sdk 0.3) and the current ones (google-adk 2.15 and a2a-sdk 1.3), as they apply to a working multi-agent system. The system is the one from Google's [Building a Multi-Agent System](https://codelabs.developers.google.com/codelabs/production-ready-ai-roadshow/1-building-a-multi-agent-system/building-a-multi-agent-system) codelab: a researcher, a judge, and a content builder, each served over A2A, and an orchestrator that loops research and review before writing a course. Every change below comes from the installed packages of both releases and from runs of the system in Cloud Shell and on Cloud Run.

Updated codelab: https://xbill9.github.io/multi-agent-loop/building-a-multi-agent-system-adk2/

Code: https://github.com/xbill9/multi-agent-loop

![Architecture: a public web app streams from the orchestrator, which calls the researcher, judge, and content builder over A2A with Google ID tokens. All five run on Cloud Run, and the three remote agents call Gemini on Vertex AI.](https://raw.githubusercontent.com/xbill9/multi-agent-loop/main/article/images/architecture.png)

---

## The short version

The agent definitions carry over: `Agent`, `SequentialAgent`, `LoopAgent`, a custom `BaseAgent`, `RemoteA2aAgent`, and a Pydantic `output_schema` all run on ADK 2.15 with the same code. The changes land in three places: how ADK serves an agent over A2A, the shape of A2A objects in the 1.x SDK, and packaging.

| | Previous release | Current release |
| :--- | :--- | :--- |
| google-adk | 1.27.4 | 2.15.0 |
| a2a-sdk | 0.3.26 | 1.3.1 |
| ADK `Requires-Python` | `>=3.10` | `>=3.11` |
| ADK's google-genai range | `>=1.56.0, <2.0.0` | `>=2.34, <3` |
| ADK's fastapi range | `>=0.124.1, <1.0.0` | `>=0.133, <1` |
| ADK's `a2a` extra | `a2a-sdk>=0.3.4,<0.4.0` | `a2a-sdk[http-server]>=0.3.4,<2` |
| A2A protocol version | 0.3 | 1.0 (`PROTOCOL_VERSION_CURRENT`) |

---

## ADK 2.0: What changed

**1. Python 3.11 and google-genai 2.x.** ADK 2.15 declares `Requires-Python: >=3.11` and moves to google-genai 2.x. A project that keeps `requires-python = ">=3.10"` fails to resolve with current fastapi when the container build runs `uv sync`, because uv resolves for every Python version the project allows:

```
error: No solution found when resolving dependencies for split (markers: python_full_version == '3.10.*')
```

Setting `requires-python = ">=3.11"` in each service's `pyproject.toml` and running `uv lock` fixes the Cloud Build step.

**2. One ADK release for both A2A versions.** ADK 2's `a2a` extra accepts a2a-sdk from 0.3.4 up to, but excluding, 2.0. ADK reaches the SDK through `google.adk.a2a._compat`, which has helpers such as `parse_agent_card`, `a2a_to_dict`, `make_text_part`, and `attach_a2a_routes_to_app`. ADK 1.x imported `A2AStarletteApplication` from `a2a.server.apps` directly; ADK 2 calls `_compat.attach_a2a_routes_to_app(app, ..., prefix=...)` instead. Its docstring calls it the "single point of divergence between a2a-sdk 0.3.x and 1.x", and each helper branches on `IS_A2A_V1`. Code that serves agents itself can use the same helpers; the leading underscore marks the module as private, so a project that relies on it should set a minimum ADK version.

**3. A folder with `agent.py` is a single agent, named after the folder.** ADK 2's FastAPI server (`google/adk/cli/fast_api.py`; line numbers from google-adk 2.15.0) checks whether the agents directory is itself an agent:

```
242:  is_single_agent = is_single_agent_directory(agents_path)
247:    single_agent_name = agents_path.name
503:              prefix=f"/a2a/{app_name}",
```

The codelab starts each agent from its own folder with `--a2a .`, so ADK 2 mounts the researcher at `/a2a/researcher/...` and the judge at `/a2a/judge/...`. The orchestrator and the Cloud Run deploy script expect one path on every service, `/a2a/agent`. The update builds the card and mounts the A2A routes in the codelab's own `adk_app.py` with the `_compat` helper and a fixed prefix:

```python
A2A_PREFIX = "/a2a/agent"

card = asyncio.run(AgentCardBuilder(
    agent=agent,
    rpc_url=f"http://127.0.0.1{A2A_PREFIX}",
    capabilities=AgentCapabilities(streaming=True),
).build())
_compat.attach_a2a_routes_to_app(
    app,
    agent_card=card,
    agent_executor=A2aAgentExecutor(runner=runner),
    task_store=InMemoryTaskStore(),
    push_config_store=InMemoryPushNotificationConfigStore(),
    prefix=A2A_PREFIX,
)
```

For a new project that serves an agent on its own, without ADK's web server, ADK's public `to_a2a()` helper in `google.adk.a2a.utils.agent_to_a2a` builds a standalone A2A application, and its `rpc_path` argument sets a fixed path, so the private module isn't needed. The `InMemoryTaskStore` above keeps tasks in one process's memory, which suits a codelab. A Cloud Run service that runs more than one instance needs a shared store, such as a2a-sdk's `DatabaseTaskStore` (from the `sql` extra).

With that, every agent's card is at `/a2a/agent/.well-known/agent-card.json`:

```
8001 researcher ['http://localhost:8001/a2a/agent']
8002 judge ['http://localhost:8002/a2a/agent']
8003 content_builder ['http://localhost:8003/a2a/agent']
```

**4. `adk run` takes a message.** In ADK 2, `adk run [OPTIONS] AGENT [QUERY]` sends one message and exits, so each agent can be tested on its own before the system is wired together:

```bash
adk run agents/judge "Topic: Tokyo. Findings: Tokyo is a city."
```

```
[judge]: {"status":"fail","feedback":"The finding 'Tokyo is a city' is far too brief and lacks the depth necessary to create a high-quality course. ...
```

---

## A2A 1.x: What changed

**1. Types are protobuf messages.** a2a-sdk 0.3 defined `AgentCard`, `Message`, and the rest as Pydantic models. In 1.x they are generated protobuf classes in `a2a.types.a2a_pb2`, so `agent_card.model_dump_json()` raises `AttributeError`. ADK's helper converts either version to a dict:

```python
card_json = json.dumps(_compat.a2a_to_dict(agent_card), indent=2)
```

**2. The agent card lists its endpoints as interfaces.** Fields of `AgentCard` in each release:

| a2a-sdk 0.3.26 | a2a-sdk 1.3.1 |
| :--- | :--- |
| `url`, `preferred_transport`, `additional_interfaces`, `protocol_version` | `supported_interfaces` (each with `url`, `protocol_binding`, `protocol_version`, and `tenant`) |
| `supports_authenticated_extended_card` | `capabilities.extended_agent_card` |
| `security` | `security_requirements` |
| `capabilities.state_transition_history` | removed |

A card served by the researcher on 1.x:

```json
{"name": "researcher", "supportedInterfaces": [{"url": "http://127.0.0.1/a2a/researcher", "protocolBinding": "JSONRPC", "protocolVersion": "1.0"}], "capabilities": {"streaming": true}}
```

Code that rewrites a card's address, such as the codelab middleware that swaps `127.0.0.1` for the host the request came in on so one card works on localhost and on Cloud Run, has to update both shapes:

```python
if "url" in card:
    card["url"] = rewrite(card["url"])
for iface in card.get("supportedInterfaces", []):
    if "url" in iface:
        iface["url"] = rewrite(iface["url"])
```

Taking the host from the incoming request keeps one card portable between localhost and Cloud Run, which suits the codelab. A production service should advertise a public URL that it is configured with, for example from an environment variable, rather than trust the request's `Host` and `X-Forwarded-Host` headers.

**3. Fewer path constants.** `a2a.utils.constants` in 0.3 defined `PREV_AGENT_CARD_WELL_KNOWN_PATH` (`/.well-known/agent.json`) and `EXTENDED_AGENT_CARD_PATH` (`/agent/authenticatedExtendedCard`). 1.3.1 keeps `AGENT_CARD_WELL_KNOWN_PATH` (`/.well-known/agent-card.json`) and `DEFAULT_RPC_URL`, and adds `VERSION_HEADER = 'A2A-Version'` and the protocol versions `1.0` and `0.3`. An import of either removed name fails at startup, so code that still serves the old paths defines them locally.

**4. Server routes replace server apps.** 0.3 shipped application classes under `a2a.server.apps` (`starlette_app.py`, `fastapi_app.py`). 1.x ships route builders under `a2a.server.routes`, for JSON-RPC and for REST (`jsonrpc_routes.py`, `rest_routes.py`, `agent_card_routes.py`). The JSON-RPC dispatcher imports `a2a.compat.v0_3.jsonrpc_adapter`, the SDK's adapter for 0.3 JSON-RPC requests.

**5. Enum values and parts.** Task states move from strings such as `completed` and `input-required` to `TASK_STATE_COMPLETED` and `TASK_STATE_INPUT_REQUIRED`. The 0.3 `TextPart`, `FilePart`, and `DataPart`, each tagged by `kind`, become one `Part` with `text`, `raw`, `url`, `data`, `filename`, `media_type`, and `metadata` fields. ADK's `_compat.make_text_part` and `_compat.part_text` work on both.

**6. The HTTP server needs an extra.** a2a-sdk 1.x lists `sse-starlette` only under the `all`, `fastapi`, and `http-server` extras, and the A2A routes import it when they load. A container built from plain `a2a-sdk` stops at startup on Cloud Run:

```
  File "/opt/venv/lib/python3.12/site-packages/a2a/compat/v0_3/jsonrpc_adapter.py", line 6, in <module>
ModuleNotFoundError: No module named 'sse_starlette'
```

Each agent now depends on `a2a-sdk[http-server]>=1.3.1`, which matches what ADK 2's own `a2a` extra asks for.

---

## The result on Google Cloud

The four agents and the web app were deployed to Cloud Run in `us-central1` from source. The agents accept only authenticated calls, and the orchestrator reaches them with Google ID tokens. One prompt to the public web app, then each agent card fetched with no credentials:

```
home: 200
Counter({'progress': 14, 'result': 1})
chars 25470 h2 12
researcher unauth: 403
judge unauth: 403
content-builder unauth: 403
orchestrator unauth: 403
```

---

## Tip: Build the container before deploying

A workstation Python that already has `sse-starlette` installed for another project runs the agents either way. Building one agent image locally and starting it shows a missing extra in about a minute. The agent folders link to shared files, so build from a tar that follows the links, the way `gcloud run deploy --source` uploads them:

```bash
tar -chC agents/researcher --exclude=__pycache__ . | docker build -t researcher -
```

On an Apple silicon Mac (M1, M2, M3, or later) or a Windows on Arm machine, Docker builds for the host's Arm architecture by default. Cloud Run supports the Linux x86_64 format, so add `--platform linux/amd64` to any image that you build locally and push to Artifact Registry:

```bash
tar -chC agents/researcher --exclude=__pycache__ . | docker build --platform linux/amd64 -t researcher -
```

A deploy with `gcloud run deploy --source`, which the codelab's `deploy.sh` uses, builds the image on Cloud Build, so the workstation's architecture doesn't affect it.

---

## Tip: Remote replies arrive twice over A2A

With ADK 2.15 and a2a-sdk 1.3, each remote agent's reply reaches the orchestrator as two events with the same text: an in-progress update whose part has `thought: true`, then the final message. A client that joins the text of every event shows each answer twice. The codelab's web app skips parts with `thought: true` and returns the content builder's final text.

---

## Summary

- Works: the agent code, including `LoopAgent`, `SequentialAgent`, a custom `BaseAgent`, `RemoteA2aAgent`, and `output_schema`, runs on ADK 2.15 as written
- Works: ADK's `_compat` helpers serve and read A2A objects on a2a-sdk 0.3 and 1.x
- Works: agent cards serve at `/a2a/agent` on every service, locally and on Cloud Run
- Watch for: ADK 2 names a single-agent folder's A2A path after the folder
- Watch for: A2A 1.x cards keep endpoints in `supportedInterfaces`; code that reads or rewrites `url` needs both
- Fails: `requires-python = ">=3.10"` in Cloud Build, and plain `a2a-sdk` at container start

The comparison uses google-adk 1.27.4 and a2a-sdk 0.3.26 downloaded from PyPI, against google-adk 2.15.0 and a2a-sdk 1.3.1 installed on Python 3.14.7. The system ran in Cloud Shell (Python 3.12.3) and on Cloud Run in one Google Cloud project, with `gemini-3-flash-preview` on Vertex AI. `gemini-3-flash-preview` is a Preview model and can change; for production, check the [Vertex AI models page](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models) for the generally available Gemini models. google-adk 2.15.1 and a2a-sdk 1.4.0 were released after these runs and were not tested.

---

## References

- Updated codelab: https://xbill9.github.io/multi-agent-loop/building-a-multi-agent-system-adk2/
- Code: https://github.com/xbill9/multi-agent-loop
- Original codelab: https://codelabs.developers.google.com/codelabs/production-ready-ai-roadshow/1-building-a-multi-agent-system/building-a-multi-agent-system
- Agent Development Kit documentation: https://adk.dev/
- ADK Python: https://github.com/google/adk-python
- A2A protocol: https://a2a-protocol.org/latest/
- A2A Python SDK: https://github.com/a2aproject/a2a-python
- Cloud Run documentation: https://cloud.google.com/run/docs
