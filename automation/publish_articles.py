#!/usr/bin/env python3
"""Turn content/articles/<slug>/ into the news pages the site already uses.

A folder holds article.md and photo.jpg. This writes news/<slug>/index.html from
the shared article chrome, the root redirect, the hero and social images, and the
listings the last recap was added to. Running it again changes nothing.
"""
from __future__ import annotations

from datetime import date, datetime
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'automation'))

import bref_player_links  # noqa: E402
import internal_links as links  # noqa: E402
import news_heroes  # noqa: E402
import rss_feed  # noqa: E402
import site_nav  # noqa: E402
import team_coverage  # noqa: E402

CONTENT = ROOT / 'content' / 'articles'
SHELL_PAGE = ROOT / 'news' / 'dream-valkyries-finals-game-1-recap' / 'index.html'
DISCLAIMER = '21+. Gamble responsibly. 1-800-GAMBLER.'
BETTING_RE = re.compile(r'betting odds|DraftKings|moneyline|Gamble responsibly', re.I)
SIZES = '(max-width: 900px) calc(94vw - 40px), 842px'
BROADCAST_STYLE = 'font-size:14px;color:#8a877f;margin:18px 0 0'
TRACKER_PATH = '/news/2026-wnba-finals-ratings-tracker/'


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def parse_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith('---'):
        raise ValueError('article.md must start with front matter')
    parts = text.split('---', 2)
    if len(parts) < 3:
        raise ValueError('article.md front matter is not closed')
    meta: dict = {}
    key = None
    for line in parts[1].splitlines():
        if not line.strip():
            continue
        stripped = line.strip()
        if stripped.startswith('- ') and key:
            meta.setdefault(key, [])
            if not isinstance(meta[key], list):
                raise ValueError(f'{key} mixes a value and a list')
            meta[key].append(stripped[2:].strip().strip('"').strip("'"))
            continue
        name, _, raw = line.partition(':')
        name = name.strip()
        raw = raw.strip()
        key = name
        if not raw:
            meta[name] = []
        elif raw.startswith('[') and raw.endswith(']'):
            meta[name] = [
                item.strip().strip('"').strip("'")
                for item in raw[1:-1].split(',')
                if item.strip()
            ]
        else:
            meta[name] = raw.strip('"').strip("'")
    return meta, parts[2].strip('\n')


def inline(text: str) -> str:
    def link(label: str, href: str) -> str:
        if href.startswith('#'):
            return f'<a class="inline-link" href="{esc(href)}">{esc(label)}</a>'
        return (
            f'<a class="inline-link" href="{esc(href)}" target="_blank" '
            f'rel="{"nofollow noopener" if BETTING_HOST_RE.search(href) else "noopener"}">'
            f'{esc(label)}</a>'
        )

    parts = re.split(r'(\[[^\]]+\]\([^)]+\))', text)
    out = []
    for part in parts:
        match = re.fullmatch(r'\[([^\]]+)\]\(([^)]+)\)', part)
        if match:
            out.append(link(match.group(1), match.group(2)))
        else:
            out.append(esc(part))
    rendered = ''.join(out)
    return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', rendered)


BETTING_HOST_RE = re.compile(r'//(?:[a-z0-9-]+\.)*(?:draftkings|kalshi|dunkelindex|fanduel|betmgm|caesars|polymarket)\.', re.I)
DYNAMIC_LINE_RE = re.compile(r'\{dynamic:([a-z0-9-]+)\}')
# A hand-checked, time-sensitive paragraph: "[dynamic:kind] text". Kept as written,
# marked so readers and checks know it changes (injuries, odds, ticket prices).
MANUAL_DYNAMIC_RE = re.compile(r'^\[dynamic:([a-z0-9-]+)\]\s+(.*)$', re.S)
TABLE_SEPARATOR_RE = re.compile(r'^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$')


def table_cells(line: str) -> list[str]:
    row = line.strip()
    if row.startswith('|'):
        row = row[1:]
    if row.endswith('|'):
        row = row[:-1]
    return [cell.strip() for cell in row.split('|')]


def column_label(cell: str) -> str:
    """Visible header text, without markdown, for the mobile card label."""
    plain = re.sub(r'\*\*([^*]+)\*\*', r'\1', cell)
    plain = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', plain)
    return re.sub(r'\s+', ' ', plain).strip()


def cell_classes(index: int, label: str, cell: str) -> str:
    """Balance columns stay prominent. A leading minus is a shortfall, not a new number."""
    if index == 0:
        return ''
    plain = column_label(cell)
    classes = []
    if re.search(r'\bbalance\b', label, re.I):
        classes.append('is-balance')
    if re.match(r'^-\$?[\d,]', plain):
        classes.append('is-shortfall')
    return f' class="{" ".join(classes)}"' if classes else ''


def heading_slug(text: str) -> str:
    plain = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    plain = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', plain)
    plain = plain.lower()
    plain = re.sub(r'[^a-z0-9]+', '-', plain).strip('-')
    return plain or 'section'


def unique_id(base: str, used: set[str]) -> str:
    slug = base or 'section'
    candidate = slug
    number = 2
    while candidate in used:
        candidate = f'{slug}-{number}'
        number += 1
    used.add(candidate)
    return candidate


def cap_scenario_cards(rows: list[str]) -> str:
    """One card per cap scenario, using the same dollar amounts as the table."""
    import fcb_card
    labels = ('$7.00M cap', '$7.50M cap', '$7.91M cap')
    cards = []
    for cells in (table_cells(row) for row in rows[2:]):
        tiles = ''.join(
            fcb_card.stat_tile(esc(cell), label) for cell, label in zip(cells[1:4], labels)
        )
        cards.append(
            f'<div class="fcb-card"><div class="card-body"><h3>{inline(cells[0])}</h3>'
            f'<div class="stat-tiles tiles-3">{tiles}</div></div></div>'
        )
    return f'<div id="cap-cards">{"".join(cards)}</div>'


def scoring_tiles(value: str) -> str:
    """Tiles for Mitchell's season line. Empty when the sentence is a different claim."""
    import fcb_card
    match = re.search(
        r'averaged ([\d.]+) points.*?([\d.]+)% from the field, ([\d.]+)% from three and ([\d.]+)% at the line',
        value,
    )
    if not match:
        return ''
    pts, fg, threes, ft = match.groups()
    tiles = (
        fcb_card.stat_tile(pts, 'PTS/G')
        + fcb_card.stat_tile(f'{fg}%', 'FG%')
        + fcb_card.stat_tile(f'{threes}%', '3P%')
        + fcb_card.stat_tile(f'{ft}%', 'FT%')
    )
    return f'<div class="stat-tiles">{tiles}</div>'


def table_html(rows: list[str], table_id: str = '') -> str:
    """Render a pipe table (header row, --- separator, body rows) as a scrollable table."""
    header = table_cells(rows[0])
    body = [table_cells(row) for row in rows[2:]]
    labels = [column_label(cell) for cell in header]
    head_html = ''.join(f'<th scope="col">{inline(cell)}</th>' for cell in header)
    body_rows = []
    for cells in body:
        cells = (cells + [''] * len(header))[:len(header)]
        tds = []
        for index, cell in enumerate(cells):
            label = labels[index] if index < len(labels) else ''
            attrs = f' data-label="{esc(label)}"' if label else ''
            attrs += cell_classes(index, label, cell)
            tds.append(f'<td{attrs}>{inline(cell)}</td>')
        body_rows.append('<tr>' + ''.join(tds) + '</tr>')
    id_attr = f' id="{esc(table_id)}"' if table_id else ''
    return (
        f'<div class="table-wrap"{id_attr}><table>'
        f'<thead><tr>{head_html}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody>'
        '</table></div>'
    )


_FACE_IMG_RE = re.compile(r'<img class="roster-face" src="([^"]+)"[^>]*>')


def drop_repeated_faces(table: str) -> str:
    """A headshot in every row (Mitchell on each scenario) is clutter. One-row faces stay."""
    rows = re.findall(r'<tr>(.*?)</tr>', table, re.S)
    body = rows[1:]
    if len(body) < 2:
        return table
    per_row = [set(_FACE_IMG_RE.findall(row)) for row in body]
    common = set(per_row[0])
    for row_faces in per_row[1:]:
        common &= row_faces
    for src in common:
        table = re.sub(rf'<img class="roster-face" src="{re.escape(src)}"[^>]*>', '', table)
    return table


# Data notes (Ryan, Oct. 27, 2026): "Data through / Methods / Source / Download"
# paragraphs never sit between a heading and its table. The builder moves each one
# to a small muted caption directly below the next table in its section.
NOTE_RE = re.compile(r'^(?:\*\*)?(?:Data through|Methods(?: and sources)?:|Sources?:|Download \(CC0\):)', re.I)
KEY_FINDING_RE = re.compile(r'^(?:\*\*)?Key (?:finding|fact):(?:\*\*)?\s*', re.I)
NOTE_PARTS_RE = re.compile(r'(?=(?:Data through|Methods(?: and sources)?:|Sources?:|Download \(CC0\):))')


