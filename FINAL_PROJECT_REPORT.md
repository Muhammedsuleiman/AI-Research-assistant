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

The application is deployed as an authenticated single-workspace service on Render over HTTPS, with one worker and durable storage in Neon. The Linux Docker image was built and validated locally after Docker Desktop and WSL 2 became available. The Neon integration and Render blueprint were published to GitHub. The source and database checkpoint stays private. See [Render deployment verification](#render-deployment-verification) for the hosted results and service limits.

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

The commits use the configured Git author identity, which includes an email address. The approved Neon integration was published in commit `2b22e46`. [GitHub repository](https://github.com/Muhammedsuleiman/AI-Research-assistant).

## Outstanding work and approvals

- Further pushes, deployments, paid plan changes, and public sharing of portfolio materials require separate approval.
- The current implementation samples uploaded pages, uses lexical source ranking and provider result order, and records source dates where available. It does not independently verify publisher authority or claim support. Academic full-text ingestion, Unicode font coverage, broad accessibility testing, per-user authorization and distributed job processing remain open.

## Advanced academic research extension

The advanced workflow adds a separate academic queue without changing the original research modes. It uses two additive SQLite tables, one for jobs and checkpointed section versions and one for project-scoped report embeddings. Plans, usage, evidence, section histories, and export bytes are associated with the existing project. A pre-change SQLite backup passed integrity checking.

The dashboard supports depth and length estimates, academic level and report type, cover and formatting settings, research source preferences, outline review, section editing and regeneration, version history, PDF and DOCX downloads, and evidence questions. PDF and DOCX share one compiled content representation. ReportLab produces the PDF, and Python's standard library builds the editable Word package. No package was added.

The initial Windows baseline passed 70 pytest cases, 32 legacy checks and four CLI/API integration checkpoints. The offline academic acceptance configures a 50-page undergraduate final-year project on the impact of AI on cybersecurity and follows the complete plan-to-exports pipeline. Its synthetic evidence intentionally produces a shorter report. Live 40–50-page quality, evidence support and Microsoft Word rendering remain unverified and require separate approval or environment access.

Remaining gaps include dedicated XLSX and primary research ingestion, full-text academic retrieval, automatic citation style compliance checks, versioned export files, Roman front matter, tables and figures, semantic contradiction review, and evidence-backed length expansion. Guideline extraction and deterministic CSV profiles are local previews. No external provider calls or public release occurred during academic development.

The complete post-change Windows suite passed 77 pytest cases, 32 legacy checks and four CLI/API integration checkpoints, with zero failures and skips. The existing pytest-asyncio fixture-scope advisory appeared. The original project, document and history records still match the pre-change SQLite backup.

The separate synthetic layout load produced a 45-page PDF and 14,700 words across 20 sections. The Word package contained editable paragraph text. See the [academic dashboard screenshots](docs/screenshots/README.md#advanced-academic-research).

## Live academic acceptance follow-up

One approved, isolated job researched defensive AI for security alert triage. It used six Gemini requests, one Tavily request and one OpenAlex request. Two model-generated outlines failed validation. The same job continued with a reviewed one-section outline, retained its collected evidence and analysis through recovery, and completed after the generation request was narrowed. The original export rendered five pages with 64 words. The page target was eight.

The citation audit found that bracketed groups had bypassed the compiler's single-ID validation. The IDs in the draft were present in stored evidence, but an assertion about reducing adversarial vulnerabilities exceeded what the available excerpts supported. Grouped ID validation and an outline recovery route were added. The original live draft and exports were retained for comparison.

The reviewed offline recompile produced a five-page, 77-word PDF and editable DOCX. Two cited references matched the stored web excerpt and academic abstract. Both hyperlinks were present in the PDF. The DOCX package and its XML parsed successfully, and it contained the editable paragraphs, both source URLs and a Word contents field. The review checked the claims against available excerpts, not against full-text academic material. Live unassisted outline generation, live long-form output and Word layout remain unverified.

The local artifacts are held under the ignored academic validation directory. There was no public deployment or publication.

The final Windows regression passed 79 pytest cases, 32 legacy checks and four CLI/API integration checkpoints, with zero failures or skips.

## Validated-outline live continuation

The saved structured Gemini outline passed validation and was approved as generated. The same job then attempted the full research phase without manual recovery. The approved continuation used two Tavily searches, two OpenAlex searches, and two Gemini calls. The four searches succeeded and yielded ten first-chapter evidence records. One evidence analysis was saved. The next Gemini call returned HTTP 200, but the adapter reported an invalid or blocked response during first-section writing. The run stopped without establishing the precise provider failure.

The outline, evidence, and analysis remained stored. No section was saved, and both export endpoints correctly returned HTTP 409. Citation and export acceptance for a live run without manual recovery therefore remains open. The earlier manually reviewed export remains a separate result.

### Offline Gemini diagnostics and search allocation

Gemini generation now reports fixed diagnostic messages for blocked prompts or candidates, missing candidates, empty output, malformed responses, token truncation and other incomplete responses. The diagnostics omit provider-supplied text, prompts, research evidence and credentials.

Academic jobs divide the remaining search budget across chapters and interleave enabled search providers. Each chapter's search ceiling is checkpointed to preserve the allocation after an interruption. Mocked regression coverage verified that a four-request budget collected web and academic evidence for both chapters.

The complete Windows suite passed 88 pytest cases, 32 legacy checks and four CLI/API integration checkpoints, with zero failures or skips. Live provider verification remains subject to approval. No live provider calls, push or deployment occurred.

## Fresh live acceptance after diagnostic and search allocation changes

The approved job completed end to end without manual recovery. The app saved and approved the generated two-chapter outline without edits, allocated one Tavily and one OpenAlex request to each chapter, saved both drafts, and compiled PDF and DOCX. The run stayed within six Gemini calls and four searches. Retries and fallback were disabled. Each chapter received four web excerpts and four academic abstracts.

The completed report rendered seven PDF pages against an eight-page target. It contained 712 generated words and six cited references. Citation IDs matched each chapter's stored evidence and the PDF included clickable reference URLs. The DOCX was a valid Open XML package with editable paragraphs, source URLs and a Word contents field. The document was not opened in desktop Word.

The content review found weaker alignment between the first draft and its analyst-oversight outline, repeated chapter material in the abstract and broad claims requiring stronger evidence. The result verifies workflow completion, balanced retrieval, reference traceability and export integrity. Academic claim support and editorial quality still require human review. The unchanged live artifacts remain in the ignored validation directory. Nothing was pushed or deployed.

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

## Academic publication checkpoint

The academic changes and documentation were prepared for GitHub publication with the latest live limitation documented. The audit excluded local environment files, databases, backups, research uploads and raw validation artifacts. The most recent Windows regression passed 93 pytest cases, 32 legacy checks and four CLI/API integration checkpoints. The latest budgeted live run stopped before Chapter 2 when Gemini rejected the first structured section-writing request with HTTP 400.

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

## Render deployment verification

Render built the Docker web service from GitHub `main` at commit `2b22e46874fdb3b52d95f05abb901b93ca3db4bb` and marked it `live`. The service runs one Free instance in Ohio with auto-deploy disabled. The checked-in blueprint omitted the compute plan, so the deployed service was created with the Free plan selected explicitly. [Deployed dashboard](https://ai-research-assistant-m013.onrender.com/dashboard).

| Check | Observed result |
| --- | --- |
| Public `GET /health` | HTTP 200 with `status: healthy` |
| Dashboard and projects API without credentials | HTTP 401 on both routes |
| Dashboard and projects API with valid credentials | HTTP 200 on both routes. The API returned the expected projects list. |
| Application startup | Logs confirmed PostgreSQL schema readiness, reachability of the two private Neon buckets, and application startup completion. |
| Local Neon integration regression | Five tests passed in 6.50 seconds. Pytest emitted the existing fixture scope deprecation warning. |

The hosted checks verified startup, authentication, and read access. The earlier loopback smoke test against Neon production verified PDF upload and byte-for-byte PDF and DOCX downloads. Research generation and file transfers through the public Render URL remain unverified. The deployment validation made no Gemini, Tavily, or OpenAlex requests.

### Free plan limitations

- Render spins down the web service after 15 minutes without incoming traffic. Restarting on the next request can take about a minute. Spin-downs and platform restarts can interrupt automatic and academic research jobs. [Idle spin-down](https://render.com/docs/free#spinning-down-on-idle).
- The Free plan runs a single instance with an ephemeral filesystem and no persistent disk. Neon PostgreSQL stores durable project records, and the private Neon buckets store uploads and generated reports. [Filesystem and instance limits](https://render.com/docs/free#free-web-services).
- The workspace shares 750 Free instance hours per month, plus included build-minute and bandwidth allowances. Render may suspend a Free service for unusually high outbound traffic, including calls to external databases, storage, and APIs. [Usage and traffic limits](https://render.com/docs/free#monthly-usage-limits).
