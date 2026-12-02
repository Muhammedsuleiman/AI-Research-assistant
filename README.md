# AI Research Assistant

A FastAPI research workspace by Muhammad Suleiman. Research often starts with a mix of PDFs, web pages, and academic records. This application organizes those inputs by project and produces reports with source references and reusable evidence.

| Mode | Workflow |
| --- | --- |
| Document-based | Upload text-based PDFs, generate summaries, search by meaning or keyword, ask page-grounded questions, and generate a report. |
| Automatic topic-based | Enter a topic and objectives. A background job plans queries, retrieves Tavily web excerpts and OpenAlex academic records or abstracts, synthesizes a cited report, and saves a downloadable PDF. |
| Hybrid | Combine uploaded page excerpts, external evidence, and a prior AI-assisted report where available. Report sources are labeled by origin. |

Projects, jobs, saved findings, source metadata, report PDFs and embedding caches persist in SQLite. Uploaded PDFs stay in the data directory. The dashboard serves directly from FastAPI and uses HTML, CSS and JavaScript.

[Application screenshots](docs/screenshots/README.md) ? [Learning guide](LEARNING_GUIDE.md) ? [Project report](FINAL_PROJECT_REPORT.md)

## Architecture

```mermaid
flowchart LR
    Browser["Dashboard and Swagger"] --> API["FastAPI"]
    CLI["Console"] --> Repo["SQLite repository"]
    API --> Repo
    Repo --> DB[("SQLite")]
    Repo --> Files["Uploaded PDFs"]
    API --> Queue["Job worker"]
    Queue --> DB
    Queue --> Search["Tavily and OpenAlex"]
    Queue --> LLM["Configured AI provider"]
    Queue --> PDF["ReportLab PDF"]
    PDF --> DB
    API --> RAG["Document and report retrieval"]
    RAG --> DB
    RAG --> LLM
```

A job stores a snapshot of its title, topic and objectives. The worker validates a JSON plan, runs bounded searches, deduplicates evidence and gives each source a stable identifier and a local citation label. The report becomes available after the citation check, PDF render and completion update succeed. Report retrieval draws on output text and the sources cited in that report. Document retrieval chunks pages separately. Both caches namespace embeddings by provider and model.

| Files | Responsibility |
| --- | --- |
| api.py, web/ | HTTP routes, authentication middleware, dashboard and live job polling |
| database.py, sqlite_repository.py, setup_project.py | Schema, transactions, project/document storage and initialization |
| automatic_research.py, research_service.py | Job lifecycle, research planning, search, citations and original research routes |
| llm_service.py, report_retrieval.py, text_processor.py | Provider calls, semantic retrieval, chunking and follow-up answers |
| pdf_processor.py, report_service.py | PDF validation, extraction and rendering |
| main.py, models.py, storage.py, document_manager.py | Console, domain model and legacy JSON support |
| run_tests.py, test_*.py | Offline regression and integration tests |

## Run locally on Windows

Use Python 3.13. In a fresh environment install the packages from requirements.txt. Keep a working existing virtual environment, especially a pure-Python SQLAlchemy install required by Windows Application Control. For a fresh pure-Python install, set DISABLE_SQLALCHEMY_CEXT=1 before building SQLAlchemy from source.

```powershell
.\.venv313\Scripts\python.exe setup_project.py
.\.venv313\Scripts\python.exe run_tests.py
.\.venv313\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Open the dashboard at http://127.0.0.1:8000/dashboard and Swagger at http://127.0.0.1:8000/docs. Running setup on an existing installation preserves the SQLite records. Back up the database and uploads together before upgrading. Keep any legacy JSON exports private.

Keep local credentials in the ignored .env file. See .env.example for supported settings. Gemini is the default provider with gemini-3.5-flash-lite for generation. OpenAI requires explicit configuration. An optional Gemini fallback stays on the same provider. Tavily needs its own key. Use an OpenAlex key appropriate for your account. Starting AI work can send topics, questions and source excerpts to the configured services. Review their terms and account quotas before sending sensitive material.

## API examples

The research mode, depth and source preferences are optional for the original project-create request. To create and queue a topic project together, send this JSON to POST /api/v1/projects.

```json
{
  "title": "Healthcare research",
  "topic": "Artificial intelligence in healthcare",
  "description": "Compare evidence for benefits and adoption barriers.",
  "research": {"mode": "automatic", "depth": "standard", "web": true, "academic": true},
  "auto_start": true
}
```

| Method and path under /api/v1/projects/{project_id} | Use |
| --- | --- |
| POST /research-jobs | Start a research job |
| GET /research-jobs | List recent jobs and report availability |
| GET /research-jobs/{job_id} | Read progress, searches, sources and findings |
| POST /research-jobs/{job_id}/cancel | Cancel research cooperatively |
| POST /research-jobs/{job_id}/retry | Queue a new attempt |
| GET /research-jobs/{job_id}/pdf | Download a completed PDF |
| POST /research-jobs/{job_id}/index | Build or reuse an embedding index |
| POST /research-jobs/{job_id}/ask | Ask about a report using semantic or keyword retrieval |

## Testing and deployment

Run run_tests.py for legacy checks, isolated CLI/API integration and pytest. The final Windows run passed 70 pytest cases, 32 legacy checks and four CLI/API integration checkpoints. The tests use temporary storage and mock provider responses. [Development progress](PROJECT_PROGRESS.md)

For a private deployment, use one replica and one Uvicorn worker, a persistent volume, HTTPS, Basic authentication, proxy body limits and request rate limits. Docker uses /app/data by default. Set RESEARCH_DATA_DIR to the actual volume mount if it differs. Back up the volume, including uploads and the SQLite database, and test restoring a copy. Apply account-level quota limits to external providers.

```powershell
docker build -t research-assistant .
docker volume create research-data
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env -e REQUIRE_AUTH=1 -v research-data:/app/data research-assistant
```

Set a strong APP_PASSWORD and use /health for liveness monitoring. The Basic credentials grant access to the entire workspace. Use an isolated demo workspace for any external audience. The local Linux image, health check, named-volume persistence and backup restore passed under Docker Desktop. Hosted deployment requires its own validation.

- Render supports persistent disks on paid services. Its free web services use ephemeral filesystems and can spin down. [Render free services](https://render.com/docs/free) · [Render persistent disks](https://render.com/docs/disks)
- Railway documents persistent volumes and usage-based billing. Its Free tier is for experimentation with a small credit and volume allowance. The Hobby plan starts at $5/month and charges for usage above that amount. [Railway pricing](https://docs.railway.com/pricing) · [Railway volumes](https://docs.railway.com/volumes/reference)

## Limitations

- The worker uses an execution deadline and cooperative cancellation. An in-flight request can finish before the next check. After a restart, a claimed job becomes retryable after its deadline.
- Search primarily uses web excerpts and academic abstracts or metadata. Linked open-access papers require separate reading. Citation checks confirm the labels correspond to stored evidence. Review the evidence to assess whether it supports the claims.
- PDF extraction requires selectable text. The app has no OCR. The built-in report fonts cover a limited range of Unicode glyphs.
- Semantic retrieval uses linear cosine similarity. Completed report evidence is immutable, so model changes create another embedding cache. A report index can be created explicitly or on the first semantic question.
- The app is a single-workspace deployment. Individual PDF deletion, per-user tenancy and distributed rate limiting are future enhancements.