def note_text(text: str) -> str:
    """Order a data note as: Source. Data through. Methods. Download CSV (CC0)."""
    parts = [part.strip() for part in NOTE_PARTS_RE.split(text) if part.strip()]
    def rank(part: str) -> int:
        low = part.lower()
        if low.startswith('source'):
            return 0
        if low.startswith('data through'):
            return 1
        if low.startswith('method'):
            return 2
        if low.startswith('download'):
            return 3
        return 4
    out = []
    for part in sorted(parts, key=rank):
        if part.lower().startswith('download (cc0):'):
            link = part.split(':', 1)[1].strip()
            match = re.match(r'\[[^\]]*\]\(([^)]+)\)', link)
            part = f'[Download CSV (CC0)]({match.group(1)})' if match else 'Download (CC0): ' + link
        if part and part[-1] not in '.)!?':
            part += '.'
        out.append(part)
    return ' '.join(out)


def place_notes(blocks: list) -> list:
    """Attach each data note directly below a table in its section.

    A note goes under the next table in its section; if the section has no later
    table, under the section's last earlier table; if it has none, at section end.
    """
    sections: list[list] = [[]]
    for kind, value in blocks:
        if kind == 'h2':
            sections.append([])
        if kind == 'p' and isinstance(value, str):
            value = KEY_FINDING_RE.sub('', value)
            if NOTE_RE.match(value):
                kind, value = 'note', value.replace('**', '')
        sections[-1].append((kind, value))
    out: list = []
    for section in sections:
        notes: dict[int, list] = {}
        body = []
        tables = [i for i, (kind, _) in enumerate(section) if kind == 'table']
        for i, (kind, value) in enumerate(section):
            if kind != 'note':
                continue
            later = [t for t in tables if t > i]
            earlier = [t for t in tables if t < i]
            target = later[0] if later else (earlier[-1] if earlier else len(section))
            notes.setdefault(target, []).append(value)
        for i, block in enumerate(section):
            if block[0] != 'note':
                body.append(block)
            if i in notes:
                body.extend(('note', text) for text in notes[i])
        body.extend(('note', text) for text in notes.get(len(section), []))
        out.extend(body)
    return out


# In-body photo line (docs/style-guide.md): every photo is a 16:9 file, licensed and credited.
# !photo: /images/articles/<slug>/<name>.jpg | alt text | Photo: Author, LICENSE, via Wikimedia Commons | credit url | license url | focal
SUB_HEADING_CSS = ('<style class="sub-h-css">.article h3.sub-h3{margin:26px 0 10px;font:800 24px/1.1 Barlow,sans-serif;'
                   'color:#fff}.article h4.sub-h4{margin:18px 0 6px;font:700 18px/1.25 Barlow,sans-serif;color:#ff9800}</style>')
BODY_PHOTO_RE = re.compile(r'!photo:\s*(.+)')
# !chart: /images/articles/<slug>/chart.png | alt text | caption
CHART_RE = re.compile(r'!chart:\s*(.+)')
SCATTER_RE = re.compile(r'!scatter:\s*(.+)')
# !card: Name | identity | 39=PTS | 15-26=FG | takeaway | credit | wnba-slug | optional /images/ path
# !note: one methods line, rendered as .section-note and not moved by place_notes
# !open: class-name  and  !close:  wrap the next blocks in a div (for a card grid).
CARD_RE = re.compile(r'!card:\s*(.+)')
# !video: <11-character YouTube id> | accessible title | caption (markdown links allowed)
# Renders a responsive 16:9 youtube-nocookie.com iframe that loads lazily.
VIDEO_RE = re.compile(r'!video:\s*(.+)')
YOUTUBE_ID_RE = re.compile(r'[A-Za-z0-9_-]{11}')
VIDEO_CSS = ('<style class="video-css">.article figure.video-embed{margin:22px 0}'
             '.article figure.video-embed .video-frame{position:relative;width:100%;aspect-ratio:16/9;'
             'background:#000;border-radius:8px;overflow:hidden}'
             '.article figure.video-embed iframe{position:absolute;inset:0;width:100%;height:100%;border:0}'
             '.article figure.video-embed figcaption{margin-top:8px}</style>')
SNOTE_RE = re.compile(r'!note:\s*(.+)')
OPEN_RE = re.compile(r'^!open:\s*([a-z][a-z0-9-]*)\s*$')
CLOSE_RE = re.compile(r'^!close:\s*$')
ODD_RE = re.compile(r'^!odd:\s*(.+)$')
_PLAYER_CELL_RE = re.compile(r'<a class="inline-link" href="(/wnba/([a-z0-9-]+)/)"')
_WNBL_CELL_RE = re.compile(r'<a class="inline-link" href="(/wnbl/players/([a-z0-9-]+)/)"')
_NON_PLAYER_SLUGS = frozenset({
    'teams', 'assets', 'couples', 'viewership-attendance', 'team-revenue',
    'owners', 'where-to-watch', 'finals', 'data',
})
_LICENSED_SLUGS: set[str] | None = None


def ensure_body_photo_files(src: str, webp: str, root: Path | None = None) -> str:
    """Make sure an in-body <picture> has a file to load and return the <img> src to use.

    The webp is the source. The jpg is only a fallback, and optimize_images.py drops a
    bulky one once the webp exists. A missing jpg is not rebuilt (that put 100 to 300 KB
    files back on every publish run): the <img> points at the webp instead.
    A missing webp is built from the jpg at the site's article quality.
    If neither exists, stop the build."""
    root = root or ROOT
    jpg_path, webp_path = root / src.lstrip('/'), root / webp.lstrip('/')
    if jpg_path.is_file() and webp_path.is_file():
        return src
    if not jpg_path.is_file() and not webp_path.is_file():
        raise SystemExit(f'in-body photo missing: {src} (and {webp})')
    if not jpg_path.is_file():
        return webp
    import optimize_images as opt
    opt.save_webp(opt.load_image(jpg_path), webp_path, opt.quality_for(webp.lstrip('/'), False))
    return src


def body_photo_html(parts: list) -> str:
    src, alt, credit = parts[0], parts[1], parts[2]
    credit_url = parts[3] if len(parts) > 3 else ''
    license_url = parts[4] if len(parts) > 4 else ''
    focal = parts[5] if len(parts) > 5 and parts[5] else 'center 20%'
    webp = src.rsplit('.', 1)[0] + '.webp'
    img_src = ensure_body_photo_files(src, webp)
    small = src.rsplit('.', 1)[0] + '-1200.webp'
    if (ROOT / small.lstrip('/')).is_file():
        srcset = f'{esc(small)} 1200w, {esc(webp)} 1600w'
        sizes = ' sizes="(max-width: 900px) calc(94vw - 40px), 842px"'
    else:
        srcset = esc(webp)
        sizes = ''
    return (
        f'<figure class="inline-photo body-photo"><picture><source srcset="{srcset}" type="image/webp"{sizes}>'
        f'<img src="{esc(img_src)}" alt="{esc(alt)}" width="1600" height="900" loading="lazy" decoding="async" '
        f'style="object-position:{esc(focal)}"></picture>'
        f'<figcaption>{caption_html(credit, credit_url, license_url)}</figcaption></figure>'
    )


def licensed_slugs() -> set[str]:
    """Players with a licensed photograph, not an AI illustration."""
    global _LICENSED_SLUGS
    if _LICENSED_SLUGS is None:
        path = ROOT / 'content' / 'player-photographs.json'
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            data = {}
        _LICENSED_SLUGS = {str(slug) for slug in (data.get('slugs') or [])}
    return _LICENSED_SLUGS


def face_html(slug: str) -> str:
    """Circle headshot for a licensed portrait.webp. Empty when the repo has none."""
    if not slug or slug in _NON_PLAYER_SLUGS or slug not in licensed_slugs():
        return ''
    rel = f'/images/players/{slug}/portrait.webp'
    if not (ROOT / rel.lstrip('/')).is_file():
        return ''
    return (
        f'<img class="roster-face" src="{esc(rel)}" alt="" width="32" height="32" '
        f'loading="lazy" decoding="async">'
    )


def wnbl_face_html(slug: str) -> str:
    """Circle headshot from the WNBL player page, when that file is in the repo."""
    if not slug:
        return ''
    rel = f'/images/wnbl/players/{slug}.webp'
    if not (ROOT / rel.lstrip('/')).is_file():
        return ''
    return (
        f'<img class="roster-face" src="{esc(rel)}" alt="" width="32" height="32" '
        f'loading="lazy" decoding="async">'
    )


def decorate_player_cells(table: str) -> str:
    """Put the licensed headshot immediately before each player-page link in a table."""
    def repl(match: re.Match) -> str:
        face = face_html(match.group(2))
        return (face + match.group(0)) if face else match.group(0)

    def repl_wnbl(match: re.Match) -> str:
        face = wnbl_face_html(match.group(2))
        return (face + match.group(0)) if face else match.group(0)

    table = _PLAYER_CELL_RE.sub(repl, table)
    return _WNBL_CELL_RE.sub(repl_wnbl, table)


