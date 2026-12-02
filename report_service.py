"""Export saved research results into a paginated PDF."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.pagesizes import A4
import sqlite_repository as repo
from research_service import history


def make_report(project_id):
    project=repo.get_project(project_id); records=history(project_id)
    stream=BytesIO(); styles=getSampleStyleSheet()
    styles['BodyText'].fontSize=10; styles['BodyText'].leading=15
    def para(text,style='BodyText'):
        return Paragraph(escape(str(text)).replace('\n','<br/>'),styles[style])
    story=[para('AI Research Assistant','Title'),para(project['title'],'Heading1'),para(project['topic']),para(project['description']),Spacer(1,16),para('Research results (latest 100)','Heading2')]
    if not records: story.append(para('No AI research results have been saved yet.'))
    for r in reversed(records):
        result=r['result']; story.extend([Spacer(1,12),para(r['kind'].title()+' — '+r['prompt'],'Heading2'),para(r['created_at']),para(result.get('answer',result.get('summary','')))])
        for s in result.get('sources',[]):
            location=s.get('url') or f"{s.get('file_name','')} — page {s.get('page_number','')}"
            story.append(para(f"[{s['label']}] {s.get('title','')} {location}"))
        if result.get('source_pages'): story.append(para('Supplied pages: '+', '.join(map(str,result['source_pages']))))
        if result.get('citation_warning'): story.append(para('Warning: answer did not include inline source labels.'))
    def page(canvas,doc):
        canvas.setFont('Helvetica',9); canvas.setFillColor(colors.HexColor('#64748b')); canvas.drawRightString(A4[0]-40,25,f'Page {doc.page}')
    SimpleDocTemplate(stream,pagesize=A4,rightMargin=45,leftMargin=45,topMargin=42,bottomMargin=44).build(story,onFirstPage=page,onLaterPages=page)
    return stream.getvalue()

def make_automatic_report(project, result, generated_at, depth):
    """Render a single automatic report with a project cover and source links."""
    from xml.sax.saxutils import quoteattr
    from reportlab.platypus.tableofcontents import TableOfContents
    from research_service import safe_url

    stream = BytesIO()
    styles = getSampleStyleSheet()
    styles['BodyText'].leading = 15

    def paragraph(text, style='BodyText'):
        return Paragraph(escape(str(text)), styles[style])

    story = [
        Spacer(1, 100), paragraph(project['title'], 'Title'),
        paragraph('AI-assisted research report', 'Title'),
        paragraph(project['topic']), paragraph('Generated ' + generated_at[:10]),
        paragraph('Research depth: ' + depth.title()),
        paragraph('Model: ' + result['model']), PageBreak(),
    ]
    if depth != 'quick':
        contents = TableOfContents()
        contents.levelStyles = [styles['BodyText'], styles['BodyText']]
        story.extend([paragraph('Contents', 'Title'), contents, PageBreak()])
    story.extend([
        paragraph('Research objectives', 'Heading1'), paragraph(project['description']),
        paragraph('Research findings', 'Heading1'),
    ])
    for line in result['answer'].splitlines():
        line = line.strip()
        if line:
            style = 'Heading2' if line.startswith('#') else 'BodyText'
            story.append(paragraph(line.lstrip('# ').strip(), style))
    if result['warnings']:
        story.append(paragraph('Retrieval limitations', 'Heading2'))
        story.extend(paragraph(warning) for warning in result['warnings'])
    story.append(paragraph('References', 'Heading1'))
    for source in result['sources']:
        title = escape(f"[{source['label']}] {source['title']}")
        url = safe_url(source.get('url'))
        if url:
            title = f'<link href={quoteattr(url)} color="#155e75">{title}</link>'
        detail = escape(source.get('evidence', source['type']))
        if source.get('page_number'):
            detail += f" · Page {source['page_number']}"
        story.append(Paragraph(f'{title} · {detail}', styles['BodyText']))

    def page_number(canvas, document):
        canvas.setFont('Helvetica', 9)
        canvas.setFillColor(colors.HexColor('#475569'))
        canvas.drawRightString(A4[0] - 45, 26, f'Page {document.page}')

    class ResearchPDF(SimpleDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Paragraph) and flowable.style.name in ('Heading1', 'Heading2'):
                level = int(flowable.style.name[-1]) - 1
                self.notify('TOCEntry', (level, escape(flowable.getPlainText()), self.page))

    document = ResearchPDF(stream, pagesize=A4, leftMargin=50, rightMargin=50,
                           topMargin=48, bottomMargin=48)
    if depth != 'quick':
        document.multiBuild(story, onFirstPage=page_number, onLaterPages=page_number)
    else:
        document.build(story, onFirstPage=page_number, onLaterPages=page_number)
    return stream.getvalue()
