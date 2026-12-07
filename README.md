# RidgeLine – Hiking Advisor

AI trail guide for ~36k US hiking trails: a chat agent that retrieves trails
with hybrid RAG (metadata filters + FAISS semantic search), shows them on a
map, and fetches live weather through an MCP server.

## Architecture

```mermaid
flowchart LR
    UI["Browser UI<br/>chat · filters · map"] -- "HTTP / SSE" --> API["FastAPI"]
    API --> G{"Guardrail<br/>(pre-LLM)"}
    G -- blocked --> UI
    G -- allowed --> A["HikingAgent<br/>tool-calling loop"]
    A <--> LLM["OpenAI<br/>gpt-4.1-mini"]
    A -- search_trails --> R["TrailSearch (RAG)<br/>filters → MiniLM → FAISS"]
    R --- D[("CSV + FAISS index")]
    A -- get_weather --> C["MCP client"]
    C -- "Streamable HTTP" --> S["Weather MCP server"]
    S --> W["Open-Meteo"]
```

## How it works

- **RAG (`search_trails`)**: metadata filters (state, miles, grade, surface,
  motorized) narrow `hiking_trails_cleaned.csv`; the query is embedded with
  `all-MiniLM-L6-v2` and ranked by FAISS inner product over the remaining
  trails. UI filters are enforced server-side, so the model cannot loosen them.
- **Agent**: OpenAI tool calling (max 5 rounds). It may recommend only trails
  returned by `search_trails`.
- **Weather (`get_weather`)**: the app calls a separate MCP server
  (`backend/app/services/weather_mcp_server.py`), which queries Open-Meteo.
- **Guardrail**: regex check before the LLM blocks investment-advice and
  bomb-making requests.
- **Streaming**: `/api/chat/stream` sends tool start/complete events over SSE
  to the chat activity feed (no model reasoning is exposed).

## Run locally

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cp .env.example .env   # set OPENAI_API_KEY

# terminal 1 – weather MCP server (127.0.0.1:8003/mcp)
.venv/bin/python -m app.services.weather_mcp_server

# terminal 2 – website at http://127.0.0.1:8000
.venv/bin/uvicorn app.main:app --app-dir backend --reload
```

Config (`.env`): `OPENAI_API_KEY`, `OPENAI_MODEL`, `WEATHER_MCP_URL`,
`MCP_HOST`, `MCP_PORT`. Never commit `.env`.

Tests: `.venv/bin/pytest`

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Health check |
| `GET /api/filters` | Available filter values |
| `GET /api/trails/locations` | All trailheads for the map |
| `GET /api/trails/{slug}` | Trail details |
| `POST /api/search` | Filtered semantic search |
| `POST /api/chat` | Agent chat |
| `POST /api/chat/stream` | Agent chat with SSE tool events |
| `POST /api/weather/{slug}` | Current weather for a trail |

## Repository layout

```text
backend/app/          FastAPI app, agent, RAG search, guardrail, MCP client/server
frontend/             Static UI (HTML/CSS/JS, Leaflet map)
tests/                pytest suite
Dockerfile            Container image (app + MCP server, CPU-only)
terraform/            GCP infrastructure: Artifact Registry, Secret Manager, Cloud Run
hiking_trails_*.csv / hiking_trails.index   Trail data + FAISS vectors
```

## Deploy to GCP (Cloud Run)

Docker image → private **Artifact Registry** → **Cloud Run** service created by
**Terraform**. Cloud Run provides the HTTPS URL and certificate, scales to zero
when idle, and switches to a new revision with no downtime.

```mermaid
flowchart LR
    Dev["Laptop<br/>docker build · push<br/>terraform apply"] -- "push vX.Y.Z" --> AR[("Artifact Registry<br/>hiking-repo")]
    Dev -- "terraform" --> CR
    User["Browser"] -- "HTTPS<br/>*.run.app" --> APP
    subgraph CR["Cloud Run service: ridgeline (0–3 instances)"]
        subgraph INST["Instance (shared localhost)"]
            APP["hiking-app<br/>FastAPI :8000<br/>(ingress)"] -- "localhost:8003/mcp" --> MCP["weather-mcp<br/>sidecar :8003<br/>(not exposed)"]
        end
    end
    AR -- "image" --> CR
    SM[("Secret Manager<br/>OpenAI key")] -- "OPENAI_API_KEY" --> APP
    APP --> OAI["OpenAI API"]
    MCP --> OM["Open-Meteo"]
