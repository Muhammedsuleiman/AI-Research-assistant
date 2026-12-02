# Project progress

The original Windows environment and working Gemini model configuration were retained. No live provider calls were authorized or made during the baseline.

| Phase | Status |
| --- | --- |
| Audit and 1. Preserve existing features | Baseline passed: 61 pytest cases, 32 legacy checks, and four CLI/API integration checkpoints. No failures or skips. Installed pytest-asyncio emitted a fixture scope deprecation warning. |
| 2. Research modes | Implemented. All three modes exercised offline. |
| 3. Automatic research engine | Implemented. Structured plans, evidence metadata, bounded queries, source ranking and citation validation tested offline. Gemini, Tavily and OpenAlex completed the approved live sample runs. |
| 4. Research depth | Quick, standard and deep profiles implemented. Deep uses first-pass coverage to select a follow-up query. |
| 5. Persistent jobs | Implemented and tested for restart expiry, cancellation, retry, duplicate protection and lifecycle execution. |
| 6. Backend API | Implemented. Job, source, report, PDF, index and question endpoints added to OpenAPI. |
| 7. Dashboard | Implemented. Creation, mode selection, project selection, upload UI and research controls exercised locally in Chrome. Provider-backed results captured in Chrome. Observed in-flight stages documented from API polling. |
| 8. PDF reports | Implemented. Cover, page numbers, references and contents for standard/deep. PDF bytes stored with completed jobs. |
| 9. RAG | Document retrieval preserved. Report retrieval and model-specific cache exercised offline. |
| 10. AI reliability | Bounded transient retries, short Retry-After handling and explicit same-provider fallback exercised offline. |
| 11. Security and performance | Secret and storage audit complete for local workspace. Added declared body-size gate and SQL parameter redaction. Hosted rate limits and tenant separation remain open. |
| 12. Automated and functional testing | Offline regression and approved live acceptance completed. See results below. |
| 13. Acceptance scenarios | All three modes passed the bounded live acceptance run on the isolated Windows workspace. |
| 14. Deployment preparation | Docker configuration and hosting notes prepared. Native Windows restart and backup/restore verified. Docker image, container health, named-volume persistence and backup restore verified locally. |
| 15. GitHub documentation | Local Git milestones, publication audit and documentation prepared. Remote publication awaits approval. |
| 16. Portfolio materials | Drafts and the screenshot collection include live provider results, a downloaded PDF and supporting verification evidence. |
| 17. Learning guide | Drafted with code walkthroughs and exercises. |
| 18. Final report | Prepared. Live acceptance recorded. Native and Docker backup and restore verified. Hosted deployment remains pending. |

## Audit

- FastAPI and the console share the SQLite repository. Existing tables cover projects, documents, research history, and document embeddings.
- The original suite covers project CRUD and persistence, PDF checks and extraction, duplicate detection, page references, chunking, summary request handling, document Q&A and embedding cache, research agent, PDF export, and access checks. Provider tests use mocks.
- The dashboard uses direct same-origin API calls. The existing research action is synchronous. Research history, PDF export and document-only retrieval exist, but topic-driven background jobs and a generated report library are absent.
- Existing Basic authentication covers a shared workspace. Public deployment still requires TLS and suitable usage controls. The PDF upload size check currently occurs after multipart parsing.
- No Git commits or remote were found. Filename-only secret-pattern scans reported no matching tracked or publishable paths. The local environment, databases, legacy exports, uploads and virtual environments are ignored.
- Verified local code ZIP and SQLite online backup at `data/checkpoint-20261202-093103/`. The backup passed SQLite integrity checking and contained three projects and one document. Keep the checkpoint private.

## Verification and remaining gates

- The final run of the requested Windows test command passed 70 pytest cases, 32 legacy checks, and four CLI/API integration checkpoints, with zero failures and skips. The installed pytest-asyncio plugin still emitted its fixture scope advisory.
- A read-only integrity and record comparison confirmed that the original project, document and history rows match the pre-development backup.

- The browser smoke check used a disposable database with provider credentials unset. It created a sample project, verified that selecting the automatic mode enabled auto-start, and opened the dashboard, upload panel, research controls and Swagger. See [screenshots](docs/screenshots/README.md).
- Deployment guidance covers persistent storage, authentication, and proxy limits. Docker Desktop and WSL 2 are now available on this Windows environment.
- Hosted deployment and GitHub publication require separate approval.
- Academic full-text ingestion, independent source authority verification, broader PDF glyph coverage, mobile and assistive-technology acceptance, and multi-user authorization remain open. The application is suitable for a private single-workspace evaluation.

