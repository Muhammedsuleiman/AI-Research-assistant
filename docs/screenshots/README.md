# Screenshots

Dashboard views were captured in Chrome against isolated workspaces. They show sample project text and outputs from the approved live Gemini, Tavily and OpenAlex run.

- [Dashboard](dashboard.png)
- [Project creation](project-creation.png) and [automatic mode selection](automatic-mode-selection.png)
- [PDF upload interface](pdf-upload.png), [brief summary](brief-summary.png), and [detailed summary](detailed-summary.png)
- [Research controls](research-controls.png) and [observed research stages](observed-research-stages.png)
- [Internet sources](web-sources.png) and [academic sources](academic-sources.png)
- [Document report](document-report.png), [automatic topic report](automatic-report.png), and [hybrid report](hybrid-report.png)
- [Downloaded PDF page](downloaded-research-pdf.png), [document RAG answer](rag-question.png), and [research history](research-history.png)
- [Swagger](swagger.png), [automated test results](automated-test-results.png), [Python job worker](python-job-worker.png), and [SQLite schema](sqlite-schema.png)

The stage image shows the actual status values observed by API polling. The PDF image is a direct render of the downloaded file. The test, source and schema images show local command output or source content.

## Local Docker validation

These captures show actual command output from the low-memory Windows validation. The Docker workflows used synthetic provider responses. The full regression suite ran inside the rebuilt image with container networking disabled.

- [Built image inspection](docker-image-build.png)
- [Research modes, container health, named-volume persistence and backup restore](docker-workflows.png)
- [Complete Linux container regression result](docker-regression.png)

## Advanced academic research

Captured from the real dashboard with synthetic provider responses and a disposable database. The screenshots show a 50-page request and a sparse-evidence output. The separate automated layout test rendered 45 pages.

- [Length and academic configuration](academic-configuration.png)
- [Outline review and approval](academic-outline-review.png)
- [Completed job and PDF and DOCX downloads](academic-completed-mock.png)
- [Chapter editor and version controls](academic-chapter-editor.png)