def player_card_html(parts: list) -> str:
    """One compact player card. Tiles are value=LABEL. Slug is optional and last."""
    import fcb_card
    name = parts[0] if parts else ''
    identity = parts[1] if len(parts) > 1 else ''
    tiles_raw = []
    rest = []
    for part in parts[2:]:
        if '=' in part and not rest:
            value, label = part.split('=', 1)
            tiles_raw.append((value.strip(), label.strip()))
        else:
            rest.append(part)
    takeaway = rest[0] if rest else ''
    credit = rest[1] if len(rest) > 1 else ''
    slug = rest[2].strip() if len(rest) > 2 else ''
    image = rest[3].strip() if len(rest) > 3 else ''
    tiles = ''.join(fcb_card.stat_tile(esc(value), esc(label)) for value, label in tiles_raw)
    custom = image.startswith('/images/') and (ROOT / image.lstrip('/')).is_file()
    if custom:
        face = (
            f'<img class="face" src="{esc(image)}" alt="" width="200" height="200" '
            'loading="lazy" decoding="async">'
        )
        title = (
            f'<h3><a href="/wnba/{esc(slug)}/">{esc(name)}</a></h3>'
            if slug else f'<h3>{esc(name)}</h3>'
        )
    elif slug:
        face = fcb_card._face(slug, name)
        title = f'<h3><a href="/wnba/{esc(slug)}/">{esc(name)}</a></h3>'
    else:
        face = f'<span class="av" aria-hidden="true">{esc(fcb_card._initials(name))}</span>'
        title = f'<h3>{esc(name)}</h3>'
    ident = f'<p class="early-line">{esc(identity)}</p>' if identity else ''
    body = f'<p>{inline(takeaway)}</p>' if takeaway else ''
    cred = fcb_card.card_credit(inline(credit)) if credit else ''
    tile_extra = f'tiles-{len(tiles_raw)}' if len(tiles_raw) in (2, 3) else ''
    tile_html = fcb_card.stat_tiles(tiles, tile_extra) if tiles else ''
    return (
        fcb_card.card_open()
        + '<div class="card-body">'
        + f'<div class="card-head">{face}<div class="card-title">{title}{ident}</div></div>'
        + tile_html
        + body
        + cred
        + '</div>'
        + fcb_card.card_close()
    )


def scatter_html(path: str) -> str:
    """Volume vs efficiency chart. The JSON is embedded so the page does not wait on a second file."""
    import json
    file_path = ROOT / path.lstrip('/')
    if not file_path.is_file():
        raise SystemExit(f'scatter data missing: {path}')
    payload = json.loads(file_path.read_text(encoding='utf-8'))
    blob = json.dumps(payload, ensure_ascii=False).replace('<', '\\u003c')
    found = []
    for row in payload.get('points') or []:
        team = row.get('team') or ''
        if team and team not in found:
            found.append(team)
    teams = ['All'] + sorted(found)
    options = ''.join(f'<option value="{esc(team)}">{esc(team)}</option>' for team in teams)
    return (
        '<figure class="scatter no-crop" id="wnbl-scatter">'
        '<div class="scatter-bar"><label for="wnbl-team-filter">Team '
        f'<select id="wnbl-team-filter">{options}</select></label></div>'
        '<svg viewBox="0 0 640 420" role="img" aria-labelledby="scatter-title scatter-desc">'
        '<title id="scatter-title">Field-goal attempts per 40 minutes against true shooting</title>'
        '<desc id="scatter-desc">Each dot is one WNBA player in the WNBL. '
        'Use the team menu to dim the other clubs. Tab to a dot for her rates.</desc>'
        '</svg>'
        '<p id="wnbl-scatter-tip" class="scatter-tip" role="status">Tab to a dot, or hover it, for her rates.</p>'
        f'<script type="application/json" id="wnbl-chart-data">{blob}</script>'
        '</figure>'
    )


def chart_html(parts: list) -> str:
    """A shareable chart. class=chart keeps the crop rules from slicing it."""
    src = parts[0] if parts else ''
    alt = parts[1] if len(parts) > 1 else ''
    caption = parts[2] if len(parts) > 2 else ''
    path = ROOT / src.lstrip('/')
    if not path.is_file():
        # Image optimization drops a PNG once the WebP sibling is the file that ships.
        webp = path.with_suffix('.webp')
        if path.suffix.lower() != '.webp' and webp.is_file():
            path = webp
            src = '/' + webp.relative_to(ROOT).as_posix()
        else:
            raise SystemExit(f'chart missing: {src}')
    from PIL import Image
    with Image.open(path) as im:
        width, height = im.size
    cap = f'<figcaption>{inline(caption)}</figcaption>' if caption else ''
    return (
        f'<figure class="chart no-crop"><img src="{esc(src)}" alt="{esc(alt)}" '
        f'width="{width}" height="{height}" loading="lazy" decoding="async">'
        f'{cap}</figure>'
    )


def video_html(parts: list) -> str:
    """A responsive, privacy-friendly YouTube embed: 16:9, lazy, youtube-nocookie.com."""
    video_id = parts[0] if parts else ''
    title = parts[1] if len(parts) > 1 else ''
    caption = parts[2] if len(parts) > 2 else ''
    if not YOUTUBE_ID_RE.fullmatch(video_id):
        raise SystemExit(f'!video needs an 11-character YouTube id, got {video_id!r}')
    if not title:
        raise SystemExit(f'!video {video_id} needs an accessible title')
    watch = f'https://www.youtube.com/watch?v={video_id}'
    cap = (f'<figcaption>{inline(caption)} '
           f'<a class="inline-link" href="{esc(watch)}" target="_blank" rel="noopener">Watch on YouTube</a>.</figcaption>')
    return (
        '<figure class="video-embed"><div class="video-frame">'
        f'<iframe src="https://www.youtube-nocookie.com/embed/{video_id}?rel=0" title="{esc(title)}" '
        'loading="lazy" referrerpolicy="strict-origin-when-cross-origin" '
        'allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; web-share" '
        'allowfullscreen></iframe></div>'
        f'{cap}</figure>'
    )


