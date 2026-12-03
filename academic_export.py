"""Compile consistent PDF and editable Word exports from stored evidence."""
from io import BytesIO
import re
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate
from reportlab.platypus.tableofcontents import TableOfContents

from academic_quality import LABELS, abstract_text, citation_ids, citations, review_abstract, review_section, terms
from llm_service import AIServiceError
from research_service import safe_url

FONTS = {'serif': ('Times-Roman', 'Times New Roman'), 'sans': ('Helvetica', 'Arial'),
         'monospace': ('Courier', 'Courier New')}
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def last_name(source):
    authors = source.get('authors') or []
    return authors[0].split()[-1] if authors and authors[0].split() else source['title'][:80]


def reference(source, style, index):
    title = source['title']
    names = ', '.join(source.get('authors') or [])
    year = source.get('year') or str(source.get('date') or '')[:4]
    venue = source.get('publisher') or ''
    parts = {
        'apa': (names, f'({year}).' if year else '(n.d.).', title, venue),
        'harvard': (names, f'({year})' if year else '(no date)', title, venue),
        'ieee': (f'[{index}]', names, f'“{title}”', venue, str(year)),
        'mla': (names, f'“{title}.”', venue, str(year)),
        'chicago': (names, str(year), f'“{title}.”', venue),
    }[style]
    detail = ' · Page ' + str(source['page_number']) if source.get('page_number') else ''
    return ' '.join(item for item in parts if item) + detail + ' [' + source.get('evidence', source['type']) + ']'


def content_rows(project, config, outline, state):
    form = config.formatting
    sources = {source['id']: source for group in state['evidence'].values() for source in group}
    used = {}
    bodies = []
    reviews = []
    section_texts = []
    focuses = [terms(chapter.title + ' ' + ' '.join(section.title + ' ' + section.objective
                                                   for section in chapter.sections))
               for chapter in outline.chapters]
    for number, chapter in enumerate(outline.chapters, 1):
        title = f'{number}. {chapter.title}' if form.chapter_numbers else chapter.title
        bodies.append(('chapter', title, ''))
        for section_no, section in enumerate(chapter.sections, 1):
            version = state['chapters'][str(number)][str(section_no)][-1]
            chapter_sources = {item['id']: item for item in state['evidence'][str(number)]}
            missing = citations(version['text']) - chapter_sources.keys()
            if missing:
                raise AIServiceError(422, 'Academic export references unknown evidence.')
            focus = terms(chapter.title + ' ' + section.title + ' ' + section.objective)
            alternatives = [other for index, other in enumerate(focuses, 1) if index != number]
            text, findings = review_section(version['text'], focus, alternatives, chapter_sources)
            section_texts.append(version['text'])
            if findings:
                reviews.append({'chapter': number, 'section': section_no,
                                'findings': [{'code': code, 'excerpt': excerpt} for code, excerpt in findings[:12]],
                                'count': len(findings)})
            for label in citation_ids(text):
                used.setdefault(label, len(used) + 1)
            heading = f'{number}.{section_no} {section.title}' if form.chapter_numbers else section.title
            bodies.append(('section', heading, ''))
            bodies.extend(('body', line.strip(), '') for line in text.splitlines() if line.strip())

    def inline(label):
        source = sources[label]
        author = last_name(source)
        if len(source.get('authors') or ()) > 1:
            author += ' et al.'
        year = source.get('year') or str(source.get('date') or '')[:4] or 'n.d.'
        if config.citation_style == 'ieee':
            return f'[{used[label]}]'
        if config.citation_style == 'mla':
            return f"({author}{' ' + str(source['page_number']) if source.get('page_number') else ''})"
        separator = ', ' if config.citation_style in ('apa', 'harvard') else ' '
        return f'({author}{separator}{year})'

    cover = [('title', form.title or project['title'], ''),
             ('body', 'AI-assisted secondary research · Human review required', '')]
    for key, label in (
        ('institution','Institution'), ('faculty','Faculty'), ('department','Department'),
        ('programme','Programme'), ('student','Student'), ('matriculation','Matriculation number'),
        ('supervisor','Supervisor'), ('session','Academic session'), ('submission_date','Submission date'),
    ):
        value = getattr(form,key)
        if value:
            cover.append(('body', label + ': ' + value, ''))
    if citations(state['abstract']):
        raise AIServiceError(422, 'Abstract contains structural evidence labels. Resume to revise the abstract.')
    abstract, abstract_adjusted = abstract_text(state['abstract'], section_texts)
    abstract_review = review_abstract(abstract, [sources[label] for label in used])
    actual_words = sum(len(text.split()) for kind, text, _ in bodies if kind == 'body') + len(abstract.split())
    rows = cover + [('break', '', ''), ('section', 'Abstract', ''), ('body', abstract, '')]
    for label, value in [('Acknowledgements', form.acknowledgements), ('Dedication', form.dedication)]:
        if value:
            rows.extend([('section', label, ''), ('body', value, '')])
    rows.append(('toc', 'Contents', ''))
    rows.extend((kind, LABELS.sub(lambda match: ' '.join(inline(label) for label in citation_ids(match.group())), text), url) for kind, text, url in bodies)
    if reviews or abstract_review:
        rows.append(('section', 'Evidence and outline review', ''))
        rows.append(('body', 'Automated screening flagged the sections below. Review the draft and cited excerpts for claim support.', ''))
        coordinates = ', '.join(f"{item['chapter']}.{item['section']}" for item in reviews)
        locations = ', '.join(filter(None, ('Abstract' if abstract_review else '', coordinates)))
        rows.append(('body', 'Locations to review: ' + locations, ''))
    rows.append(('chapter','References',''))
    ordered = list(used)
    if config.citation_style != 'ieee':
        ordered.sort(key=lambda key: (last_name(sources[key]).casefold(), sources[key]['title'].casefold()))
    for label in ordered:
        source = sources[label]
        rows.append(('reference', reference(source, config.citation_style, used[label]),
                     safe_url(source.get('url'))))
    return rows, {'references': len(ordered), 'actual_words': actual_words,
                  'section_review': reviews, 'abstract_review': abstract_review, 'abstract_adjusted': abstract_adjusted}


