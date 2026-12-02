# Final project report

The existing AI Research Assistant now includes persisted research jobs, document-only and hybrid report generation, and automatic topic-based research that needs no upload. The original CLI, project and document APIs, summary workflow, document retrieval, interactive agent, history and original PDF export remain available.

## Starting condition and preservation

The initial application already supported project and document management, summarization, retrieval, and a synchronous search-and-synthesis endpoint. The baseline passed 61 pytest cases, 32 legacy checks, and four CLI/API integration checkpoints. Configuration inspection confirmed the selected Gemini model was gemini-3.5-flash-lite. The local credentials and data were kept private.

The verified checkpoint contains a ZIP of the starting source and an SQLite online backup. The backup contained three projects and one document. Development jobs, browser checks and migration tests use isolated databases. Automated tests used mocked providers. The separate, approved acceptance run made live requests in a disposable workspace.

## Implemented changes

- **Jobs and research.** automatic_research.py handles planning, bounded search, evidence normalization, synthesis and job state transitions. api.py exposes starting, polling, cancelling, retrying, indexing and downloading. The worker runs off the API loop and claims work transactionally.
- **Reports and retrieval.** report_service.py builds a cover, report body, page numbers and linked references, with a table of contents for standard and deep reports. report_retrieval.py indexes completed reports and their cited evidence separately from uploaded-document vectors. A validated report and its PDF become visible together.
- **Storage.** The additive tables are automatic_research_jobs, research_project_options and automatic_report_embeddings. A completed PDF is stored as an SQLite BLOB so the report and job completion share one transaction. The project and document table definitions retain existing fields.
- **Providers and security.** llm_service.py adds bounded overload retries and explicit same-provider fallback. research_service.py captures richer source metadata. database.py hides SQL parameter values. api.py adds a declared request length gate and retains shared-workspace authentication. Proxy request rate and body limits are still required for hosting.
- **Dashboard.** web/index.html, web/app.js and web/style.css add mode and depth selection, research consent copy, job controls, actual stage polling, generated report viewing and PDF download. Report follow-up questions are available in the report view.
- **Verification and delivery.** test_automatic_research.py exercises the new workflows offline. test_gemini.py adds transient-overload and quota handling coverage. run_tests.py includes the new suite. Dockerfile and .env.example expose runtime configuration. README.md, LEARNING_GUIDE.md, docs/PORTFOLIO.md and PROJECT_PROGRESS.md document the system and how to demonstrate it.

## Verification and readiness

The final Windows regression run passed 70 pytest cases, 32 legacy checks and four CLI/API integration checkpoints, with zero failures or skips. The pytest-asyncio fixture scope advisory remains.

| Acceptance scenario | Result |
| --- | --- |
| Document-based | Uploaded a fictional field note, generated brief and detailed summaries, built the semantic index, and answered a question using the first page. The report cited the uploaded page and the downloaded PDF opened at three pages. |
| Automatic topic-based | Created a project on AI in healthcare with no upload. The job started automatically, searched Tavily and OpenAlex, cited four retrieved sources, produced a four-page PDF, and answered a follow-up question. |
| Hybrid | Used the fictional note alongside Tavily excerpts and OpenAlex abstracts for a topic on urban shade. The report cited all three source types, the PDF opened at three pages, and follow-up Q&A succeeded. |

The live evaluation used Gemini gemini-3.5-flash-lite, Quick depth, and one query per online source per applicable job. All stored report labels matched the evidence records, and the downloaded PDFs contained the cited external links. The document answer distinguished the reported observation from missing measurements. This was a functional and traceability check on a small sample. Source claims still require independent review.

The [screenshot collection](docs/screenshots/README.md) includes real dashboard results, a page rendered from the downloaded PDF, and the actual stages observed by API polling. The stage image shows a transcript of the observed progression after the runs finished.

The deployment configuration targets a private single-workspace service with one worker, persistent storage, HTTPS and a rate-limiting reverse proxy. The Linux Docker image was built and validated locally after Docker Desktop and WSL 2 became available. The repository has three local milestones and no configured remote. The source and database checkpoint stays private.

## Local persistence and restore validation

On native Windows, setup_project.py and a single Uvicorn worker loaded an isolated data directory on two consecutive starts, then loaded a fresh restore. Each run verified an unauthenticated health check, rejection of unauthenticated project access, and successful authenticated access to the restored projects, document metadata and completed reports.

The SQLite online backup passed integrity and foreign-key checks. The restore retained three projects, two documents, three completed jobs and 18 report embeddings. Copied uploads matched their source SHA-256 hashes, and all three restored report downloads matched the original sample PDFs byte for byte. This validates the application storage and restore procedure on Windows. The Docker checks below exercised the same data contract inside Linux containers.

## Docker validation

The Linux/amd64 image built successfully and ran as appuser. All three research modes completed through the Docker-hosted API using synthetic provider responses. The container generated and served PDFs, accepted follow-up questions, and enforced Basic authentication during the default startup checks. Previous live acceptance provides the external-provider verification.

Two replacement containers reached healthy status with the same named volume. The SQLite backup and copied uploads were restored into a new named volume. A separate container reached healthy status on that volume and served the preserved records and three byte-identical PDF downloads. SQLite integrity and foreign keys, row counts, and the upload hashes were verified during both backup and restore.

Two regression attempts hit existing runner timeouts, first at the 120-second pytest limit and then at the 60-second legacy subprocess limit. The runner now allows 300 seconds per legacy or integration subprocess and 600 seconds for pytest. The final run used the rebuilt Linux image with container networking disabled. It passed 70 pytest cases, 32 legacy checks, and four CLI/API integration checkpoints with zero failures or skips. Pytest reported a Starlette test-client deprecation warning. BuildKit flagged REQUIRE_AUTH as a possible secret. Its embedded value is a boolean flag. Only disposable authentication was supplied at runtime.

The rebuilt image also passed the health and report download checks on the restored volume. See the [Docker captures](docs/screenshots/README.md#local-docker-validation).

## GitHub publication readiness

The local history groups the application and tests, Docker configuration, and documentation with validation screenshots into separate commits. The publication review checked candidate files, the Git index and reachable history for private paths, common credential patterns and exact configured secret values. The screenshot review covered sample project data, provider output and validation transcripts. Local credentials, user data, uploads, backups and raw validation logs are excluded.

The commits use the configured Git author identity, which includes an email address. Confirm its visibility before publishing the history.

## Outstanding work and approvals

- Hosted deployment and any purchase require separate approval. Local Docker validation covered loopback access and disposable volumes.
- Review publication scope and approve pushing the repository and sharing portfolio materials separately.
- The current implementation samples uploaded pages, uses lexical source ranking and provider result order, and records source dates where available. It does not independently verify publisher authority or claim support. Academic full-text ingestion, Unicode font coverage, broad accessibility testing, per-user authorization and distributed job processing remain open.
