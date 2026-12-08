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

## Advanced Academic Research

Open **Academic research** in the dashboard and select an existing project. Choose Quick, Standard, Deep or Advanced academic depth, then optionally set target pages or words. The default 45-page Advanced target is a planning input. The job reports the rendered PDF page count and flags a substantial difference from the requested length.

Academic levels range from secondary school and diploma through HND, undergraduate, postgraduate diploma, master's, doctoral and professional research. The document types include final-year and academic projects, dissertations, theses, proposals, literature reviews, research and seminar papers, case studies, technical and professional reports, and custom documents. The editable outline governs the final structure.

Set the source mix, date range and open-access preference. Choose APA-style, Harvard author–date, IEEE-style numeric, MLA-style author–page or Chicago author–date citations. Formatting uses stored metadata and preserves missing values. The supported reference patterns are basic variants. Check them against the institution's detailed style guide.

The cover form supports local-only identity fields, paper size, font choice, margins, line spacing, alignment and numbering. The PDF defaults to A4 and 12-point Times-Roman at 1.5 spacing. A guidelines preview extracts text from PDF or DOCX for manual review. The local CSV preview calculates row counts, missing values and simple numeric summaries. These previews do not send data to external services or attach datasets to generated reports.

```mermaid
flowchart LR
  A[Project and length budget] --> B[Gemini structured outline]
  B --> C[Outline approval]
  C --> D[Chapter searches and evidence]
  D --> E[Section analysis and writing]
  E --> F[SQLite checkpoints and versions]
  F --> G[Validate references and compile]
  G --> H[PDF and editable DOCX]
  F --> I[Project-scoped retrieval and questions]
```

The worker records completed sections before moving on. Pause or cancel stops work at the next checkpoint. Resume a failed or paused job to retain its completed sections. Edit or regenerate individual sections and review earlier versions. Exports use the latest compiled document. Open the DOCX in Word and update its table-of-contents field. Word and PDF pagination can differ.

Academic jobs require explicit consent and the configured Gemini provider. They use the existing Tavily and OpenAlex adapters and can run without an upload. The estimate counts logical generation calls, excluding internal retries. The ACADEMIC_* settings in .env.example bound pages, words, search and generation calls, estimated tokens and execution time. Keep one worker for the SQLite deployment. Academic jobs share the background thread with other research jobs in that process.

### Academic API

All paths begin at /api/v1/projects/{project_id}/academic-jobs.

| Method and path | Purpose |
| --- | --- |
| POST /estimate | Estimate pages, words and logical calls without provider requests |
| POST /preview/{guidelines or csv} | Inspect bounded file input locally |
| POST / | Queue a configured job with consent |
| GET / and GET /{job_id} | List jobs or inspect outline, checkpoints, sources, usage and versions |
| PUT /{job_id}/outline | Replace the outline while awaiting approval |
| POST /{job_id}/actions/{action} | Approve, replan, pause, resume or cancel |
| PATCH /{job_id}/chapters/{chapter}/sections/{section} | Save revised text, or omit text to regenerate, with the expected version |
| GET /{job_id}/exports/{pdf or docx} | Download the latest completed export |
| POST /{job_id}/ask | Ask a project-scoped question using keyword or semantic retrieval |

Run the complete suite with run_tests.py. The advanced tests use synthetic provider responses and separate databases. The offline 50-page configuration test validates orchestration and reports the actual shorter rendering from limited test evidence. A live long-form run requires separate approval and available provider quota.

This workflow synthesizes secondary evidence. It can surface missing evidence and render a shorter paper. The app does not perform fieldwork or validate the truth of every cited claim. Academic-level formatting is configurable and still requires human review. Full-text retrieval, Excel or interview ingestion, independently verified peer-review classifications, institution-specific compliance, and automated tables and figures remain out of scope for this implementation.

## Neon storage and Render

SQLite and filesystem storage remain the default when running locally. To use Neon, set RESEARCH_DB_BACKEND to postgresql and RESEARCH_STORAGE_BACKEND to neon, then supply the linked branch's DATABASE_URL, DATABASE_URL_UNPOOLED, AWS_ENDPOINT_URL_S3, AWS_REGION, AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY. The app loads .env.local and .env without overriding environment settings. Both files and the .neon link are ignored.

The Python server uses Psycopg 3 and SQLAlchemy with TLS and a small runtime pool. Startup uses the direct URL to create missing tables, including the jobs, history, checkpoints and embedding caches. Existing SQLite rows and uploads stay local. Setting the PostgreSQL backend creates the equivalent schema on Neon and does not transfer existing private research records.

Both Neon buckets in neon.ts are private. Boto3 uses path-style SigV4 requests. Uploaded PDFs go to the uploads bucket. Saved automatic and academic exports go to reports. Postgres keeps object references with the project data. Authenticated routes stream or return the files after checking the project association and workspace authentication. The legacy history export is still rendered on demand. Older local paths and inline report bytes remain readable.

From the linked project root, run npm install and neon deploy to apply the bucket definitions and pull credentials. npm run build checks the existing dependency-free browser scripts and the Neon configuration syntax. Run python setup_project.py before starting Uvicorn. Startup applies the schema and checks that both buckets can be reached when Neon storage is enabled.

The Render blueprint uses the Dockerfile, one instance, the existing health route and automatic deploys disabled. Configure the branch credentials and application password as Render environment secrets. Public activation, including creation of a potentially billed Render service, requires a separate release decision. One worker retains the existing SQLite-compatible job scheduling behavior.