def make_pdf(rows, form):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    font, _ = FONTS[form.font]
    paper = A4 if form.paper == 'A4' else LETTER
    body = styles['BodyText']
    body.fontName = font
    body.fontSize = form.font_size
    body.leading = form.font_size * form.line_spacing
    body.spaceAfter = form.paragraph_spacing
    body.alignment = TA_JUSTIFY if form.alignment == 'justify' else TA_LEFT
    for name, scale in [('Title', 1.25), ('Heading1', 1), ('Heading2', 0.85)]:
        style = styles[name]
        style.fontName = font
        style.fontSize = round(form.heading_size * scale)
        style.leading = style.fontSize * 1.3

    class AcademicPDF(SimpleDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Paragraph) and flowable.style.name in ('Heading1', 'Heading2'):
                level = int(flowable.style.name[-1]) - 1
                self.notify('TOCEntry', (level, escape(flowable.getPlainText()), self.page))

    flow = []
    for kind, text, url in rows:
        if kind == 'break':
            flow.append(PageBreak())
            continue
        if kind == 'toc':
            toc = TableOfContents()
            toc.levelStyles = [body, body]
            flow.extend([PageBreak(), Paragraph('Contents', styles['Title']), toc])
            continue
        if kind == 'chapter':
            flow.append(PageBreak())
        html = escape(text).replace('\n', '<br/>')
        if url:
            html += f' <link href={quoteattr(url)} color="#155e75">Source</link>'
        style = {'title':'Title', 'chapter':'Heading1', 'section':'Heading2'}.get(kind, 'BodyText')
        flow.append(Paragraph(html, styles[style]))

    def footer(canvas, document):
        if form.page_numbers and document.page > 1:
            canvas.setFont(font, 9)
            canvas.drawCentredString(paper[0] / 2, 19, str(document.page))

    margin = form.margin_mm * mm
    AcademicPDF(buffer, pagesize=paper, leftMargin=margin, rightMargin=margin, topMargin=margin,
                bottomMargin=margin).multiBuild(flow, onLaterPages=footer)
    return buffer.getvalue()


def xml_text(text):
    return escape(re.sub(r'[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]', '', text))


