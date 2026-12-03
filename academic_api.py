"""Academic routes share the existing app authentication and error handlers."""
from typing import Literal

from fastapi import APIRouter, File, Response, UploadFile
from pydantic import BaseModel, Field

from academic_models import AcademicConfig, Outline
from academic_inputs import MAX_PREVIEW_BYTES, csv_profile, guideline_preview
from llm_service import AIServiceError
import sqlite_repository as repo
import academic_research as academic
import academic_retrieval as retrieval

router = APIRouter(prefix='/api/v1/projects/{project_id}/academic-jobs', tags=['Academic Research'])


class SectionEdit(BaseModel):
    expected_version: int = Field(ge=1)
    text: str | None = Field(default=None, min_length=1, max_length=18000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    mode: Literal['semantic', 'keyword'] = 'keyword'


@router.post('/estimate')
def estimate(project_id: str, config: AcademicConfig):
    repo.get_project(project_id)
    return config.estimate()


@router.post('/preview/{kind}')
def preview_input(project_id: str, kind: Literal['guidelines', 'csv'], file: UploadFile = File(...)):
    repo.get_project(project_id)
    data = file.file.read(MAX_PREVIEW_BYTES + 1)
    if len(data) > MAX_PREVIEW_BYTES:
        raise AIServiceError(413, 'Academic previews are limited to 4 MB.')
    preview = guideline_preview if kind == 'guidelines' else csv_profile
    return preview(file.filename or '', data)


@router.post('', status_code=202)
def start(project_id: str, config: AcademicConfig):
    return academic.start(project_id, config)


@router.get('')
def list_jobs(project_id: str):
    return {'jobs': academic.list_jobs(project_id)}


@router.get('/{job_id}')
def get_job(project_id: str, job_id: str):
    return academic.get(project_id, job_id)


@router.put('/{job_id}/outline')
def update_outline(project_id: str, job_id: str, outline: Outline):
    return academic.save_outline(project_id, job_id, outline)


@router.post('/{job_id}/actions/{action}')
def control(project_id: str, job_id: str, action: Literal['approve', 'replan', 'pause', 'resume', 'cancel']):
    return academic.control(project_id, job_id, action)


@router.patch('/{job_id}/chapters/{chapter}/sections/{section}')
def edit_section(project_id: str, job_id: str, chapter: int, section: int, update: SectionEdit):
    return academic.edit_section(project_id, job_id, chapter, section, update.text, update.expected_version)


@router.get('/{job_id}/exports/{kind}')
def download(project_id: str, job_id: str, kind: Literal['pdf', 'docx']):
    media = 'application/pdf' if kind == 'pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    return Response(academic.export(project_id, job_id, kind), media_type=media,
                    headers={'Content-Disposition': f'attachment; filename="academic-report.{kind}"'})


@router.post('/{job_id}/ask')
def ask(project_id: str, job_id: str, data: Question):
    return retrieval.answer(project_id, job_id, data.question, data.mode)
