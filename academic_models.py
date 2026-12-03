"""Validated configuration and outline for academic research."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from automatic_research import bounded_setting

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Detail = Annotated[str, StringConstraints(strip_whitespace=True, max_length=3000)]
CitationStyle = Literal['apa', 'harvard', 'ieee', 'mla', 'chicago']
AcademicLevel = Literal['secondary', 'diploma', 'hnd', 'undergraduate', 'postgraduate_diploma',
                        'masters', 'doctoral', 'professional']
DocumentType = Literal['final_year_project', 'academic_project', 'dissertation', 'thesis',
                       'proposal', 'literature_review', 'research_paper', 'seminar_paper',
                       'case_study', 'technical_report', 'professional_report', 'custom']


class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Formatting(Settings):
    institution: Detail = ''
    faculty: Detail = ''
    department: Detail = ''
    programme: Detail = ''
    student: Detail = ''
    matriculation: Detail = ''
    supervisor: Detail = ''
    session: Detail = ''
    submission_date: Detail = ''
    title: Detail = ''
    font: Literal['serif', 'sans', 'monospace'] = 'serif'
    font_size: int = Field(12, ge=10, le=18)
    heading_size: int = Field(17, ge=12, le=26)
    line_spacing: float = Field(1.5, ge=1, le=2.5)
    paragraph_spacing: int = Field(6, ge=0, le=20)
    margin_mm: int = Field(25, ge=15, le=40)
    paper: Literal['A4', 'Letter'] = 'A4'
    alignment: Literal['justify', 'left'] = 'justify'
    page_numbers: bool = True
    chapter_numbers: bool = True
    acknowledgements: Detail = ''
    dedication: Detail = ''


class AcademicConfig(Settings):
    depth: Literal['quick', 'standard', 'deep', 'advanced'] = 'advanced'
    target_pages: int | None = Field(None, ge=2, le=150)
    target_words: int | None = Field(None, ge=200, le=45000)
    level: AcademicLevel = 'undergraduate'
    document_type: DocumentType = 'final_year_project'
    citation_style: CitationStyle = 'apa'
    web: bool = True
    academic: bool = True
    documents: bool = False
    open_access_only: bool = False
    year_from: int | None = Field(None, ge=1800, le=2200)
    year_to: int | None = Field(None, ge=1800, le=2200)
    background: Detail = ''
    scope: Detail = ''
    geographic_focus: Detail = ''
    instructions: Detail = ''
    questions: list[Short] = Field(default_factory=list, max_length=12)
    formatting: Formatting = Field(default_factory=Formatting)
    auto_approve: bool = False
    consent: Literal[True]

    @model_validator(mode='after')
    def limits(self):
        if not (self.web or self.academic or self.documents):
            raise ValueError('Select at least one evidence source.')
        if self.year_from and self.year_to and self.year_from > self.year_to:
            raise ValueError('Publication years must be in ascending order.')
        if self.pages() > bounded_setting('ACADEMIC_MAX_PAGES', 120, 10, 150):
            raise ValueError('Requested pages exceed the configured limit.')
        if self.target_words and self.target_words > word_limit():
            raise ValueError('Requested words exceed the configured limit.')
        return self

    def pages(self):
        return self.target_pages or {'quick': 4, 'standard': 10, 'deep': 22, 'advanced': 45}[self.depth]

    def estimate(self):
        format = self.formatting
        # A rough prose estimate. Excludes the cover, contents and some reference space.
        density = 320 * (12 / format.font_size) ** 2 * (1.5 / format.line_spacing)
        density *= ((210 - 2 * format.margin_mm) / 160) * ((297 - 2 * format.margin_mm) / 247)
        prose_pages = max(1, self.pages() - min(5, max(2, self.pages() // 8)))
        requested = self.target_words or max(200, round(density * prose_pages))
        words = min(word_limit(), requested)
        call_limit = bounded_setting('ACADEMIC_MAX_AI_CALLS', 72, 4, 120)
        sections = min(32, (call_limit - 2) // 2, max(1, (words + 649) // 650))
        return {'requested_pages': self.pages(), 'estimated_words': words, 'sections': sections,
                'planned_generation_calls': 2 * sections + 2,
                'max_searches': search_limit(), 'max_generation_calls': call_limit,
                'capped': words < requested or words > sections * 1400}


def word_limit():
    return bounded_setting('ACADEMIC_MAX_WORDS', 30000, 1000, 45000)


def search_limit():
    return bounded_setting('ACADEMIC_MAX_SEARCHES', 24, 1, 48)


class SectionPlan(Settings):
    title: Short
    objective: Short
    target_words: int = Field(ge=100, le=1400)


class ChapterPlan(Settings):
    title: Short
    sections: list[SectionPlan] = Field(min_length=1, max_length=8)
    web_queries: list[Short] = Field(max_length=3)
    academic_queries: list[Short] = Field(max_length=3)


class Outline(Settings):
    objectives: list[Short] = Field(min_length=1, max_length=12)
    questions: list[Short] = Field(min_length=1, max_length=12)
    methodology: Short
    terminology: list[Short] = Field(max_length=16)
    chapters: list[ChapterPlan] = Field(min_length=1, max_length=10)

    def validate_budget(self):
        sections = [section for chapter in self.chapters for section in chapter.sections]
        call_limit = bounded_setting('ACADEMIC_MAX_AI_CALLS', 72, 4, 120)
        if (len(sections) > min(32, (call_limit - 2) // 2)
                or sum(s.target_words for s in sections) > word_limit()):
            raise ValueError('The outline exceeds the configured generation budget.')
        return self