def cell_sort_number(text: str):
    """Number a table cell sorts by. A percent sign means the percentage, not the makes."""
    import re
    raw = (text or '').replace('\u2212', '-').strip()
    percents = re.findall(r'(\d+(?:\.\d+)?)\s*%', raw)
    if percents:
        return float(percents[-1])
    cleaned = re.sub(r'[^0-9.\-]', '', raw)
    match = re.match(r'-?\d+(?:\.\d+)?', cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


_SORT_JS = r'''<script>(function(){
function fcbNum(text){
  text=String(text||"").replace(/\u2212/g,"-").trim();
  var pct=text.match(/(\d+(?:\.\d+)?)\s*%/g);
  if(pct){return parseFloat(pct[pct.length-1]);}
  var cleaned=text.replace(/[^0-9.\-]/g,"");
  if(cleaned===""||cleaned==="-"||cleaned==="."||cleaned==="-."){return NaN;}
  return parseFloat(cleaned);
}
function fcbTable(node){
  if(!node){return null;}
  if(node.tagName==="TABLE"){return node;}
  return node.querySelector("table");
}
function fcbSort(node, idx, dir){
  var table=fcbTable(node);
  if(!table){return;}
  var body=table.tBodies[0];
  if(!body){return;}
  var ths=table.querySelectorAll("thead th");
  ths.forEach(function(h){h.removeAttribute("data-sort");});
  if(ths[idx]){ths[idx].setAttribute("data-sort", dir);}
  var rows=Array.prototype.slice.call(body.rows);
  rows.sort(function(a,b){
    var at=(a.cells[idx]?a.cells[idx].innerText:"").trim();
    var bt=(b.cells[idx]?b.cells[idx].innerText:"").trim();
    var an=fcbNum(at), bn=fcbNum(bt);
    var c;
    if(at!==""&&bt!==""&&!isNaN(an)&&!isNaN(bn)&&/[0-9]/.test(at)&&/[0-9]/.test(bt)){c=an-bn;}
    else {c=at.localeCompare(bt);}
    return dir==="asc"?c:-c;
  });
  rows.forEach(function(r){body.appendChild(r);});
}
window.fcbSortTable=fcbSort;
document.querySelectorAll(".article table").forEach(function(table){
  table.querySelectorAll("thead th").forEach(function(th, idx){
    th.style.cursor="pointer";
    th.title="Sort by this column";
    th.addEventListener("click", function(){
      var next=th.getAttribute("data-sort")==="asc"?"desc":"asc";
      fcbSort(table, idx, next);
    });
  });
});
document.querySelectorAll(".mobile-sort").forEach(function(bar){
  var table=fcbTable(document.getElementById(bar.getAttribute("data-sort-for")));
  if(!table){return;}
  bar.querySelectorAll("button").forEach(function(btn){
    btn.addEventListener("click", function(){
      var label=btn.getAttribute("data-col");
      var idx=0;
      table.querySelectorAll("thead th").forEach(function(th,i){
        if(th.innerText.trim()===label){idx=i;}
      });
      fcbSort(table, idx, btn.getAttribute("data-dir")||"desc");
      bar.querySelectorAll("button").forEach(function(b){b.setAttribute("aria-pressed","false");});
      btn.setAttribute("aria-pressed","true");
    });
  });
});
})();</script>'''


def sort_script() -> str:
    """Click a header to sort that article table. A percent sign sorts by the percentage."""
    return _SORT_JS


def mobile_sort_html(table_id: str = 'wnba-roundup') -> str:
    """Short sort control for the stacked mobile cards. Hidden on wide screens."""
    return (
        f'<div class="mobile-sort" data-sort-for="{esc(table_id)}">'
        '<span class="mobile-sort-label">Sort</span>'
        '<button type="button" data-col="PPG" data-dir="desc">Points</button>'
        '<button type="button" data-col="MPG" data-dir="desc">Minutes</button>'
        '<button type="button" data-col="WNBL team" data-dir="asc">Team</button>'
        '</div>'
    )


def odds_html(rows: list[str]) -> str:
    """No. 1 odds bars for the Halloween Game 7 preview. CSS animates the fill."""
    cards = []
    for raw in rows:
        parts = [part.strip() for part in raw.split('|')]
        name = parts[0] if parts else ''
        pct = (parts[1] if len(parts) > 1 else '0').rstrip('%')
        detail = parts[2] if len(parts) > 2 else ''
        top = len(parts) > 3 and parts[3].lower() == 'top'
        try:
            width = max(0.0, min(100.0, float(pct)))
        except ValueError:
            width = 0.0
        cards.append(
            f'<div class="hw-odd{" hw-odd-top" if top else ""}">'
            f'<div class="hw-odd-name">{inline(name)}</div>'
            f'<div class="hw-odd-track"><span class="hw-odd-bar" style="--p:{width:.1f}"></span></div>'
            f'<div class="hw-odd-pct">{esc(pct)}%</div>'
            f'<div class="hw-odd-meta">{inline(detail)}</div>'
            f'</div>'
        )
    return '<div class="hw-lottery">' + ''.join(cards) + '</div>'


def body_html(markdown: str, table_headshots: bool = False, sortable: bool = False) -> str:
    blocks: list[str] = []
    paragraph: list[str] = []
    bullets: list[str] = []
    table: list[str] = []
    odds: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph:
            return
        text = ' '.join(part.strip() for part in paragraph).strip()
        paragraph.clear()
        if text:
            blocks.append(('p', text))

    def flush_bullets() -> None:
        if not bullets:
            return
        blocks.append(('ul', list(bullets)))
        bullets.clear()

    def flush_odds() -> None:
        if not odds:
            return
        blocks.append(('odds', list(odds)))
        odds.clear()

    pending_table_id = ''

    def flush_table() -> None:
        nonlocal pending_table_id
        if not table:
            return
        table_id = pending_table_id
        pending_table_id = ''
        if len(table) >= 2 and TABLE_SEPARATOR_RE.match(table[1].strip()):
            blocks.append(('table', (list(table), table_id)))
        else:
            # Not a real table (no separator row): keep the text as a paragraph.
            paragraph.extend(table)
            flush_paragraph()
        table.clear()

    table_id_re = re.compile(r'^\{#([a-z][a-z0-9-]*)\}$')
    for line in markdown.splitlines():
        id_line = table_id_re.fullmatch(line.strip())
        if id_line:
            flush_paragraph()
            flush_bullets()
            flush_odds()
            flush_table()
            pending_table_id = id_line.group(1)
            continue
        if line.strip().startswith('|'):
            flush_paragraph()
            flush_bullets()
            flush_odds()
            table.append(line.strip())
            continue
        flush_table()
        odd = ODD_RE.match(line.strip())
        if odd:
            flush_paragraph()
            flush_bullets()
            odds.append(odd.group(1))
            continue
        flush_odds()
        if not line.strip():
            flush_paragraph()
            flush_bullets()
            continue
        dyn = DYNAMIC_LINE_RE.fullmatch(line.strip())
        if dyn:
            flush_paragraph()
            flush_bullets()
            blocks.append(('dynamic', dyn.group(1)))
            continue
        if line.startswith('## '):
            flush_paragraph()
            flush_bullets()
            pending_table_id = ''
            blocks.append(('h2', line[3:].strip()))
            continue
        photo = BODY_PHOTO_RE.fullmatch(line.strip())
        if photo:
            flush_paragraph()
            flush_bullets()
            blocks.append(('photo', [x.strip() for x in photo.group(1).split('|')]))
            continue
        chart = CHART_RE.fullmatch(line.strip())
        if chart:
            flush_paragraph()
            flush_bullets()
            blocks.append(('chart', [x.strip() for x in chart.group(1).split('|')]))
            continue
        scatter = SCATTER_RE.fullmatch(line.strip())
        if scatter:
            flush_paragraph()
            flush_bullets()
            blocks.append(('scatter', scatter.group(1).strip()))
            continue
        video = VIDEO_RE.fullmatch(line.strip())
        if video:
            flush_paragraph()
            flush_bullets()
            blocks.append(('video', [x.strip() for x in video.group(1).split('|')]))
            continue
        card = CARD_RE.fullmatch(line.strip())
        if card:
            flush_paragraph()
            flush_bullets()
            blocks.append(('card', [x.strip() for x in card.group(1).split('|')]))
            continue
        opened = OPEN_RE.fullmatch(line.strip())
        if opened:
            flush_paragraph()
            flush_bullets()
            blocks.append(('open', opened.group(1)))
            continue
        if CLOSE_RE.fullmatch(line.strip()):
            flush_paragraph()
            flush_bullets()
            blocks.append(('close', ''))
            continue
        snote = SNOTE_RE.fullmatch(line.strip())
        if snote:
            flush_paragraph()
            flush_bullets()
            blocks.append(('snote', snote.group(1).strip()))
            continue
        if line.startswith('### ') or line.startswith('#### '):
            flush_paragraph()
            flush_bullets()
            level = 'h4' if line.startswith('#### ') else 'h3'
            blocks.append((level, line.split(' ', 1)[1].strip()))
            continue
        if line.startswith('- '):
            flush_paragraph()
            bullets.append(line[2:].strip())
            continue
        pending_table_id = ''
        paragraph.append(line.strip())
    flush_table()
    flush_paragraph()
    flush_bullets()
    flush_odds()
    blocks = place_notes(blocks)

    html_blocks = []
    first = True
    disclaimer = False
    used_ids: set[str] = set()
    for kind, value in blocks:
        anchor = ''
        explicit_id = ''
        if kind in ('h2', 'h3', 'h4'):
            match = re.search(r'\s+\{#([a-z][a-z0-9-]*)\}$', value)
            if match:
                explicit_id = match.group(1)
                value = value[:match.start()]
        if kind == 'h2':
            slug = unique_id(explicit_id or heading_slug(value), used_ids)
            html_blocks.append(
                f'<h2 class="section-title" id="{esc(slug)}">{esc(value)}</h2>'
            )
            continue
        if kind == 'photo':
            html_blocks.append(body_photo_html(value))
            continue
        if kind == 'chart':
            html_blocks.append(chart_html(value))
            continue
        if kind == 'scatter':
            html_blocks.append(scatter_html(value))
            continue
        if kind == 'video':
            if not any('video-css' in b for b in html_blocks):
                html_blocks.append(VIDEO_CSS)
            html_blocks.append(video_html(value))
            continue
        if kind == 'card':
            html_blocks.append(player_card_html(value))
            continue
        if kind == 'open':
            html_blocks.append(f'<div class="{esc(value)}">')
            continue
        if kind == 'close':
            html_blocks.append('</div>')
            continue
        if kind == 'snote':
            import fcb_card
            html_blocks.append(fcb_card.section_note(inline(value)))
            continue
        if kind == 'odds':
            html_blocks.append(odds_html(value))
            continue
        if kind in ('h3', 'h4'):
            if explicit_id:
                used_ids.add(explicit_id)
                anchor = f' id="{esc(explicit_id)}"'
            if not any('sub-h-css' in b for b in html_blocks):
                html_blocks.append(SUB_HEADING_CSS)
            html_blocks.append(f'<{kind} class="sub-{kind}"{anchor}>{inline(value)}</{kind}>')
            continue
        if kind == 'ul':
            items = ''.join(f'<li>{inline(item)}</li>' for item in value)
            html_blocks.append(f'<ul>{items}</ul>')
            continue
        if kind == 'table':
            rows, table_id = value
            table_id = unique_id(table_id or 'data-table', used_ids)
            rendered = table_html(rows, table_id)
            if table_headshots:
                rendered = decorate_player_cells(rendered)
                rendered = drop_repeated_faces(rendered)
            if table_id == 'cap-table':
                html_blocks.append(cap_scenario_cards(rows))
            html_blocks.append(rendered)
            continue
        if kind == 'note':
            html_blocks.append(
                f'<p class="table-note" data-fcb-dynamic="data-note" data-fcb-source="manual" '
                f'data-fcb-updated="{date.today().isoformat()}">{inline(note_text(value))}</p><!--/fcb-dynamic-->')
            continue
        if kind == 'dynamic':
            # Body is filled by automation/dynamic_sections.py (same workflow run).
            html_blocks.append(
                f'<div data-fcb-dynamic="{esc(value)}" data-fcb-source="data/games data/finals-schedule.json" '
                f'data-fcb-updated=""></div><!--/fcb-dynamic-->')
            continue
        manual = MANUAL_DYNAMIC_RE.match(value) if kind == 'p' else None
        if manual:
            html_blocks.append(
                f'<p data-fcb-dynamic="{esc(manual.group(1))}" data-fcb-source="manual" '
                f'data-fcb-updated="{date.today().isoformat()}">{inline(manual.group(2))}</p><!--/fcb-dynamic-->')
            if BETTING_RE.search(value) and DISCLAIMER not in markdown and not disclaimer:
                html_blocks.append(f'<p>{esc(DISCLAIMER)}</p>')
                disclaimer = True
            continue
        if value.startswith('TV: ') and not first:
            # The closing broadcast line keeps its small grey style on every rebuild.
            html_blocks.append(f'<p class="broadcast-line" style="{BROADCAST_STYLE}">{inline(value)}</p>')
            continue
        html_blocks.append(f'<p{" class=\"lead\"" if first else ""}>{inline(value)}</p>')
        tiles = scoring_tiles(value)
        if tiles:
            html_blocks.append(tiles)
        first = False
        if BETTING_RE.search(value) and DISCLAIMER not in markdown and not disclaimer:
            html_blocks.append(f'<p>{esc(DISCLAIMER)}</p>')
            disclaimer = True
    html = '\n'.join(html_blocks)
    if sortable:
        html += '\n' + sort_script()
    return bref_player_links.link_html(rewrite_player_hrefs(html))


_PLAYER_HREF_RE = re.compile(r'(href=")/wnba/([a-z0-9-]+)/(")')
_PLAYER_ALIAS: dict[str, str] | None = None


def player_alias_map() -> dict[str, str]:
    """Archive slug -> canonical slug, from the duplicate player id map."""
    global _PLAYER_ALIAS
    if _PLAYER_ALIAS is not None:
        return _PLAYER_ALIAS
    from build_players import DUPLICATE_PLAYER_IDS
    index_path = ROOT / 'data' / 'wnba' / 'players-index.json'
    found: dict[str, str] = {}
    if index_path.is_file():
        index = json.loads(index_path.read_text(encoding='utf-8'))
        for entry in index.get('players') or []:
            target = DUPLICATE_PLAYER_IDS.get(entry.get('id'))
            slug = str(entry.get('slug') or '')
            if target and slug and target != slug:
                found[slug] = str(target)
    _PLAYER_ALIAS = found
    return found


def rewrite_player_hrefs(html: str) -> str:
    """Story links resolve by player id. An alias slug goes to the canonical profile."""
    aliases = player_alias_map()
    if not aliases:
        return html

    def repl(match: re.Match) -> str:
        slug = match.group(2)
        target = aliases.get(slug)
        if not target:
            return match.group(0)
        return f'{match.group(1)}/wnba/{target}/{match.group(3)}'

    return _PLAYER_HREF_RE.sub(repl, html)


def focal_for(meta: dict, existing: dict | None) -> str:
    raw = str(meta.get('focal_y') or '').strip()
    if not raw and existing and existing.get('imageFocal'):
        return str(existing['imageFocal'])
    if not raw:
        return 'center 20%'
    if re.fullmatch(r'\d{1,3}(?:\.\d+)?', raw):
        return f'center {raw}%'
    if re.fullmatch(r'\d{1,3}(?:\.\d+)?%', raw):
        return f'center {raw}'
    return raw


def caption_html(credit: str, credit_url: str, license_url: str) -> str:
    text = credit.strip()
    match = re.search(r'Photo: (.+), (.+), via Wikimedia Commons\s*$', text)
    if match and credit_url and license_url:
        author, license_name = match.group(1), match.group(2)
        linked = (
            'Photo: '
            f'<a class="inline-link" href="{esc(credit_url)}" target="_blank" rel="noopener">{esc(author)}</a>, '
            f'<a class="inline-link" href="{esc(license_url)}" target="_blank" rel="noopener">{esc(license_name)}</a>, via '
            f'<a class="inline-link" href="{esc(credit_url)}" target="_blank" rel="noopener">Wikimedia Commons</a>'
        )
        prefix = text[:match.start()].strip()
        return f'{esc(prefix)} {linked}' if prefix else linked
    return esc(credit)


def load_articles() -> list:
    return json.loads((ROOT / 'articles.json').read_text(encoding='utf-8'))


def record_for(meta: dict, folder: Path, existing: dict | None) -> dict:
    slug = meta['slug']
    title = meta['title']
    article = dict(existing or {})
    article.update({
        'slug': slug,
        'url': f'/news/{slug}/',
        'title': meta.get('card_title') or title,
        'description': meta.get('description') or '',
        'category': meta.get('category') or 'news',
        'date': meta['date'],
        'imageAlt': meta.get('hero_alt') or title,
        'imageCredit': meta.get('photo_credit') or '',
        'teams': list(meta.get('teams') or []),
        'imageFocal': focal_for(meta, existing),
    })
    if str(meta.get('game_id') or '').strip():  # links score rows to this recap; no ESPN box-score line
        article['gameId'] = str(meta['game_id']).strip()
    if str(meta.get('preview_game_id') or '').strip():  # rail 'Next' links this preview before tip
        article['previewGameId'] = str(meta['preview_game_id']).strip()
    # The event day for a preview. Body copy can mention an earlier game.
    game_day = str(meta.get('game_date') or '').strip()[:10]
    if game_day:
        try:
            date.fromisoformat(game_day)
        except ValueError:
            raise SystemExit(f'{slug}: game_date {game_day!r} is not YYYY-MM-DD')
        article['gameDate'] = game_day
    # dateModified follows a real edit date. The publish date stays datePublished.
    updated = str(meta.get('updated') or '').strip()
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', updated):
        article['dateModified'] = updated
    elif re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})', updated):
        parsed = datetime.fromisoformat(updated.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise ValueError('updated timestamp must include a timezone')
        article['dateModified'] = updated
    disclosure = str(meta.get('editorial_disclosure') or '').strip()
    if disclosure:
        article['editorialDisclosure'] = disclosure
    stat_source = str(meta.get('stat_source') or '').strip().lower()
    if stat_source:
        article['statSource'] = stat_source
    return article


def photo_sha(photo: bytes) -> str:
    return hashlib.sha256(photo).hexdigest()


def images_ready(article: dict, photo: bytes) -> bool:
    """True when the page copy and the crops already come from this content photo.

    The page copy under images/ is shrunk to display size and re-encoded by
    optimize_images.py, so its bytes never equal content/articles/<slug>/photo.jpg.
    The record keeps the sha256 of the content photo it was built from instead.
    A record without that sha is a legacy record that was never optimized, so it
    falls back to the old byte comparison.
    """
    source = str(article.get('imageSource') or '')
    hero = str(article.get('imageHero') or '')
    og = str(article.get('imageOg') or '')
    if not source or not hero or not og:
        return False
    source_path = ROOT / source.lstrip('/')
    if not source_path.is_file():
        # optimize_images.py drops a bulky jpg once a webp sits beside it.
        if not source_path.with_suffix('.webp').is_file():
            return False
        source_path = source_path.with_suffix('.webp')
    recorded = str(article.get('imageSourceSha') or '')
    if recorded:
        if recorded != photo_sha(photo):
            return False
    elif source_path.read_bytes() != photo:
        return False
    for key in ('imageHero', 'imageOg'):
        if not (ROOT / str(article[key]).lstrip('/')).is_file():
            return False
    if article.get('imageHero2x') and not (ROOT / str(article['imageHero2x']).lstrip('/')).is_file():
        return False
    return True


def write_source_image(photo_path: Path, dest: Path) -> None:
    """Write the page copy at display size, encoded to match its extension.

    Copying the full-size content photo put JPEG bytes into photo.webp and
    shipped 2 to 4 MB files. This is the same box and quality that
    optimize_images.py uses, so the later optimize pass finds nothing to do.
    """
    import optimize_images as opt
    rel = dest.relative_to(ROOT).as_posix()
    image = opt.load_image(photo_path)
    size = opt.fit_size(image.size, opt.ARTICLE_BOX)
    if size != image.size:
        from PIL import Image
        image = image.resize(size, Image.Resampling.LANCZOS)
    quality = opt.quality_for(rel, False)
    if dest.suffix.lower() == '.webp':
        opt.save_webp(image, dest, quality)
    else:
        opt.save_fallback(image, dest, quality)


def write_images(article: dict, photo_path: Path, photo: bytes) -> None:
    slug = article['slug']
    dest_dir = ROOT / 'images' / 'articles' / slug
    dest_dir.mkdir(parents=True, exist_ok=True)
    source_name = Path(str(article.get('imageSource') or '')).name or 'photo.jpg'
    source = dest_dir / source_name
    write_source_image(photo_path, source)
    article['imageSourceSha'] = photo_sha(photo)
    article['image'] = '/' + source.relative_to(ROOT).as_posix()
    article['imageSource'] = article['image']
    news_heroes.ensure_article_hero(ROOT, article)
    article['image'] = article['imageHero']
    article['imageWidth'] = article['imageHeroWidth']
    article['imageHeight'] = article['imageHeroHeight']


# Silhouettes for the Game 7 Halloween field. CSS moves them; the page has no animation script.
_BAT_SVG = (
    '<svg viewBox="0 0 128 52" aria-hidden="true" focusable="false">'
    '<path fill="#14060f" d="M64 30c-6-14-22-22-36-16 6 3 8 12 2 16C16 36 4 24 0 10c8 10 18 22 16 32'
    ' 12-4 24-12 32-20 4 10 12 16 16 16s12-6 16-16c8 8 20 16 32 20-2-10 8-22 16-32-4 14-16 26-30 20'
    '-6-4-4-13 2-16-14-6-30 2-36 16z"/>'
    '<circle cx="58" cy="32" r="1.8" fill="#ffe08a"/>'
    '<circle cx="70" cy="32" r="1.8" fill="#ffe08a"/>'
    '</svg>'
)
_PUMPKIN_SVG = (
    '<svg viewBox="0 0 64 72" aria-hidden="true" focusable="false">'
    '<path fill="#2f7d32" d="M34 4c4 1 7 6 5 10-3-1-5-1-7 1 1-4 0-9 2-11z"/>'
    '<ellipse cx="32" cy="40" rx="13" ry="22" fill="#ff9f1c"/>'
    '<ellipse cx="21" cy="40" rx="11" ry="20" fill="#f76707"/>'
    '<ellipse cx="43" cy="40" rx="11" ry="20" fill="#e8590c"/>'
    '<path fill="#2a0c00" d="M24 34l6 7-6 2zm16 0-6 7 6 2zM28 50c1 2 3 3 4 3s3-1 4-3c0 3-2 6-4 7s-4-4-4-7z"/>'
    '</svg>'
)


def _is_halloween(meta: dict) -> bool:
    return str(meta.get('theme') or '') == 'halloween'


def halloween_kicker_html() -> str:
    """Eyebrow above the headline so the moving background reads as Halloween."""
    icon = f'<span class="hw-kicker-ico" aria-hidden="true">{_PUMPKIN_SVG}</span>'
    return f'<p class="hw-kicker">{icon}<span>Halloween Finals 2026</span>{icon}</p>'


def halloween_orbit_html() -> str:
    """Short motion band directly above the hero photo. The photo itself is unchanged."""
    embers = '<span class="hw-embers">' + ('<i></i>' * 8) + '</span>'
    return (
        '<div class="hw-orbit" aria-hidden="true"><span class="hw-orbit-fog"></span>'
        f'{embers}'
        f'<span class="hw-pumpkin hw-orbit-pumpkin">{_PUMPKIN_SVG}</span>'
        f'<span class="hw-pumpkin hw-orbit-pumpkin hw-orbit-pumpkin-b">{_PUMPKIN_SVG}</span>'
        f'<span class="hw-bat hw-orbit-bat"><span class="hw-bat-path">{_BAT_SVG}</span></span>'
        f'<span class="hw-bat hw-orbit-bat hw-orbit-bat-b"><span class="hw-bat-path">{_BAT_SVG}</span></span>'
        '</div>'
    )


def halloween_field_html() -> str:
    """Fixed page background: fog, embers, bats and pumpkins behind the article."""
    bats = ''.join(
        f'<span class="hw-bat hw-bat-{i}"><span class="hw-bat-path">{_BAT_SVG}</span></span>'
        for i in range(1, 8)
    )
    pumpkins = ''.join(
        f'<span class="hw-pumpkin hw-pumpkin-{i}">{_PUMPKIN_SVG}</span>'
        for i in range(1, 7)
    )
    spots = (
        (4, 11, 1), (11, 15, 4), (18, 9, 2), (27, 13, 7), (35, 10, 3),
        (44, 16, 6), (52, 12, 2), (61, 14, 8), (69, 9, 5), (77, 13, 1),
        (85, 11, 6), (93, 15, 3), (8, 18, 9), (48, 8, 4), (72, 17, 7), (22, 12, 5),
    )
    embers = ''.join(
        f'<i style="left:{left}%;animation-duration:{dur}s;animation-delay:-{delay}s"></i>'
        for left, dur, delay in spots
    )
    return (
        '<div class="hw-field" aria-hidden="true">'
        '<span class="hw-field-fog"></span><span class="hw-field-fog hw-field-fog-b"></span>'
        f'<span class="hw-field-embers">{embers}</span>{bats}{pumpkins}</div>'
    )


def figure_html(article: dict, meta: dict) -> str:
    hero = article['imageHero']
    srcset = f'{hero} {article["imageHeroWidth"]}w'
    if article.get('imageHero2x'):
        srcset += f', {article["imageHero2x"]} {article["imageHero2xWidth"]}w'
    focal = article.get('imageFocal') or 'center 20%'
    caption = caption_html(
        str(meta.get('photo_credit') or article.get('imageCredit') or ''),
        str(meta.get('photo_credit_url') or ''),
        str(meta.get('license_url') or ''),
    )
    layer = ''
    orbit = ''
    open_hero = ''
    close_hero = ''
    if _is_halloween(meta):
        orbit = halloween_orbit_html()
        open_hero = '<div class="hw-hero">'
        close_hero = '</div>'
        layer = (
            '<div class="hw-sky" aria-hidden="true"><span class="hw-fog"></span>'
            '<span class="hw-embers">' + ('<i></i>' * 14) + '</span>'
            '<span class="hw-lantern"><span class="hw-stem"></span><span class="hw-face"></span></span>'
            '</div>'
        )
    return (
        f'<figure class="lead-photo">{orbit}{open_hero}<picture><source srcset="{esc(srcset)}" type="image/webp" '
        f'sizes="{SIZES}"></source><img src="{esc(hero)}" alt="{esc(article["imageAlt"])}" '
        f'style="object-position:{esc(focal)}" srcset="{esc(srcset)}" sizes="{SIZES}" '
        f'width="{article["imageHeroWidth"]}" height="{article["imageHeroHeight"]}" '
        f'decoding="async" fetchpriority="high"></picture>'
        f'{layer}{close_hero}<figcaption>{caption}</figcaption></figure>'
    )


def apply_page_theme(page: str, meta: dict) -> str:
    """Link a per-article stylesheet and mark the body. Other pages are untouched."""
    slug = str(meta.get('slug') or '')
    src = CONTENT / slug / 'page.css'
    if not src.is_file():
        return page
    dest = ROOT / 'news' / slug / 'page.css'
    dest.parent.mkdir(parents=True, exist_ok=True)
    css = src.read_text(encoding='utf-8')
    if not dest.is_file() or dest.read_text(encoding='utf-8') != css:
        dest.write_text(css, encoding='utf-8')
    href = f'/news/{slug}/page.css'
    if href not in page:
        page = page.replace('</head>', f'<link rel="stylesheet" href="{href}">\n</head>', 1)
    script = CONTENT / slug / 'page.js'
    if script.is_file():
        script_dest = ROOT / 'news' / slug / 'page.js'
        script_dest.parent.mkdir(parents=True, exist_ok=True)
        js = script.read_text(encoding='utf-8')
        if not script_dest.is_file() or script_dest.read_text(encoding='utf-8') != js:
            script_dest.write_text(js, encoding='utf-8')
        script_href = f'/news/{slug}/page.js'
        if script_href not in page:
            page = page.replace('</body>', f'<script src="{script_href}" defer></script>\n</body>', 1)
    if _is_halloween(meta) and 'class="fcb-halloween"' not in page:
        page = page.replace('<body>', '<body class="fcb-halloween">', 1)
    if _is_halloween(meta) and 'class="hw-field"' not in page:
        page = page.replace(
            '<body class="fcb-halloween">',
            '<body class="fcb-halloween">' + halloween_field_html(),
            1,
        )
    return page


def replace_article(page: str, article_html: str) -> str:
    """Replace the story article, including one that contains nested article tags.

    A non-greedy search stops at the first card's closing tag and leaves a
    second copy of the story after it.
    """
    start = page.find('<article class="article">')
    if start < 0:
        return page
    depth = 0
    i = start
    while i < len(page):
        next_open = page.find('<article', i)
        next_close = page.find('</article>', i)
        if next_close < 0:
            return page
        if next_open != -1 and next_open < next_close:
            depth += 1
            i = next_open + len('<article')
            continue
        depth -= 1
        i = next_close + len('</article>')
        if depth == 0:
            return page[:start] + article_html + page[i:]
    return page


def archive_note_html(meta: dict) -> str:
    """Preview archive note under the byline once the game is played (front matter recap_url).

    Kept in the source so a rebuild of the preview never drops it.
    """
    url = str(meta.get('recap_url') or '').strip()
    if not url:
        return ''
    return (
        '<p>This preview was published before the game. For the result, read our '
        f'<a href="{esc(url)}">game recap</a>. '
        f'<a href="{TRACKER_PATH}">2026 WNBA Finals ratings tracker</a>.</p>'
    )


def update_line_html(meta: dict) -> str:
    """Dated line directly under the byline. The H1 stays evergreen."""
    text = str(meta.get('update_line') or '').strip()
    if not text:
        return ''
    return f'<p class="update-line">{inline(text)}</p>'


def top_link_html(meta: dict) -> str:
    """Optional one-line link under the byline (front matter top_link_text + top_link_url)."""
    text, url = str(meta.get('top_link_text') or '').strip(), str(meta.get('top_link_url') or '').strip()
    if not (text and url):
        return ''
    return f'<p class="top-link"><a href="{esc(url)}">{esc(text)} &rarr;</a></p>'


def render_page(meta: dict, markdown: str, article: dict, articles: list) -> str:
    slug = article['slug']
    dest = ROOT / 'news' / slug / 'index.html'
    if dest.is_file():
        page = dest.read_text(encoding='utf-8')
    else:
        page = SHELL_PAGE.read_text(encoding='utf-8')
        page = page.replace('dream-valkyries-finals-game-1-recap', slug)
    title = meta['title']
    social = meta.get('social_title') or title
    description = article.get('description') or ''
    when = links._format_date(article['date'])
    stamp = links.published_iso(article['date'])
    # A date-only `updated` value replaces the visible byline date. A timestamp is
    # shown beside it as Updated, in Pacific time, and does not replace datePublished.
    updated_raw = str(meta.get('updated') or '').strip()
    updated_bit = ''
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', updated_raw):
        when = 'Updated ' + links._format_date(updated_raw)
        stamp = updated_raw
    elif re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})', updated_raw):
        updated_bit = (
            f'<time class="article-updated" datetime="{esc(links.published_iso(updated_raw))}">'
            f'Updated {esc(links._format_date(updated_raw))}</time>'
        )
    faces = str(meta.get('table_headshots') or '').strip().lower() in ('true', 'yes', '1')
    sortable = str(meta.get('sortable_tables') or '').strip().lower() in ('true', 'yes', '1')
    body = body_html(markdown, table_headshots=faces, sortable=sortable)
    if str(meta.get('summary_cards') or '').strip().lower() in ('true', 'yes', '1'):
        import fcb_card
        body = fcb_card.wrap_player_stat_cards(body)
    if str(meta.get('mobile_sort') or '').strip().lower() in ('true', 'yes', '1'):
        body = body.replace('<div class="table-wrap"', mobile_sort_html() + '<div class="table-wrap"', 1)
    if str(meta.get('data_table_first') or '').strip().lower() in ('true', 'yes', '1'):
        # Ryan's news exception: headline, byline, 16:9 lead photo, one-line opening, then this table.
        body = re.sub(
            r'<div class="table-wrap"',
            '<div class="table-wrap" data-fcb-data-table',
            body,
            count=1,
        )
    sentence = links.how_made_sentence(body, article)
    how = f'<p class="how-made">{sentence} {links.HOW_MADE_LINK}</p>'
    kicker = halloween_kicker_html() if _is_halloween(meta) else ''
    article_html = (
        '<article class="article">'
        f'{kicker}'
        f'<div class="meta-row"><span class="cat">{esc(links.category_label(article["category"]))}</span>'
        '<span class="divider"></span><span>Full Court Buckets</span></div>'
        f'<h1>{esc(title)}</h1>'
        f'<div class="byline-row">{links.BYLINE_HTML}'
        f'<time class="article-date" datetime="{esc(stamp)}">{esc(when)}</time>{updated_bit}</div>'
        f'{update_line_html(meta)}{archive_note_html(meta)}{top_link_html(meta)}{figure_html(article, meta)}{body}{how}'
        '<p class="brand-sign">Full Court Buckets &middot; WNBA News. Analysis. Commentary.</p>'
        '</article>'
    )
    article_html = links.glue_headline_scores(article_html)
    page = replace_article(page, article_html)
    page = links.ensure_article_end(page, ROOT, article, articles)
    page = set_title(page, str(meta.get('seo_title') or title), social, description, article)
    page = re.sub(
        r'(<nav class="breadcrumbs"[^>]*>.*)(<span>)(.*?)(</span></nav>)',
        lambda match: match.group(1) + match.group(2) + esc(title) + match.group(4),
        page,
        count=1,
        flags=re.S,
    )
    return apply_page_theme(page, meta)


