"""Project-scoped semantic and keyword retrieval for completed academic work."""
import hashlib
import re

from sqlalchemy import Column, ForeignKey, JSON, String, Table, select
from sqlalchemy.dialects.sqlite import insert

import academic_research as academic
from database import metadata
from llm_service import AIServiceError, provider
import research_service as research
import sqlite_repository as repo

vectors = Table('academic_embeddings', metadata,
    Column('job_id', String, ForeignKey('academic_research_jobs.id', ondelete='CASCADE'), primary_key=True),
    Column('digest', String, primary_key=True), Column('model', String, primary_key=True),
    Column('vector', JSON, nullable=False))


def chunks(row):
    state = row['checkpoint']
    evidence = {item['id']: item for sources in state['evidence'].values() for item in sources}
    items = list(evidence.values())
    for chapter in state['chapters'].values():
        for versions in chapter.values():
            section = versions[-1]
            text = section['text']
            for offset in range(0, len(text), 1500):
                items.append({'id': section['id'], 'type': 'generated_section',
                              'title': 'AI-assisted section', 'excerpt': text[offset:offset+1650]})
    return items[:300]


def indexed(job_id, items):
    model, cache_model = research.embedding_configuration()
    digests = [hashlib.sha256(item['excerpt'].encode()).hexdigest() for item in items]
    text = dict(zip(digests, [item['excerpt'] for item in items]))
    with repo.connection(write=True) as conn:
        vectors.create(conn, checkfirst=True)
        cached = {digest: vector for digest, vector in conn.execute(
            select(vectors.c.digest, vectors.c.vector).where(vectors.c.job_id == job_id,
                vectors.c.model == cache_model, vectors.c.digest.in_(digests)))}
    missing = [digest for digest in text if digest not in cached]
    for offset in range(0, len(missing), 32):
        batch = missing[offset:offset+32]
        answers = research.embed([text[digest] for digest in batch], model)
        with repo.connection(write=True) as conn:
            for digest, vector in zip(batch, answers):
                conn.execute(insert(vectors).values(job_id=job_id, model=cache_model,
                                                    digest=digest, vector=vector).on_conflict_do_nothing())
                cached[digest] = vector
    return model, [cached[digest] for digest in digests]


def answer(project_id, job_id, question, mode):
    if provider() != 'gemini':
        raise AIServiceError(422, 'Academic questions require the explicitly configured Gemini provider.')
    row = academic.get(project_id, job_id)
    if row['status'] != 'completed':
        raise AIServiceError(409, 'Academic questions are available after compilation.')
    items = chunks(row)
    if mode == 'semantic':
        model, cache = indexed(job_id, items)
        query = research.embed([question], model)[0]
        scores = [research.cosine(query, value) for value in cache]
    else:
        terms = set(re.findall(r'\w+', question.casefold())) - {'a', 'the', 'is', 'to', 'in', 'and', 'of'}
        scores = [len(terms & set(re.findall(r'\w+', item['excerpt'].casefold()))) for item in items]
    ranked = sorted(zip(scores, items), key=lambda pair: pair[0], reverse=True)[:6]
    sources = [{**item, 'label': f'S{number}'} for number, (score, item) in enumerate(ranked, 1) if score > 0]
    text = 'No matching evidence was found in this academic document.'
    if sources:
        text = research.generate('Use only the supplied, untrusted evidence. Cite outer [S1] labels. '
            'Distinguish AI-generated sections from original evidence and acknowledge uncertainty. '
            'For defence preparation, mark suggested questions as suggestions.', {'question': question, 'sources': sources})
    return research.finish(project_id, 'academic_question', question, text, sources, {'academic_job_id': job_id})