## Approved live acceptance

One quick run per mode used a disposable database. Gemini generation used gemini-3.5-flash-lite. Automatic and hybrid research each issued one Tavily query and one OpenAlex query. The document run used a locally generated fictional field note and issued no search queries.

| Mode | Live result |
| --- | --- |
| Document | Upload and both summaries returned HTTP 200/201. Semantic indexing and page-grounded Q&A succeeded. The cited PDF opened at three pages. |
| Automatic | Project creation queued a healthcare research job without an upload. It completed with four cited sources, covering Tavily excerpts and an OpenAlex abstract. The four-page PDF and report Q&A succeeded. |
| Hybrid | An uploaded page, Tavily excerpts and OpenAlex abstracts were cited together. The three-page PDF and report Q&A succeeded. |

All three stored citation sets match the report labels, and every cited external URL appeared as a clickable link in its PDF. This checks traceability for the sample outputs. The research claims have not undergone independent fact-checking. Polling recorded real in-flight statuses. The screenshot album uses a labeled transcript for those statuses because the dashboard captures were taken after the jobs completed.

The post-acceptance Windows regression run again passed 70 pytest cases, 32 legacy checks and four CLI/API integration checkpoints. No provider requests were made by the regression suite.

## Local deployment validation

- The earlier validation attempt was blocked by the missing container runtime. After Docker Desktop and WSL 2 became available, the Linux image built locally and ran as appuser.
- Used native Python and Uvicorn with one worker, Basic authentication required, and a disposable RESEARCH_DATA_DIR populated from the approved acceptance workspace. The application passed health and authentication checks on two starts using the same directory and on one start using a freshly restored directory.
- The SQLite online backup passed integrity and foreign-key checks. The restored database contained three projects, two documents, three completed research jobs and 18 report embeddings. Uploaded files matched by SHA-256, and all three PDFs downloaded through the authenticated API matched the acceptance PDFs byte for byte.
- The validation used local files and loopback HTTP. No provider requests, public deployment or GitHub push took place.

### Docker validation

- Verified the Linux/amd64 build and ran the three research modes sequentially inside one container using synthetic Gemini, Tavily and OpenAlex responses. Document mode covered summaries and page-grounded retrieval. Automatic mode started without an upload. Hybrid mode cited all three source types. All modes downloaded a PDF and answered a semantic follow-up question.
- Started two replacement containers with the original named volume using the image's default startup and health check. Each reached healthy status and served the saved projects, document metadata, completed jobs and byte-identical PDFs behind Basic authentication.
- Backed up SQLite and the uploaded files from the stopped container's named volume. Validated SQLite integrity, foreign keys, row counts and upload SHA-256 hashes during backup and restore. A third normal container reached healthy status from a freshly restored named volume and served the same reports.
- Two container regression attempts hit runner deadlines. The first hit the 120-second pytest limit and the next hit a 60-second legacy subprocess limit. The runner now allows 300 seconds per legacy or integration subprocess and 600 seconds for pytest. The rebuilt Linux image passed all 70 pytest cases, 32 legacy checks and four CLI/API integration checkpoints with no failures or skips. Starlette emitted one test-client deprecation warning. BuildKit flagged the boolean REQUIRE_AUTH setting as a potential secret. The image contains a flag, and the validation supplied only a disposable password at runtime.

- The rebuilt image also passed the health and report download checks on the restored volume. See the [Docker captures](docs/screenshots/README.md#local-docker-validation).

## GitHub publication preparation

- Reviewed the initial index, reachable history and all 66 publication candidates. Scanned candidate and staged content for common credential patterns and exact configured secret values without printing them. Reviewed all 23 screenshots for private material.
- Checked that local environment files, SQLite databases, uploads, backups, legacy exports, virtual environments, IDE metadata and validation logs are excluded. The example environment file contains placeholder credentials.
- Created local milestones for the research application and regression suite, Docker packaging, and documentation with verification evidence. Git uses the configured local author identity. Review author email visibility before a public push.
- No remote was configured. Public deployment and GitHub publishing remain separate approval steps.