def set_title(page: str, title: str, social: str, description: str, article: dict) -> str:
    slug = article['slug']
    canonical = f'https://fullcourtbuckets.com/news/{slug}/'
    og_image = links.BASE + article['imageOg']
    page = re.sub(r'<title>.*?</title>', f'<title>{esc(title)} | Full Court Buckets</title>', page, count=1)

    def meta(attr: str, value: str, prop: str) -> None:
        nonlocal page
        pattern = rf'(<meta {prop}="{attr}" content=").*?(">)'
        page = re.sub(pattern, lambda match: match.group(1) + esc(value) + match.group(2), page, count=1)

    meta('description', description, 'name')
    meta('og:title', social, 'property')
    meta('og:description', description, 'property')
    meta('og:url', canonical, 'property')
    meta('og:image', og_image, 'property')
    meta('twitter:title', social, 'name')
    meta('twitter:description', description, 'name')
    meta('twitter:image', og_image, 'name')
    alt = str(article.get('imageAlt') or '').strip()
    if alt:
        meta('twitter:image:alt', alt, 'name')
        if re.search(r'<meta property="og:image:alt"', page):
            meta('og:image:alt', alt, 'property')
        else:
            page = page.replace(
                '<meta name="twitter:image:alt"',
                f'<meta property="og:image:alt" content="{esc(alt)}"><meta name="twitter:image:alt"',
                1,
            )
    meta('article:published_time', links.published_iso(article['date']), 'property')
    if article.get('dateModified'):
        if 'property="article:modified_time"' in page:
            meta('article:modified_time', links.published_iso(article['dateModified']), 'property')
        else:
            page = page.replace('</head>', '<meta property="article:modified_time" content="'
                                + esc(links.published_iso(article['dateModified'])) + '"></head>', 1)
    page = re.sub(
        r'(<link rel="canonical" href=").*?(">)',
        lambda match: match.group(1) + esc(canonical) + match.group(2),
        page,
        count=1,
    )
    schema = {
        '@context': 'https://schema.org',
        '@type': 'NewsArticle',
        'headline': social,
        'description': description,
        'image': [og_image],
        'datePublished': links.published_iso(article['date']),
        'dateModified': links.published_iso(article.get('dateModified') or article['date']),
        'author': links.article_author(),
        'publisher': {
            '@type': 'Organization',
            'name': 'Full Court Buckets',
            'logo': {'@type': 'ImageObject', 'url': 'https://fullcourtbuckets.com/logo.png'},
        },
        'mainEntityOfPage': {'@type': 'WebPage', '@id': canonical},
        'url': canonical,
    }
    replacement = '<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False) + '</script>'
    page = re.sub(
        r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "NewsArticle".*?</script>',
        lambda _: replacement,
        page,
        count=1,
    )
    page = re.sub(
        r'("itemListElement": \[{"@type": "ListItem", "position": 1, "name": "Home".*?"position": 3, "name": ").*?(", "item": )',
        lambda match: match.group(1) + json.dumps(social, ensure_ascii=False)[1:-1] + match.group(2),
        page,
        count=1,
    )
    return page


