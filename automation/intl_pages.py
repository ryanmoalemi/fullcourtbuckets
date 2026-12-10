#!/usr/bin/env python3
"""Build /overseas/ and /national-teams/ from the checked international files.

Numbers on the page come from those files. A team page is written only when
its record lists at least three unique elements.
"""
from __future__ import annotations

import csv
import html
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPDATED = '2026-12-10'
UPDATED_LABEL = 'Dec 10, 2026'
BASE = 'https://fullcourtbuckets.com'
EM = '\u2014'
EN = '\u2013'

HUBS = {
    'EuroBasket': ('eurobasket', 'EuroBasket'),
    'AmeriCup': ('americup', 'AmeriCup'),
    'Asia Cup': ('asia-cup', 'Asia Cup'),
    'Oceania': ('asia-cup', 'Asia Cup'),
    'AfroBasket': ('afrobasket', 'AfroBasket'),
}


def esc(value) -> str:
    return html.escape('' if value is None else str(value), quote=True)


def check(text: str, label: str) -> str:
    if EM in text or EN in text:
        raise RuntimeError(f'Dash character in {label}')
    if re.search(r'\bESPN\b|\bballdontlie\b', text, re.I):
        raise RuntimeError(f'Banned credit in {label}')
    return text


def logo(name: str) -> str:
    path = ROOT / 'images' / 'international' / 'logos' / f'{name}.webp'
    if not path.is_file():
        return ''
    alt = {
        'galatasaray': 'Galatasaray crest',
        'fiba': 'FIBA logo',
        'euroleague-women': 'EuroLeague Women logo',
    }.get(name, name)
    return f'<img class="logo-inline" src="/images/international/logos/{name}.webp" alt="{esc(alt)}" width="22" height="22">'


def figure(stem: str, alt: str, credit: str, logo: bool = False) -> str:
    hero = ROOT / 'images' / 'international' / f'{stem}-hero.webp'
    if not hero.is_file():
        return ''
    jpg = f'/images/international/{stem}-hero.jpg'
    webp = f'/images/international/{stem}-hero.webp'
    klass = 'intl-photo intl-logo' if logo else 'intl-photo'
    return (
        '<figure class="lead-photo">'
        f'<picture><source srcset="{webp}" type="image/webp">'
        f'<img class="{klass}" src="{jpg}" alt="{esc(alt)}" width="1600" height="900"></picture>'
        f'<figcaption class="intl-credit">{credit}</figcaption></figure>'
    )


def crumbs(items: list[tuple[str, str]]) -> str:
    parts = []
    for i, (name, href) in enumerate(items):
        if i:
            parts.append('<span aria-hidden="true">/</span>')
        if i == len(items) - 1:
            parts.append(f'<span aria-current="page">{esc(name)}</span>')
        else:
            parts.append(f'<a href="{esc(href)}">{esc(name)}</a>')
    return f'<nav class="breadcrumbs" aria-label="Breadcrumb">{"".join(parts)}</nav>'


def ld(title: str, description: str, route: str, trail: list[tuple[str, str]]) -> dict:
    items = []
    for i, (name, href) in enumerate(trail, start=1):
        items.append({
            '@type': 'ListItem',
            'position': i,
            'name': name,
            'item': BASE + href,
        })
    return {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'WebPage',
                'name': title,
                'url': BASE + route,
                'description': description,
                'dateModified': UPDATED,
            },
            {'@type': 'BreadcrumbList', 'itemListElement': items},
        ],
    }


def toc(sections: list[tuple[str, str]]) -> str:
    lis = ''.join(f'<li><a href="#{esc(sid)}">{esc(label)}</a></li>' for sid, label in sections)
    return f'<nav class="intl-toc" aria-label="On this page"><p>On this page</p><ol>{lis}</ol></nav>'


def cards(items: list[tuple[str, str]]) -> str:
    bits = []
    for label, value in items:
        bits.append(f'<div class="intl-card"><span>{esc(label)}</span><b>{esc(value)}</b></div>')
    return f'<div class="intl-cards">{"".join(bits)}</div>'


