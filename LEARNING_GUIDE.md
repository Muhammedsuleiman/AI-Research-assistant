# Learning guide

Study the application along the path a request follows. Use an empty test data directory when experimenting.

## 1. Read Python with the domain model

Start in models.py with ResearchProject. A variable binds a name to a value. A title is a string, a page count is an integer, and an enabled source preference is a boolean. A list preserves order, while a dictionary maps keys to values. A class describes an object and provides methods to work with its state. Read to_dict and compare the result with a project object returned by the API.

```python
def readable_pages(pages: list[dict]) -> list[int]:
    numbers = []
    for page in pages:
        if page["text"].strip():
            numbers.append(page["page_number"])
    return numbers
```

The parameter is pages. The return value is a list of page numbers. The annotations explain the expected types. The loop visits each dictionary and the condition skips empty text. Try an empty list, then one blank page and one readable page. Rewrite the loop as a list comprehension once you can explain each step.

Imports let one module reuse another module's code. Use a with block when opening a file so Python closes the handle even after an exception. Read pdf_processor.py for a concrete example. Follow validate_pdf, then extract_pdf. Try a nonexistent path in a test and inspect which exception appears. Use the debugger to see where the API turns it into an HTTP response.

## 2. Follow a request from the browser

In web/index.html, locate project-form. In web/app.js, submit reads FormData, then api serializes the data and calls fetch. FastAPI maps POST /api/v1/projects to create_project in api.py. Pydantic validates the body against ProjectCreate. The response returns JSON and the dashboard updates the project list.

GET reads a resource, POST creates or starts work, PATCH modifies selected fields and DELETE removes permitted records. Typical responses include 201 for creation, 202 for queued work, 404 for missing resources, 409 for conflicting state and 422 for invalid input. Try an invalid project title in Swagger. Read the middleware to see how the shared Basic credentials and cross-origin checks are applied before the handler.

Uvicorn runs the ASGI application. Async code can yield while waiting for I/O. Blocking provider and SQLite calls run in threads through FastAPI's synchronous endpoints and the job worker's asyncio.to_thread call. Use the debugger at automatic_research.claim to observe that an HTTP status request and a worker run are separate.

## 3. Understand project storage and migrations

SQLite stores data in one database file. SQLAlchemy Core builds parameterized statements. database.py declares projects and documents. A primary key uniquely identifies a record. A foreign key links a document or job to a project. A transaction commits a set of changes together or rolls it back on failure.

sqlite_repository.connection starts BEGIN IMMEDIATE for writes. This serializes writers before they check for an existing row. Follow upload_document from file validation through duplicate detection, extraction and metadata insertion. Follow get_project_documents to see project filtering. The compatibility modules storage.py and document_manager.py handle legacy JSON, while setup_project.py initializes or reuses SQLite. main.py is a console entry point.

Jobs, settings and report vectors add tables through checked creation. Existing columns and rows keep their original layout. A SQLite online backup gives a consistent database copy. Copy uploads as part of the same restore plan. Exercise these steps on a disposable database and check that a previous project remains readable.

## 4. Read the AI boundary

An LLM predicts tokens from its input. A context window limits how much text it can process. llm_service.settings selects the configured provider and model. request_json builds the HTTP request without writing credentials to application logs. generate_text parses the Gemini or OpenAI response. summarize_document builds a task prompt and supplies page text as data.

Prompts separate instructions from evidence to reduce prompt injection risk. A website or PDF can contain text that tries to override the task. Restrict inputs, avoid tools or permission grants inside generation, and check outputs in code. A valid citation label can still point to evidence that does not support the model's sentence.

Retries are bounded. Transient overload can trigger exponential backoff with jitter, while throttling without a short retry instruction returns to the caller. A configured Gemini fallback stays within Gemini. Model configuration, rate limits and timeouts can be tested independently of provider availability.

## 5. Trace the automatic research agent

automatic_research.enqueue stores a job and project snapshot. claim atomically selects queued work. execute validates the plan, calls the search functions in research_service.py, normalizes sources and asks the model for a report. A SQLite row stores evidence and progress between stages. run_one records safe errors and lifespan starts the worker when FastAPI starts. report_service.make_automatic_report converts stored analysis to a paginated PDF with labeled references and clickable URLs.

Agent orchestration here is a sequence of stages written in Python. Each stage controls what the model can see and what it can do next. The model proposes queries. Code enforces budget and source settings. Try changing a mock to cite [S99] and check that the job fails without publishing a PDF. Next, submit a cancellation between searches and observe that additional calls stop at the next boundary.

## 6. Explain RAG and embeddings

Retrieval-augmented generation first retrieves context, then passes it to the model. text_processor.py cleans and chunks pages with overlap so a paragraph split does not always lose its context. research_service.vector_index stores document embeddings keyed by model and text digest. An embedding is a list of numbers that represents text. cosine compares two vectors of the same model and dimension. Semantic search can find related concepts without exact wording. Keyword retrieval is useful for exact terms.

report_retrieval.evidence builds chunks from cited source excerpts and generated report text. index caches their vectors. answer ranks candidates and assigns local citation labels. Project and job filters constrain which evidence enters the prompt. Generated synthesis has a separate source label from original evidence. Compare semantic and keyword results on a disposable report, then use a different mock model to confirm the old cache is not reused.

## 7. Work like an engineer

Use a virtual environment to isolate dependencies. Run the legacy checks and pytest together with run_tests.py. Mock ID-bound inputs, errors and provider responses so tests remain cheap and repeatable. Integration tests join multiple layers, such as the API, repository and PDF renderer. Live acceptance covers provider availability, actual source quality and deployment conditions.

Use Git diffs to review one coherent change at a time. The Dockerfile defines a repeatable Linux runtime. A volume keeps state when the container is replaced. Deploy behind HTTPS with authentication and limits. Practice by making an isolated project, tracing one request in PyCharm, adding a test for a malformed plan, and documenting the result in PROJECT_PROGRESS.md.

## 8. Follow an advanced academic job

academic_models.py validates the request, cover settings, evidence preferences and the Gemini outline. A formatting estimate turns the page target into a word budget. A large report needs multiple requests because each provider response has an output limit and sending the entire draft would waste context.

academic_research.py runs each job in the existing background worker and stores it in SQLite. A claim token prevents an earlier worker attempt from publishing after an interruption. The outline is saved before human approval. Each chapter has search terms and evidence scoped to its objectives. Normalized URLs and DOIs produce stable source identifiers. The planner, evidence assessment, section writer and abstract generator each receive only the data needed for that step. A completed section is a checkpoint, so later quota errors can leave completed work intact. Counts for logical calls and estimated tokens make the trade-off between thoroughness and quota visible.

Open academic_export.py to see how a single content representation feeds ReportLab and an editable Open XML Word package. The compiler converts source IDs into in-text citations, writes only cited references, and counts rendered PDF pages. The Word document stores paragraphs and styles in XML inside a ZIP package. Word updates the TOC field when requested. No new Python package is required.

academic_retrieval.py separates original evidence from generated sections. Semantic mode caches embeddings by content digest and model. Keyword mode needs no embedding requests. academic_inputs.py previews guideline text or profiles a bounded CSV locally. Neither preview establishes institutional compliance or proves research findings.

Exercises: Run the mocked 50-page acceptance case, trace why its rendered page count is lower, and inspect its DOCX with Python's zipfile module. Inject an unknown source ID and see export validation stop. Simulate a quota error after one completed section, resume, and compare section version IDs before and after.