def write_if_changed(path: Path, text: str) -> bool:
    if path.is_file() and path.read_text(encoding='utf-8') == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return True


def redirect_html(slug: str) -> str:
    return links.permanent_redirect(f'https://fullcourtbuckets.com/news/{slug}/')


def upsert_record(articles: list, article: dict) -> tuple[list, bool]:
    for index, other in enumerate(articles):
        if other.get('slug') == article['slug']:
            merged = dict(other)
            merged.update(article)
            changed = merged != other
            articles[index] = merged
            return articles, changed
    date = article.get('date') or ''
    index = len(articles)
    for cursor, other in enumerate(articles):
        if (other.get('date') or '') <= date:
            index = cursor
            break
    articles.insert(index, article)
    return articles, True


def save_articles(articles: list) -> None:
    text = json.dumps(articles, ensure_ascii=False, indent=2) + '\n'
    write_if_changed(ROOT / 'articles.json', text)


_NEWS_ITEM_RE = re.compile(r'<li><a class="news-item" href="[^"]+">.*?</li>', re.S)
_NEWS_TIME_RE = re.compile(r'<time datetime="([^"]*)"')


def _news_insert_at(text: str, list_at: int, new_date: str) -> int:
    """Index where a story belongs in a newest-first news list."""
    for match in _NEWS_ITEM_RE.finditer(text, list_at):
        stamp = _NEWS_TIME_RE.search(match.group(0))
        other = stamp.group(1) if stamp else ''
        if other <= new_date:
            return match.start()
    end = text.find('</ol>', list_at)
    if end < 0:
        raise SystemExit('news list is not closed')
    return end


