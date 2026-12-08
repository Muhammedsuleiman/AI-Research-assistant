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
| 14. Deployment | Native Windows and Docker persistence and restore verified. The Render Free deployment passed hosted health, authentication, and Neon connectivity checks. See [Render deployment](#render-deployment). |
| 15. GitHub documentation | Publication audit completed and the verified Neon integration and Render blueprint were pushed to GitHub. This deployment record is local. |
| 16. Portfolio materials | Drafts and the screenshot collection include live provider results, a downloaded PDF and supporting verification evidence. |
| 17. Learning guide | Drafted with code walkthroughs and exercises. |
| 18. Final report | Records live acceptance, native and Docker backup and restore, and hosted Render verification. |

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
- The initial GitHub publication and Render deployment were approved and completed. Future pushes, deployments, and paid plan changes require approval.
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

## Advanced academic research implementation plan

1. Verify the existing Windows regression baseline and back up SQLite. Reuse the project repository, provider clients, job worker and document tools.
2. Add an isolated academic workflow with validated configuration, outline approval and per-section checkpoints. Keep existing routes and depth values compatible.
3. Implement chapter-scoped evidence collection, integrity checks, deterministic citations, and editable DOCX and paginated PDF exports.
4. Connect dashboard job controls, outline and chapter review, downloads and evidence questions.
5. Verify the full pipeline with mocked providers and isolated storage. Record live acceptance and advanced input limitations separately.

### Academic implementation and offline acceptance

- The original Windows baseline passed 70 pytest cases, 32 legacy checks and four CLI/API integration checkpoints. Before adding the academic schema, a SQLite online backup passed integrity checking in the ignored academic checkpoint directory.
- Academic jobs use the existing worker and provider clients. The new workflow stores an editable plan, chapter evidence, search and generation usage, and versioned sections. PDF and editable DOCX exports share the same compiled content. The existing document, automatic and hybrid endpoints do not change.
- Chrome verified the real dashboard with mocked providers, including resource estimation, outline approval, a completed job and the chapter editor.
- The 50-page acceptance configuration passed offline without an upload. A sparse fixture exercised the length shortfall, while a synthetic layout load rendered 45 PDF pages and 14,700 words across 20 sections. The synthetic load verifies orchestration and pagination. Evidence quality and live provider behavior still require a separately approved acceptance run.
- The current implementation approximates the five citation conventions and records actual PDF pagination. It provides local guideline and CSV previews. XLSX and primary-data ingestion, academic full-text discovery, complete style compliance, evidence-driven length revision, independent semantic review and export version history remain open.

The complete post-change Windows suite passed 77 pytest cases, 32 legacy checks and four CLI/API integration checkpoints, with zero failures and skips. The existing pytest-asyncio fixture-scope advisory appeared. The original project, document and history records still match the pre-change SQLite backup.

### Bounded live academic acceptance

- Ran one isolated job on defensive AI in cybersecurity. The run used six Gemini attempts, one Tavily search and one OpenAlex search. Provider fallback and automatic retries were disabled. The job recorded 18,449 estimated input tokens and 12,000 requested output tokens before the provider adapter's thinking allowance.
- Gemini produced two outlines that failed validation. A reviewed one-section outline allowed the same job to continue. Analysis survived a token-budget stop, and an uncited or misformatted draft was blocked by validation. Remaining requests were shortened within the original caps.
- The job completed with a five-page, 64-word PDF and an editable DOCX. Reviewing the draft against retrieved excerpts found that grouped evidence IDs had bypassed the compiler and one claim overstated the support. Updated the compiler to validate grouped IDs and reject unknown group members.
- Preserved the original outputs. Offline review narrowed the claims and compiled a five-page, 77-word PDF and editable DOCX citing one Tavily web excerpt and one OpenAlex academic abstract. Confirmed matching stored evidence, valid source metadata, both clickable PDF links, editable DOCX paragraphs, reference URLs and the Word TOC field. Microsoft Word layout and full-text claim verification remain open.
- This run verified live evidence retrieval, short-form synthesis and exports with recovery and review. Unassisted Gemini outline generation and a live long-form report remain unverified. No additional provider calls were made to rebuild the reviewed files.

The final Windows regression passed 79 pytest cases, 32 legacy checks and four CLI/API integration checkpoints, with zero failures or skips. The existing pytest-asyncio fixture-scope advisory appeared.

### Gemini structured outline follow-up

- Academic planning now requests Gemini's structured JSON response with a schema derived from the outline models. The request schema bounds chapter count, sections per chapter and words per section. The app parses and validates returned JSON before saving it, then fits the combined chapter sections to the remaining generation budget.
- A mocked HTTP regression drives a complete six-call academic job through the real Gemini adapter, including split JSON response parts and a valid response whose aggregate section count exceeds the job budget. It verifies automatic completion without a manual outline. Other tests retain the malformed-response recovery coverage.
- The implementation and regression checks ran offline. The separately approved live check is recorded below.

The complete Windows regression suite passed 80 pytest cases, 32 legacy checks and four CLI/API integration checkpoints with zero failures or skips.

**Live structured-outline verification passed.** One approved Gemini request using gemini-3.5-flash-lite returned HTTP 200. The raw response passed Pydantic outline validation without manual changes. The application saved two chapters and two sections within the configured limit and reached awaiting_outline_approval. The isolated job stopped at that stage. Retries, fallback and source searches were disabled. No push or deployment occurred.

### Live continuation of the validated outline

Approved the saved two-chapter outline unchanged and continued the same isolated job. There was no replanning, manual recovery, or provider fallback. The continuation used two Tavily searches, two OpenAlex searches and two Gemini requests, within the configured limit. Gemini returned HTTP 200 for the first section-writing request, but the adapter reported an invalid or blocked response. The job ended in failed status before saving any section. The precise response failure was not established.

The job retained ten sources and one evidence-analysis checkpoint for the first chapter. Both export routes returned HTTP 409. There was no completed draft to audit for citation support and no PDF or DOCX to verify for this run. No further live calls, push, or deployment took place.

### Offline Gemini diagnostics and search allocation

Gemini generation now reports fixed diagnostic messages for blocked prompts or candidates, missing candidates, empty output, malformed responses, token truncation and other incomplete responses. The diagnostics omit provider-supplied text, prompts, research evidence and credentials.

Academic jobs divide the remaining search budget across chapters and interleave enabled search providers. Each chapter's search ceiling is checkpointed to preserve the allocation after an interruption. Mocked regression coverage verified that a four-request budget collected web and academic evidence for both chapters.

The complete Windows suite passed 88 pytest cases, 32 legacy checks and four CLI/API integration checkpoints, with zero failures or skips. Live provider verification remains subject to approval. No live provider calls, push or deployment occurred.

### Fresh live acceptance with balanced chapter searches

The approved isolated job completed without manual recovery. Gemini produced a validated two-chapter outline, which was approved unchanged. The job used six Gemini calls, two Tavily searches and two OpenAlex searches, with retries and fallback disabled. Each chapter received eight evidence records: four web excerpts and four academic abstracts.

The eight-page request rendered a seven-page PDF with 712 generated words and six cited references. All citation IDs resolved to evidence from their own chapter. The PDF contained the reference links, and the DOCX package parsed successfully and contained editable paragraphs, the reference URLs and a Word contents field.

Review against the stored excerpts found that chapter one's draft emphasized evaluation gaps despite its analyst-oversight outline. The abstract repeated chapter material, and some broad claims exceeded the supporting excerpts. The run passed workflow, evidence allocation, citation traceability and export checks. Academic content quality still needs review, and Word layout was not tested. The original live outputs were preserved in the ignored validation directory. No push or deployment occurred.

### Offline academic report quality checks

Section prompts now bind writing to the approved chapter and section objective and ask for citations on the supported sentence. Export screening withholds paragraphs that strongly match a different chapter. It preserves the saved draft for review. Abstract compilation retains at most one concise paragraph, removes text that repeats chapter wording, and uses a neutral fallback when no suitable text remains.

The reviewer flags sentences with missing citations, numbers absent from cited excerpts, broad or causal language that exceeds the wording found in an excerpt, and low vocabulary overlap with cited evidence. The dashboard exposes flagged text and the exports identify the affected sections. These rules are screening heuristics and can miss unsupported paraphrases or flag valid claims. Human review remains necessary.

An offline recompile of the saved live draft withheld an outline-drift paragraph, removed repeated chapter material from the abstract, and flagged an overbroad claim and missing sentence-level citations. It produced a six-page PDF and editable DOCX with five remaining references. Original live artifacts were retained. The complete Windows regression passed 90 pytest cases, 32 legacy checks and four integration checkpoints. No provider calls, push or deployment occurred.

### Live report-quality acceptance

The isolated two-chapter job completed with six Gemini requests, two Tavily searches and two OpenAlex searches. Retries and fallback were disabled. Both chapters received four web excerpts and four academic abstracts. The exported report contained 390 words, six PDF pages against an eight-page target, and five references. The exported citations resolved to stored chapter evidence, the PDF contained clickable reference URLs, and the editable DOCX package and reference URLs passed validation.

The abstract was a single original paragraph with no repeated chapter block. Chapter alignment did not pass editorial review. Chapter one was assigned analyst supervision and governance, but the draft primarily discussed evaluation limitations and the exporter retained it. The screen withheld a chapter-two paragraph that overlaps with oversight topics, although its discussion of evaluation metrics and workload was relevant to chapter two. This shows both a missed drift and an overly aggressive exclusion.

Claim review confirmed that the cited excerpts contained the reported 40% remediation-time reduction and the 94.75% accuracy figure for a synthetic split. Those findings apply to their respective studies. Some wider conclusions, especially the abstract's assertion that analysts ensure false-positive filtering, exceed what the excerpts establish. The screen flagged one uncited chapter-two sentence and did not flag the abstract assertion. Citation traceability and export integrity passed. Chapter alignment and claim screening remain incomplete. Artifacts remain in the ignored local validation directory. Nothing was pushed or deployed.

### Offline quality review follow-up

The outline screen now compares generated headings and paragraphs against the approved chapter's distinctive terms. Review findings preserve all draft prose in PDF and DOCX and leave the stored draft unchanged. The abstract repetition guard remains active. The retained abstract's substantive sentences are screened against individual excerpts cited in the body. The dashboard displays abstract findings, and both exports identify the abstract as a review location when flagged. Vocabulary, numbers and scope checks are screening heuristics and still require editorial review.

The saved live draft replay flagged the previously missed Chapter 1 heading, preserved the Chapter 2 passage about analyst workloads, and flagged the abstract's unsupported false-positive assurance. The offline exports had six PDF pages and seven references. Full Windows regression passed 91 pytest cases, 32 legacy checks and four integration checkpoints. No provider calls, push or deployment occurred.

### Fresh live retest of non-destructive quality screening

The approved isolated job used five Gemini calls and four searches, with retries and fallback disabled. Both chapters collected web and academic evidence. Chapter one saved successfully. Chapter two failed citation validation with missing or unknown evidence IDs. The job stopped without using its sixth Gemini call and preserved its checkpoints.

Running the offline reviewer on the saved first section flagged outline drift and returned the text unchanged. The failed run never generated an abstract or compiled a document. Both export endpoints returned HTTP 409. Live abstract screening and preservation in the compiled exports were therefore unverified in this run. The earlier offline replay still covers those checks. No additional live calls, push or deployment occurred.

### Offline section citation fix

Gemini now writes academic sections as structured prose passages with required citation IDs selected from that chapter's evidence. The application independently validates those IDs and renders bracketed citations. Missing or unknown IDs fail before saving the section. The app keeps previously completed sections and evidence-analysis checkpoints for resume. This change adds no generation call to the normal workflow.

Mocked tests reproduced both a missing ID and an unknown ID in Chapter 2. Each verified that Chapter 1 stayed saved unchanged, the failed section was not saved, and a resume with a valid response completed without regenerating Chapter 1. The full Windows suite passed 93 pytest cases, 32 legacy checks and four CLI/API integration checkpoints. Live verification of structured section writing requires separate approval. No live calls, push or deployment occurred.

### Fresh live verification of structured section citations

The approved isolated job used three Gemini calls and two searches, within the six-call and four-search caps. Retries and fallback were disabled. The structured outline passed, the first chapter collected seven evidence records (four web excerpts and three academic abstracts), and its evidence analysis was saved. Gemini returned HTTP 400 on the first structured section-writing request. The provider's reason was not captured, so the precise cause of the rejected request remains unknown.

The job stopped before saving a draft or reaching Chapter 2. SQLite integrity and foreign-key checks passed, and both export endpoints correctly returned HTTP 409 for the incomplete job. Chapter 2 citation validation and live PDF/DOCX exports remain unverified for the structured section-writing path. The mocked citation and checkpoint regressions remain the verified baseline for that path. No additional live calls, push or deployment occurred.

### Academic extension publication checkpoint

The publication audit scanned all source and documentation candidates and reachable history for private files, known credential patterns and exact configured secret values. The isolated live runs, raw provider artifacts, backups and logs remain in ignored storage. The committed academic extension includes mocked regression coverage and sample dashboard images. The latest live result remains the HTTP 400 rejection on the first structured section-writing request.

## Neon integration and Render preparation

The application now supports an explicit PostgreSQL backend with Psycopg and retains SQLite and local files by default. Its existing schema can be initialized in PostgreSQL over the direct connection without changing local research records. A read-only comparison against the verified SQLite backup confirmed that the original project, document and history rows are unchanged.

The Neon configuration declares private uploads and reports buckets. The S3 adapter stores new PDFs and completed automatic and academic exports in those buckets, and the project-scoped API retrieves them using database references. Provider and app credentials remain environment variables. The Render Docker blueprint disables automatic deployment.

Neon CLI 9.12.4 installed. The requested production link was written offline. Initial npm registry and dependency resolution failures were recovered, and npm run build passed. Importing neon.ts confirmed both bucket declarations are private. The app ran on disposable PostgreSQL and returned HTTP 200 for /health and /dashboard, and a synthetic PDF round-tripped through the app. The complete Windows regression passed 98 pytest cases, 32 legacy checks and four integration checkpoints, including mocked authenticated object upload/download and SDK bucket checks.

Neon deploy still requires the user's browser sign-in. The production PostgreSQL connection, actual bucket existence and live S3 round trip remain unverified. No existing research data was transferred, and no push or public Render deployment occurred.

### Neon authentication retry

The user reported a successful browser sign-in. The retry of neon deploy from the project shell still reported that DEFAULT had no stored credential. The CLI profile list in that shell showed only DEFAULT with no authenticated account. No production database or object storage variables were pulled, so production PostgreSQL, bucket privacy and the live file round trip remain unverified. No push or public deployment occurred.

### Neon production connectivity verified

The PyCharm terminal could not resolve Neon because the CLI was installed in the agent's Node runtime. The agent CLI completed browser sign-in for DEFAULT. Neon deploy succeeded on the linked production branch, found the branch already matched neon.ts, and pulled the PostgreSQL and S3 settings into the ignored .env file. Neon bucket list confirmed that uploads and reports both exist with private access.

The loopback smoke test initialized the production PostgreSQL schema additively and passed SELECT 1. It uploaded a disposable PDF through the FastAPI route and downloaded exactly the same bytes. It verified byte-identical downloads of a stored report PDF and an editable DOCX. Unsigned reads returned HTTP 403 in both buckets, and unauthenticated app downloads returned HTTP 401. The test disabled the background worker and used synthetic files without external AI calls. It removed its own records and objects after verification.

An initial harness attempt passed the service checks but failed to remove a locked local log on Windows. The corrected harness shut down cleanly and all checks passed. Local SQLite research records still match the verified backup. No private local data was transferred. No GitHub push or public Render deployment occurred.

## Render deployment

Render reported commit `2b22e46` on `main` as `live`. The Docker web service uses one Free instance in Ohio with auto-deploy disabled. [Open the deployed dashboard](https://ai-research-assistant-m013.onrender.com/dashboard).

- Public `GET /health` returned HTTP 200 with `status: healthy`.
- `GET /dashboard` and `GET /api/v1/projects` returned HTTP 401 without credentials and HTTP 200 with valid credentials. The authenticated projects API returned the expected list response.
- Startup logs confirmed the Neon PostgreSQL schema was ready and the private `uploads` and `reports` buckets were reachable. The five local Neon integration tests passed. PDF and DOCX byte-for-byte downloads were verified earlier in the loopback Neon smoke test. The hosted smoke check covered startup and read access.

Render Free can spin down after 15 minutes without incoming traffic and can take about a minute to restart. Spin-downs and platform restarts can interrupt research jobs. The service runs on a single instance with ephemeral disk storage, so durable records and artifacts use Neon. Free instance hours, build minutes, and bandwidth are subject to workspace limits. High outbound traffic to external services can also lead to suspension. [Render Free web service limits](https://render.com/docs/free#free-web-services).

The deployment check made no AI or search provider requests. The documentation update was kept local.
