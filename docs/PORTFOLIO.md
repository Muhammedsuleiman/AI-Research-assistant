# Portfolio materials

## LinkedIn draft

I built an AI Research Assistant that organizes PDF evidence, web research and academic records in a single workspace. It supports document-based, automatic topic-based and hybrid research. FastAPI serves the dashboard and API, while SQLite stores projects, research progress, citation evidence and downloadable reports.

I implemented a persistent job worker, citation checks and retrieval over generated research. I used automated tests with mocked providers to exercise the workflows, including cancellation and project isolation. The project gave me practice connecting applied AI concepts to backend engineering decisions about persistence, retries and data privacy.

## Résumé

Built a FastAPI and SQLite research assistant integrating Gemini, Tavily and OpenAlex. Implemented persistent background research jobs, citation validation, semantic retrieval and downloadable ReportLab PDFs. Tested project isolation, cancellation and research workflows with mocked providers.

## Portfolio

The AI Research Assistant supports research from uploaded documents, online evidence, or both. Its FastAPI backend tracks research stages in SQLite and renders the cited result as a PDF. Document retrieval retains page references, and completed report retrieval distinguishes original evidence from AI-generated synthesis.

## Technical explanation for recruiters

The research worker claims a queued SQLite job, validates a model-generated search plan, collects bounded web and academic results, and gives each retained source a reference label. It checks output citation identifiers before saving the completed result and PDF together. Follow-up questions rank report chunks and evidence excerpts by semantic similarity or keywords.

## Demonstration script

1. Open the dashboard using an isolated sample workspace. Show the three modes in the project form.
2. Upload a sample PDF. Show page-grounded summaries and a follow-up question.
3. Create a topic project with automatic research enabled. Show the reported backend stage and open the completed report.
4. Compare source origins in a hybrid run, download the PDF and ask a report question.
5. Open Swagger and show the test output. Identify any demonstration using mocked providers.

Skills demonstrated include Python, FastAPI, SQLite, SQLAlchemy, REST, LLM integration, embeddings, RAG, job processing, PDF rendering, provider reliability, Pytest and Docker configuration.
