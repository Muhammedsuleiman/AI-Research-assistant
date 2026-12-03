"""Local screening for outline drift, repeated abstracts and weak evidence."""
import re

LABEL_ID = r'[AS][0-9a-fA-F]+'
LABELS = re.compile(r'\[(' + LABEL_ID + r'(?:\s*[,;]\s*' + LABEL_ID + r')*)\]')
STOP = set('about after also among and are between can chapter compares compare describes evidence examines '
           'findings from have into limitations may more of only research review section shall should shows '
           'sources study than that the their them these this those through use used using were what when '
           'where which while will with would'.split())
NUMBER = re.compile(r'\b\d+(?:[.,]\d+)*(?:\s*%)?')
SCOPE = re.compile(r'\b(?:most|all|every|always|never|proves?|guarantees?|causes?|ensur(?:e|es|ing))\b(?:[ -]+\w+){0,3}', re.I)
SENTENCES = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9])')


def citation_ids(text):
    for match in LABELS.finditer(text):
        yield from re.findall(LABEL_ID, match.group(1))


def citations(text):
    return set(citation_ids(text))


def terms(text):
    words = re.findall(r'[^\W\d_]{4,}', LABELS.sub('', text).casefold())
    return {word.removesuffix('s') for word in words if word not in STOP}


def has_support(sentence, sources):
    clean = LABELS.sub('', sentence)
    words = terms(clean)
    numbers = {value.replace(' ', '') for value in NUMBER.findall(clean)}
    scope = [' '.join(phrase.casefold().split()) for phrase in SCOPE.findall(clean)]
    for source in sources:
        excerpt = source.get('excerpt', '')
        normalised = ' '.join(excerpt.casefold().split())
        supported_numbers = {value.replace(' ', '') for value in NUMBER.findall(excerpt)}
        if (numbers <= supported_numbers and all(phrase in normalised for phrase in scope)
                and len(words & terms(excerpt)) >= max(2, (len(words) + 3) // 4)):
            return True
    return False


def review_section(text, focus, alternatives, sources):
    findings = []
    for paragraph in re.split(r'\n\s*\n', text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        words = terms(paragraph)
        heading = bool(re.match(r'^#{1,6}\s', paragraph))
        drift = any(
            len(words & (other - focus)) >= (2 if heading else 3)
            and len(words & (other - focus)) > len(words & (focus - other)) * (1 if heading else 2)
            for other in alternatives
        )
        if drift and (heading or len(paragraph.split()) >= 25):
            findings.append(('outline_drift', paragraph[:180]))
        elif len(paragraph.split()) >= 25 and focus and not words & focus:
            findings.append(('check_outline_alignment', paragraph[:180]))
        if heading and '\n' not in paragraph:
            continue
        for sentence in SENTENCES.split(paragraph):
            if len(terms(sentence)) < 5:
                continue
            cited = [sources[label] for label in citations(sentence) if label in sources]
            if not cited:
                findings.append(('no_sentence_citation', sentence[:180]))
            elif not has_support(sentence, cited):
                findings.append(('check_claim_support', sentence[:180]))
    return text, findings


def review_abstract(text, sources):
    findings = []
    for sentence in SENTENCES.split(text):
        if len(terms(sentence)) >= 5 and not has_support(sentence, sources):
            findings.append({'code': 'check_abstract_claim_support', 'excerpt': sentence[:180]})
    return findings


def abstract_text(draft, sections):
    draft = re.sub(r'^\s*(?:#+\s*|\*\*)?Abstract(?:\*\*)?\s*[:\n]\s*', '', draft, flags=re.I)
    # Only consider the first prose block. Section headings and appendices do not belong here.
    first = re.split(r'\n\s*\n|\n\s*(?:#{1,6}\s|---)', draft.strip(), maxsplit=1)[0]
    first = ' '.join(first.split())
    chapter_phrases = set()
    for section in sections:
        words = re.findall(r'\w+', LABELS.sub('', section).casefold())
        chapter_phrases.update(zip(*(words[index:] for index in range(8))))
    kept = []
    for sentence in SENTENCES.split(first):
        words = re.findall(r'\w+', sentence.casefold())
        phrases = zip(*(words[index:] for index in range(8)))
        if (len(sentence.split()) + sum(len(line.split()) for line in kept) <= 160
                and not any(phrase in chapter_phrases for phrase in phrases)):
            kept.append(sentence)
    cleaned = ' '.join(kept)
    if not cleaned:
        cleaned = ('This document presents an AI-assisted secondary review. '
                   'Consult the chapters and their references for the evidence, findings and limitations.')
    return cleaned, cleaned != ' '.join(draft.split())
