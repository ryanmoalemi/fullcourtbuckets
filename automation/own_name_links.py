"""Point a player's own-name link at our page.

The first link whose visible text is the player's name (or that name with a
possessive) must stay on Full Court Buckets when /wnba/<slug>/ or
/wnbl/players/<slug>/ exists. Box scores, team releases, and other source
links keep their own wording, so a sentence that merely mentions the name
is left alone.
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTICLE_RE = re.compile(r'(<article\b[^>]*>)(.*?)(</article>)', re.S | re.I)
ASIDE_RE = re.compile(
    r'<aside\b[^>]*class="[^"]*article-end[^"]*"[^>]*>.*?</aside>',
    re.S | re.I,
)
ANCHOR_RE = re.compile(
    r'(<a\b[^>]*?\bhref\s*=\s*")([^"]*)("[^>]*>)(.*?)(</a>)',
    re.S | re.I,
)
TITLE_RE = re.compile(r'<title>(.*?)</title>', re.S | re.I)

_PATHS: dict[str, str] | None = None


def fold(value: str) -> str:
    text = unicodedata.normalize('NFKD', html.unescape(value or ''))
    text = ''.join(char for char in text if not unicodedata.combining(char))
    text = text.replace('\u2019', "'").replace('’', "'").replace('`', "'")
    return re.sub(r'\s+', ' ', text).strip().casefold()


def _name_key(text: str) -> str:
    key = fold(text)
    if key.endswith("'s"):
        key = key[:-2].strip()
    return key


def _visible(fragment: str) -> str:
    text = re.sub(r'<[^>]+>', '', fragment)
    return re.sub(r'\s+', ' ', html.unescape(text)).strip()


def external(href: str) -> bool:
    target = html.unescape(href or '').strip()
    if not target or target.startswith(('/', '#', 'mailto:')):
        return False
    if 'fullcourtbuckets.com' in target:
        return False
    return target.startswith('http://') or target.startswith('https://')


def paths_by_name(root: Path | None = None) -> dict[str, str]:
    """Folded player name to the site path. A WNBA player page wins over WNBL."""
    global _PATHS
    root = root or ROOT
    if root == ROOT and _PATHS is not None:
        return _PATHS
    paths: dict[str, str] = {}
    index = root / 'data' / 'wnba' / 'players-index.json'
    seen: dict[str, str] = {}
    ambiguous: set[str] = set()
    if index.is_file():
        data = json.loads(index.read_text(encoding='utf-8'))
        for row in data.get('players') or []:
            slug = str(row.get('slug') or '').strip()
            name = str(row.get('name') or '').strip()
            if not slug or not name or not (root / 'wnba' / slug / 'index.html').is_file():
                continue
            key = fold(name)
            if ' ' not in key:
                continue
            owner = seen.get(key)
            if owner and owner != slug:
                ambiguous.add(key)
                continue
            seen[key] = slug
        for key, slug in seen.items():
            if key not in ambiguous:
                paths[key] = f'/wnba/{slug}/'
    wnbl = root / 'wnbl' / 'players'
    if wnbl.is_dir():
        for page in wnbl.glob('*/index.html'):
            title = TITLE_RE.search(page.read_text(encoding='utf-8', errors='replace'))
            if not title:
                continue
            label = re.sub(r'\s*\|\s*Full Court Buckets\s*$', '', html.unescape(title.group(1))).strip()
            name = re.sub(r'\s+WNBL\b.*$', '', label).strip()
            key = fold(name)
            if ' ' not in key or key in paths:
                continue
            paths[key] = f'/wnbl/players/{page.parent.name}/'
    if root == ROOT:
        _PATHS = paths
    return paths


def _body(source: str) -> str:
    match = ARTICLE_RE.search(source)
    body = match.group(2) if match else source
    return ASIDE_RE.sub(' ', body)


def retarget_html(source: str, paths: dict[str, str] | None = None) -> str:
    """Send an exact-name link to our page when it currently leaves the site."""
    paths = paths_by_name() if paths is None else paths
    if not paths:
        return source

    def replace(match: re.Match) -> str:
        href = match.group(2)
        path = paths.get(_name_key(_visible(match.group(4))))
        if not path or not external(href):
            return match.group(0)
        if href.rstrip('/') == path.rstrip('/'):
            return match.group(0)
        return f'{match.group(1)}{path}{match.group(3)}{match.group(4)}{match.group(5)}'

    return ANCHOR_RE.sub(replace, source)


def retarget_markdown(source: str, paths: dict[str, str] | None = None) -> str:
    paths = paths_by_name() if paths is None else paths
    if not paths:
        return source

    def replace(match: re.Match) -> str:
        path = paths.get(_name_key(match.group(1)))
        if not path or not external(match.group(2)):
            return match.group(0)
        return f'[{match.group(1)}]({path})'

    return re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', replace, source)


def audit_html(source: str, paths: dict[str, str] | None = None, label: str = '') -> list[str]:
    """Fail when the first own-name link for a covered player is external."""
    paths = paths_by_name() if paths is None else paths
    problems = []
    seen: set[str] = set()
    for match in ANCHOR_RE.finditer(_body(source)):
        key = _name_key(_visible(match.group(4)))
        path = paths.get(key)
        if not path or path in seen:
            continue
        seen.add(path)
        href = html.unescape(match.group(2)).strip()
        if external(href):
            name = _visible(match.group(4))
            problems.append(
                f'{label}: {name} first link is external ({href}); our page is {path}'
            )
    return problems


def audit_news(root: Path | None = None) -> list[str]:
    root = root or ROOT
    paths = paths_by_name(root)
    failures = []
    for page in sorted((root / 'news').glob('*/index.html')):
        text = page.read_text(encoding='utf-8', errors='replace')
        failures.extend(audit_html(text, paths, f'/news/{page.parent.name}/'))
    return failures