def prepend_news_list(path: Path, item_html: str, article: dict) -> None:
    text = path.read_text(encoding='utf-8')
    href = links.article_href(article)
    pattern = re.compile(
        r'<li><a class="news-item" href="' + re.escape(href) + r'">.*?</li>',
        re.S,
    )
    if pattern.search(text):
        # Already listed, including below the first screen of cards. Keep its place.
        write_if_changed(path, pattern.sub(lambda _: item_html, text, count=1))
        return
    marker = 'class="news-list">'
    if marker not in text:
        raise SystemExit(f'news list missing in {path}')
    list_at = text.find(marker) + len(marker)
    insert_at = _news_insert_at(text, list_at, str(article.get('date') or ''))
    placed = text[:insert_at] + item_html + text[insert_at:]
    # Cards before the new one, so the schema list uses the same slot.
    slot = len(_NEWS_ITEM_RE.findall(text[list_at:insert_at]))

    def bump(match: re.Match) -> str:
        raw = match.group(1)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return match.group(0)
        changed = False

        def visit(node) -> None:
            nonlocal changed
            if isinstance(node, dict):
                main = node.get('mainEntity') if node.get('@type') == 'CollectionPage' else None
                if isinstance(main, dict) and main.get('@type') == 'ItemList':
                    elements = list(main.get('itemListElement') or [])
                    url = links.article_absolute(article)
                    if not any(isinstance(el, dict) and el.get('url') == url for el in elements):
                        elements.insert(min(slot, len(elements)), {
                            '@type': 'ListItem',
                            'position': 1,
                            'url': url,
                            'name': article['title'],
                        })
                        for position, element in enumerate(elements, 1):
                            if isinstance(element, dict):
                                element['position'] = position
                        main['numberOfItems'] = len(elements)
                        main['itemListElement'] = elements
                        changed = True
                for value in node.values():
                    visit(value)
            elif isinstance(node, list):
                for value in node:
                    visit(value)

        visit(data)
        if not changed:
            return match.group(0)
        return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + '</script>'

    text = re.sub(
        r'<script type="application/ld\+json">(.*?)</script>',
        bump,
        placed,
        flags=re.S,
    )
    write_if_changed(path, text)