def table(caption: str, heads: list[str], rows: list[str], label: str) -> str:
    th = ''.join(f'<th scope="col">{esc(h)}</th>' for h in heads)
    return (
        f'<div class="table-scroll" role="region" aria-label="{esc(label)}" tabindex="0">'
        f'<table><caption>{caption}</caption><thead><tr>{th}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def cell_link(name: str, slug: str, slugs: dict) -> str:
    key = (slug or slugs.get(name.casefold()) or '')
    if key and (ROOT / 'wnba' / key / 'index.html').is_file():
        return f'<a href="/wnba/{esc(key)}/">{esc(name)}</a>'
    return esc(name)


def load_slugs(root: Path) -> dict:
    path = root / 'data' / 'wnba' / 'players-index.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    out = {}
    for player in data.get('players') or []:
        name = (player.get('name') or '').casefold()
        if name:
            out[name] = player.get('slug') or ''
    out['migna toure'] = 'mamignan-toure'
    out['migna touré'] = 'mamignan-toure'
    return out


def load_rankings(root: Path) -> list[dict]:
    path = root / 'data' / 'international' / 'national_team_list.csv'
    with path.open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def hub_for(path_text: str) -> tuple[str, str]:
    for key, value in HUBS.items():
        if path_text.startswith(key):
            return value
    return ('eurobasket', 'EuroBasket')


def anchor_for(row: dict) -> str:
    url = row.get('suggested_url') or ''
    match = re.search(r'#([a-z0-9-]+)', url)
    if match:
        return match.group(1)
    slug = url.strip('/').split('/')[-1]
    slug = re.sub(r'\s.*', '', slug)
    return slug or 'team'


def page_slug(row: dict) -> str:
    url = (row.get('suggested_url') or '').split()[0]
    match = re.search(r'/national-teams/([a-z0-9-]+)/', url)
    return match.group(1) if match else ''


def render(part: dict, menu) -> str:
    import build_players
    import site_nav
    import social_meta
    page = build_players.document(
        part['title'], part['description'], part['route'], part['body'], part['graph'], True, menu,
    )
    page = site_nav.install(page, part['route'], menu)
    if part.get('og'):
        alt = esc(part.get('og_alt') or part['title'])
        tags = (
            f'<meta property="og:image" content="{esc(part["og"])}">'
            '<meta property="og:image:width" content="1200">'
            '<meta property="og:image:height" content="630">'
            f'<meta property="og:image:alt" content="{alt}">'
        )
        page = page.replace('</head>', tags + '</head>', 1)
    page = social_meta.social_block(
        page,
        part.get('og') or social_meta.default_image_url(),
        part.get('og_alt') or social_meta.DEFAULT_ALT,
        1200,
        630,
    )
    if '/assets/intl.css' not in page:
        page = page.replace('</head>', '<link rel="stylesheet" href="/assets/intl.css"></head>', 1)
    check(page, part['route'])
    return page


def write_page(root: Path, part: dict, menu) -> None:
    html_text = render(part, menu)
    relative = part['route'].strip('/') + '/index.html'
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_text, encoding='utf-8')


def sources_block(items: list[tuple[str, str]]) -> str:
    lis = ''.join(
        f'<li><a href="{esc(url)}" target="_blank" rel="noopener">{esc(name)}</a></li>'
        for name, url in items
    )
    return (
        '<section class="section" id="sources"><h2>Notes and sources</h2>'
        f'<p class="intl-note">Updated {UPDATED_LABEL}. Dates on this page are America/Los_Angeles unless a source names another clock.</p>'
        f'<ul>{lis}</ul>'
        '<p class="intl-note">Full Court Buckets rankings, placement rows and stat lines on these pages are free to use and republish (CC0). Photos keep the license in the credit line.</p>'
        '</section>'
    )


def layout(intro: str, photo: str, sections: list[tuple[str, str, str]], notes: str) -> str:
    items = [(sid, label) for sid, label, _html in sections] + [('sources', 'Notes and sources')]
    toc_html = toc(items)
    body = ''.join(f'<section class="section" id="{esc(sid)}"><h2>{esc(label)}</h2>{inner}</section>' for sid, label, inner in sections)
    return (
        f'<div class="intl-intro"><div>{intro}</div>{photo}</div>'
        f'<div class="intl-layout">{toc_html}<div>{body}{notes}</div></div>'
    )