def make_docx(rows, form):
    # A minimal OOXML package keeps every paragraph and heading editable.
    _, font = FONTS[form.font]
    body = []
    for kind, text, url in rows:
        if kind == 'break':
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            continue
        if kind in ('chapter', 'toc'):
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        name = {'title':'Title', 'chapter':'Heading1', 'section':'Heading2', 'toc':'Title'}.get(kind,'Normal')
        body.append(f'<w:p><w:pPr><w:pStyle w:val="{name}"/></w:pPr><w:r>'
                    f'<w:t xml:space="preserve">{xml_text(text + (" " + url if url else ""))}</w:t></w:r></w:p>')
        if kind == 'toc':
            body.append('<w:p><w:fldSimple w:instr="TOC \\o &quot;1-2&quot; \\h \\z \\u">'
                        '<w:r><w:t>Update this field in Word to generate the contents.</w:t></w:r></w:fldSimple></w:p>')
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    page_ref = '<w:footerReference w:type="default" r:id="rFooter"/>' if form.page_numbers else ''
    width, height = (11906, 16838) if form.paper == 'A4' else (12240, 15840)
    margin = round(form.margin_mm * 1440 / 25.4)
    doc = (f'<w:document xmlns:w="{W}" xmlns:r="{rel}"><w:body>{"".join(body)}<w:sectPr>{page_ref}'
           f'<w:pgSz w:w="{width}" w:h="{height}"/><w:pgMar w:top="{margin}" w:bottom="{margin}" '
           f'w:left="{margin}" w:right="{margin}" w:header="360" w:footer="360" w:gutter="0"/>'
           '</w:sectPr></w:body></w:document>')
    spacing = round(form.line_spacing * 240)
    alignment = 'both' if form.alignment == 'justify' else 'left'
    styles = (f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
              f'<w:name w:val="Normal"/><w:pPr><w:spacing w:after="{form.paragraph_spacing*20}" '
              f'w:line="{spacing}" w:lineRule="auto"/><w:jc w:val="{alignment}"/></w:pPr>'
              f'<w:rPr><w:rFonts w:ascii="{font}" w:hAnsi="{font}"/><w:sz w:val="{form.font_size*2}"/></w:rPr></w:style>')
    for name, label, level in [('Title','Title',None),('Heading1','heading 1',0),('Heading2','heading 2',1)]:
        outline = f'<w:outlineLvl w:val="{level}"/>' if level is not None else ''
        styles += (f'<w:style w:type="paragraph" w:styleId="{name}"><w:name w:val="{label}"/>'
                   '<w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:jc w:val="left"/>'
                   f'{outline}</w:pPr><w:rPr><w:b/><w:sz w:val="{form.heading_size*2}"/></w:rPr></w:style>')
    types = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>')
    for part, schema in [('document','document.main'),('styles','styles'),('footer1','footer')]:
        types += f'<Override PartName="/word/{part}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{schema}+xml"/>'
    namespace = 'http://schemas.openxmlformats.org/package/2006/relationships'
    buffer = BytesIO()
    with ZipFile(buffer, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', types+'</Types>')
        archive.writestr('_rels/.rels', f'<Relationships xmlns="{namespace}"><Relationship Id="rDocument" Type="{rel}/officeDocument" Target="word/document.xml"/></Relationships>')
        archive.writestr('word/document.xml', doc)
        archive.writestr('word/styles.xml', styles+'</w:styles>')
        archive.writestr('word/_rels/document.xml.rels', f'<Relationships xmlns="{namespace}"><Relationship Id="rStyles" Type="{rel}/styles" Target="styles.xml"/><Relationship Id="rFooter" Type="{rel}/footer" Target="footer1.xml"/></Relationships>')
        archive.writestr('word/footer1.xml', f'<w:ftr xmlns:w="{W}"><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:fldSimple w:instr="PAGE"><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>')
    return buffer.getvalue()


def compile_documents(project, config, outline, state, stage):
    rows, summary = content_rows(project, config, outline, state)
    stage('rendering_pdf')
    pdf = make_pdf(rows, config.formatting)
    stage('rendering_docx')
    docx = make_docx(rows, config.formatting)
    return pdf, docx, {**config.estimate(), **summary}