def update_homepage(articles: list) -> None:
    path = ROOT / 'index.html'
    text = path.read_text(encoding='utf-8')
    # Honor content/new-bar-pin.json so a new article does not replace a pinned feature.
    text = links.apply_homepage(text, articles, pin=links.load_new_bar_pin(ROOT))
    write_if_changed(path, text)


def update_latest(article: dict, articles: list) -> None:
    href = links.article_href(article)
    title = esc(article['title'])
    item = f'<li><a href="{href}">{title}</a></li>'
    lead = articles[0].get('slug') == article['slug']
    for path in (ROOT / 'news').glob('*/index.html'):
        if path.parent.name == article['slug']:
            continue
        text = path.read_text(encoding='utf-8')
        match = re.search(
            r'(<section class="article-latest"><h2>Latest news</h2><ul>)(.*?)(</ul></section>)',
            text,
        )
        if not match:
            continue
        block = match.group(2)
        if href in block:
            updated = re.sub(
                r'(<li><a href="' + re.escape(href) + r'">).*?(</a></li>)',
                lambda found: found.group(1) + title + found.group(2),
                block,
                count=1,
            )
        elif lead:
            kept = re.findall(r'<li>.*?</li>', block)
            updated = item + ''.join(kept[:2])
        else:
            continue
        if updated == block:
            continue
        path.write_text(text[:match.start(2)] + updated + text[match.end(2):], encoding='utf-8')


def update_sitemap_html(article: dict) -> None:
    path = ROOT / 'sitemap' / 'index.html'
    text = path.read_text(encoding='utf-8')
    href = links.article_href(article)
    item = f'<li><a href="{href}">{esc(article["title"])}</a></li>'
    if href in text:
        text = re.sub(
            r'(<li><a href="' + re.escape(href) + r'">).*?(</a></li>)',
            lambda match: match.group(1) + esc(article['title']) + match.group(2),
            text,
            count=1,
        )
    else:
        marker = 'id="sitemap-news"><h2>News</h2><ul class="sitemap-list">'
        if marker not in text:
            raise SystemExit('html sitemap news list missing')
        text = text.replace(marker, marker + item, 1)
    write_if_changed(path, text)


def sync_feeds(articles: list) -> None:
    write_if_changed(ROOT / 'feed.xml', rss_feed.feed_document(ROOT))
    for name in ('sitemap.xml', 'pages-sitemap.xml'):
        path = ROOT / name
        if path.is_file():
            write_if_changed(path, links.sync_news_sitemap(path.read_text(encoding='utf-8'), articles))
    write_if_changed(ROOT / 'search-index.json', site_nav.search_index_document(ROOT))


def publish_folder(folder: Path, articles: list) -> list:
    meta, markdown = parse_front_matter((folder / 'article.md').read_text(encoding='utf-8'))
    slug = str(meta.get('slug') or folder.name)
    if slug != folder.name:
        raise SystemExit(f'{folder.name}: front matter slug is {slug}')
    meta['slug'] = slug
    for required in ('title', 'date', 'description', 'hero_alt', 'photo_credit'):
        if not str(meta.get(required) or '').strip():
            raise SystemExit(f'{slug}: missing {required}')
    photo_path = folder / 'photo.jpg'
    if not photo_path.is_file():
        raise SystemExit(f'{slug}: photo.jpg is missing')
    photo = photo_path.read_bytes()
    from PIL import Image  # every post photo is a true 16:9 file (test_photo_aspect)
    with Image.open(photo_path) as im:
        ratio = im.size[0] / im.size[1]
    if not 1.74 <= ratio <= 1.80:
        raise SystemExit(f'{slug}: photo.jpg is {ratio:.3f}:1; it must be 16:9. '
                         f'Run python3 automation/crop_16x9.py {photo_path} and check heads by eye.')
    existing = next((item for item in articles if item.get('slug') == slug), None)
    is_new = existing is None
    article = record_for(meta, folder, existing)
    requested_focal = str(meta.get('focal_y') or '').strip()
    focal_changed = bool(requested_focal) and (existing or {}).get('imageFocal') != article.get('imageFocal')
    if not (existing and images_ready(existing, photo) and not focal_changed):
        write_images(article, photo_path, photo)
    articles, record_changed = upsert_record(articles, article)
    # The record now in the list is the one listings and the article end should see.
    article = next(item for item in articles if item.get('slug') == slug)
    page = render_page(meta, markdown, article, articles)
    page = site_nav.apply_now_bar(site_nav.ensure_fonts(page))
    import jsonld_schema
    page = jsonld_schema.ensure_csv_dataset(page)
    import strip_espn_stats
    page = strip_espn_stats.clean(page)  # never credit ESPN for game stats  # keep the shared Now bar + fonts on rebuild
    page_changed = write_if_changed(ROOT / 'news' / slug / 'index.html', page)
    write_if_changed(ROOT / slug / 'index.html', redirect_html(slug))
    if not (is_new or record_changed or page_changed):
        return articles
    save_articles(articles)
    if is_new or record_changed:
        item = links._news_list_item(article)
        prepend_news_list(ROOT / 'news' / 'index.html', item, article)
        prepend_news_list(ROOT / 'authors' / 'ryan-moalemi' / 'index.html', item, article)
        window = {item.get('slug') for item in articles[:1 + links.MORE_STORY_LIMIT]}
        if is_new or slug in window:
            update_homepage(articles)
        update_sitemap_html(article)
        update_latest(article, articles)
        sync_feeds(articles)
    if is_new or page_changed or record_changed:
        team_coverage.refresh(ROOT)
    return articles


def main() -> None:
    folders = sorted(path for path in CONTENT.glob('*/') if (path / 'article.md').is_file())
    if not folders:
        return
    articles = load_articles()
    for folder in folders:
        articles = publish_folder(folder, articles)
    save_articles(articles)
    # Page HTML is what content:encoded reads, so the feed is written after every story.
    write_if_changed(ROOT / 'feed.xml', rss_feed.feed_document(ROOT))
    # articles.json is saved above, so every page picks up the newest story.
    site_nav.refresh_now_bars(ROOT)


if __name__ == '__main__':
    main()
