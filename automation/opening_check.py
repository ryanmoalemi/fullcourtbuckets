"""Opening gate for news articles.

The first paragraph has to be a positive standout, the hero has to show that
person or that team's logo, and the intro cannot point at a table or chart the
reader has not reached. A team or competition logo matches a lead that names
that team or competition.
A review/<slug>.json opening_override with a reason skips that page.
"""
from __future__ import annotations

import json
import re
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = re.compile(r'<[^>]+>')
H2 = re.compile(r'<h2\b', re.I)
LEAD_P = re.compile(r'<p class="lead">(.*?)</p>', re.S)
AFTER_PHOTO = re.compile(r'</figure>(.*)$', re.S)
NAME = re.compile(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b')
POINTER = re.compile(r'\b(?:the|this)\s+(?:table|chart)\b', re.I)
PLACE = re.compile(r'\b(below|above)\b', re.I)
STATS_PLACE = re.compile(
    r'(?:above|below)\s+(?:her|his|their|average|\d)|points\s+(?:above|below)',
    re.I,
)
SLUMP = re.compile(
    r'injur|did not return|did not play|0-for|0-of|\bscored\s+[0-2](?:\s|$)',
    re.I,
)
NOT_A_PERSON = {
    'Center', 'Arena', 'Complex', 'Cup', 'Facts', 'Buckets', 'Player', 'Group', 'Liberty',
    'Aces', 'Flames', 'Valkyries', 'Dream', 'Lynx', 'Mercury', 'Sky', 'Fever',
    'Storm', 'Sun', 'Mystics', 'Wings', 'Fire', 'Tempo', 'Sparks', 'Game',
}
SKIP_NAMES = {
    'Full Court', 'Round', 'The Table', 'Las Vegas', 'New York', 'Los Angeles',
    'Golden State', 'San Francisco', 'San Salvador',
}
TEAM_LOGO = re.compile(
    r"([a-z0-9][a-z0-9'’.-]*(?:\s+[a-z0-9][a-z0-9'’.-]*)*) women's national basketball team logo",
    re.I,
)


def _plain(html: str) -> str:
    text = unescape(TAG.sub(' ', html))
    return ' '.join(text.split())


def intro_text(html: str) -> str:
    """The opening the reader hits before the first section: the lead, then any paragraph still above that H2."""
    h2 = H2.search(html)
    head = html[:h2.start()] if h2 else html
    photo = re.search(r'<figure class="lead-photo">.*?</figure>', head, re.S)
    if not photo and '<figure class="lead-photo">' in html:
        # Data-first pages put the table and then the photo below the first section, so the
        # lead paragraph is the opening. Reading the whole head would pick up site-header text.
        lead = LEAD_P.search(html)
        if lead:
            return _plain(lead.group(1))
    body = head[photo.end():] if photo else head
    # A coverage-date label is metadata, not the article's opening sentence.
    body = re.sub(r'<p\b[^>]*\bclass="update-line"[^>]*>.*?</p>', '', body, flags=re.S)
    paras = [_plain(p) for p in re.findall(r'<p\b[^>]*>(.*?)</p>', body, re.S)]
    skip = ('updated ', 'citations ', 'how this story', 'fast facts', 'sources:', 'on this page')
    paras = [p for p in paras if p and not p.lower().startswith(skip)]
    if paras:
        return ' '.join(paras)
    lead = LEAD_P.search(html)
    return _plain(lead.group(1)) if lead else ''


def first_sentence(text: str) -> str:
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    return parts[0] if parts else ''


def people(sentence: str) -> list[str]:
    found = []
    for name in NAME.findall(sentence):
        if name in SKIP_NAMES or name.startswith(('The ', 'Updated ')):
            continue
        if name.split()[-1] in NOT_A_PERSON:
            continue
        found.append(name)
    return found


def unseen_pointer(text: str) -> str:
    hit = POINTER.search(text)
    if hit:
        return hit.group(0)
    for match in PLACE.finditer(text):
        window = text[max(0, match.start() - 20):match.end() + 16]
        if STATS_PLACE.search(window):
            continue
        return match.group(0)
    return ''


def logo_subject(blob: str) -> str:
    """Team or competition named by a logo hero, lowercased. Empty when the hero is a photo."""
    match = TEAM_LOGO.search(blob)
    if match:
        return match.group(1).strip().lower()
    if re.search(r"fiba women's americup logo", blob, re.I):
        return 'americup'
    return ''


def hero_fields(html: str) -> str:
    photo = re.search(r'<figure class="lead-photo">(.*?)</figure>', html, re.S)
    block = photo.group(1) if photo else ''
    alt = re.search(r'<img\b[^>]*\balt="([^"]*)"', block)
    src = re.search(r'<img\b[^>]*\bsrc="([^"]*)"', block)
    caption = re.search(r'<figcaption>(.*?)</figcaption>', block, re.S)
    parts = [
        _plain(alt.group(1)) if alt else '',
        _plain(caption.group(1)) if caption else '',
        src.group(1) if src else '',
    ]
    return ' '.join(parts)


def override_reason(root: Path, slug: str) -> str:
    path = root / 'review' / f'{slug}.json'
    if not path.is_file():
        return ''
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        return ''
    reason = data.get('opening_override')
    if isinstance(reason, dict):
        return str(reason.get('reason') or '').strip()
    if isinstance(reason, str):
        return reason.strip()
    return ''


def audit_page(html: str, slug: str) -> list[str]:
    intro = intro_text(html)
    if not intro:
        return []
    problems = []
    sentence = first_sentence(intro)
    if SLUMP.search(sentence):
        problems.append(f'slump or injury lead: {sentence[:140]}')
    pointer = unseen_pointer(intro)
    if pointer:
        problems.append(f'unseen reference "{pointer}"')
    blob = hero_fields(html)
    subject = logo_subject(blob)
    low = blob.lower()
    if subject:
        if subject not in sentence.lower():
            problems.append(f'team logo for {subject} is not the team named in the lead')
        for name in people(sentence):
            if subject in name.lower():
                continue
            if name.lower() not in low and name.split()[-1].lower() not in low:
                problems.append(f'{name} is not in the hero alt, credit, or file name')
                break
    else:
        for name in people(sentence):
            if name.lower() not in low and name.split()[-1].lower() not in low:
                problems.append(f'{name} is not in the hero alt, credit, or file name')
                break
    return [f'{slug}: {item}' for item in problems]


def audit_news(root: Path = ROOT) -> list[str]:
    failures = []
    news = root / 'news'
    if not news.is_dir():
        return failures
    for path in sorted(news.glob('*/index.html')):
        slug = path.parent.name
        if override_reason(root, slug):
            continue
        html = path.read_text(encoding='utf-8', errors='ignore')
        failures.extend(audit_page(html, slug))
    return failures