```

- **One image, two containers:** each instance runs the same image twice, as the
  web app (the only container that receives traffic) and as the weather MCP
  server (a *sidecar* reached over `localhost`, never exposed outside the instance).
- **No secrets in code:** Terraform creates an *empty* Secret Manager secret.
  The OpenAI key is added with `gcloud`, and Cloud Run injects it as
  `OPENAI_API_KEY`, so it never appears in `.tf` files, `terraform.tfvars`,
  Terraform state, the image, or git.
- **Versioned images:** every release is tagged `vX.Y.Z` (never reused), so the
  running version is always known and rollback means redeploying an older tag.
- **Shared state:** Terraform state lives in `gs://ieor4577-fp-tfstate`, so
  every teammate sees the same infrastructure and concurrent applies are locked.
- **Cost and cold starts:** with `run_min_instances = 0` (the default), the
  service scales to zero and costs nothing while idle. The first request after
  an idle period waits while a new instance starts. We measured about **75 s**
  until the app was ready, then about 3.5 s more for the first search to load
  the model and index. Warm requests take 0.1–0.6 s. **For demos and grading,
  set `run_min_instances = 1` and apply ahead of time**, then set it back to `0`
  afterwards, because a warm instance is billed continuously.
- **History:** the first deployment followed the ENG4577 Lab 4 pattern (a
  Compute Engine VM with a startup script). It is preserved on the `docker-gcp`
  branch. Cloud Run replaced it for HTTPS, scale-to-zero cost, and zero-downtime
  releases.

### One-time setup (each teammate)

1. Install `gcloud`, Docker, and Terraform ≥ 1.5.
2. Get access to GCP project `ieor4577-fp`. The project owner adds you in
   *IAM*. **Owner** is simplest for this project, because Terraform creates IAM
   bindings and a service account.
3. Sign in (both are needed: the first for `gcloud`/Docker, the second for
   Terraform):

   ```bash
   gcloud auth login
   gcloud auth application-default login
   gcloud config set project ieor4577-fp
   gcloud auth application-default set-quota-project ieor4577-fp
   gcloud auth configure-docker us-central1-docker.pkg.dev
   ```

4. Create your local settings (git-ignored) and connect to the shared state:

   ```bash
   cd terraform
   cp terraform.tfvars.example terraform.tfvars   # set image_tag to the version to deploy
   terraform init
   ```

### First deploy (from nothing)

Run all commands from `terraform/` unless noted. Read every `plan` before you
`apply` it. Cloud Run can only create the service once the image and a secret
version exist, so the deploy runs in two phases.

```bash
# 1. Registry + secret only
terraform plan -out=a.tfplan \
  -target=google_project_service.services \
  -target=google_artifact_registry_repository.app \
  -target=google_secret_manager_secret.openai_api_key
terraform apply a.tfplan

# 2. Build and push the image (from the repo root). --platform matters on Apple Silicon.
TAG=v0.2.0
IMG=us-central1-docker.pkg.dev/ieor4577-fp/hiking-repo/hiking-advisor:$TAG
docker build --platform linux/amd64 -t "$IMG" .
docker push "$IMG"

# 3. Store the OpenAI key (hidden prompt; stays out of shell history)
read -rsp 'OpenAI key: ' KEY && printf '%s' "$KEY" | \
  gcloud secrets versions add hiking-openai-api-key --data-file=- ; unset KEY

# 4. The Cloud Run service, its identity, and public access
terraform plan -out=b.tfplan
terraform apply b.tfplan          # waits until the first instance passes its health checks
terraform output run_url
```

### Release a new version

1. Bump `version` in `pyproject.toml` and test (`.venv/bin/pytest`).
2. Build and push the image with the **new** tag (step 2 above).
3. Set `image_tag` in `terraform.tfvars` and in `terraform.tfvars.example`.
4. Run `terraform plan -out=b.tfplan`, then `terraform apply b.tfplan`. Cloud
   Run starts a new revision, moves traffic to it once it is healthy, and keeps
   the same URL. There is no downtime.

To roll back, set `image_tag` to an earlier version and apply.

### Debug and tear down

```bash
$(terraform output -raw logs_cmd)   # recent logs from both containers
terraform destroy                   # deletes everything, including the pushed images and the stored key
```

If a deploy fails with *"failed the configured startup probe checks"*, the logs
show which container did not become ready. After `terraform destroy`, the next
deploy starts again at "First deploy".
