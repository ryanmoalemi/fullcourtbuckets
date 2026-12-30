#!/usr/bin/env python3
"""Pull the free official WNBL feed and rebuild WNBL pages.

Curated overviews in data/wnbl/players-curated.json are never rewritten.
"""
from __future__ import annotations

import html
import json
import re
import sys
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import site_nav  # noqa: E402
import wnbl_data as data  # noqa: E402
import wnbl_pages as pages  # noqa: E402
from link_graph import iter_html, page_url  # noqa: E402

SITEMAP = ROOT / 'pages-sitemap.xml'
HTML_SITEMAP = ROOT / 'sitemap' / 'index.html'
PHOTO_DIR = ROOT / 'images' / 'wnbl' / 'players'


def today_iso() -> str:
    return datetime.now(ZoneInfo('Australia/Sydney')).date().isoformat()


def save_photo(slug: str, name: str, team: str, url: str, jersey: str | None, color: str) -> dict:
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    dest = PHOTO_DIR / f'{slug}.webp'
    alt = f'{name} of the {team}, from the official WNBL player listing.'
    credit = pages.PHOTO_CREDIT
    raw = b''
    if url:
        try:
            request = Request(url, headers={'User-Agent': data.HEADERS['User-Agent'], 'Accept': 'image/webp,image/*'})
            with urlopen(request, timeout=40) as response:
                raw = response.read()
        except Exception as exc:
            print(f'Photo download failed for {slug}: {exc}')
            raw = b''
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        if raw:
            dest.write_bytes(raw)
            return {'src': f'/images/wnbl/players/{slug}.webp', 'width': 400, 'height': 500, 'alt': alt, 'credit': credit}
        raise
    if raw:
        try:
            image = Image.open(BytesIO(raw)).convert('RGB')
        except Exception:
            image = None
    else:
        image = None
    if image is None:
        image = Image.new('RGB', (400, 500), '#f3f0eb')
        draw = ImageDraw.Draw(image)
        bar = color if re.fullmatch(r'#[0-9a-fA-F]{6}', color or '') else '#5b22c9'
        draw.rectangle((0, 0, 400, 28), fill=bar)
        initials = ''.join(part[0] for part in name.split()[:2]).upper() or 'WN'
        label = jersey or initials
        draw.text((150, 210), label, fill='#2a1458')
        alt = f'Jersey placeholder for {name} of the {team}. The official feed had no player photo.'
        credit = 'Placeholder. The official WNBL feed did not include a photo.'
    image.thumbnail((800, 1000))
    dest.parent.mkdir(parents=True, exist_ok=True)
    image.save(dest, 'WEBP', quality=80, method=6)
    width, height = image.size
    return {
        'src': f'/images/wnbl/players/{slug}.webp',
        'width': width,
        'height': height,
        'alt': alt,
        'credit': credit,
        'source': url,
    }


def patch_nav(root: Path) -> int:
    menu = site_nav.build_menu(root)
    changed = 0
    for path in iter_html(root):
        original = path.read_text(encoding='utf-8')
        if 'http-equiv="refresh"' in original.lower():
            continue
        found = site_nav.extract_main_nav(original)
        if len(found) != 1:
            continue
        current = page_url(path.relative_to(root))
        new = site_nav.render(menu, current)
        if found[0] == new:
            continue
        path.write_text(original.replace(found[0], new, 1), encoding='utf-8')
        changed += 1
    return changed


def ensure_xml_sitemap(urls: list[str], lastmod: str) -> None:
    text = SITEMAP.read_text(encoding='utf-8')
    for url in urls:
        loc = f'https://fullcourtbuckets.com{url}'
        block = f'  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lastmod}</lastmod>\n  </url>\n'
        if f'<loc>{loc}</loc>' in text:
            continue
        positions = [match.start() for match in re.finditer(r'<loc>([^<]+)</loc>', text)]
        insert_at = text.rfind('</urlset>')
        for match in re.finditer(r'<loc>([^<]+)</loc>', text):
            if match.group(1) > loc:
                insert_at = text.rfind('  <url>', 0, match.start())
                break
        text = text[:insert_at] + block + text[insert_at:]
    if data.EM_DASH in text:
        raise RuntimeError('Em dash in pages sitemap')
    SITEMAP.write_text(text, encoding='utf-8')


def ensure_html_sitemap(links: list[tuple[str, str]]) -> None:
    text = HTML_SITEMAP.read_text(encoding='utf-8')
    items = ''.join(f'<li><a href="{html.escape(href)}">{html.escape(label)}</a></li>' for href, label in links)
    section = f'<section class="section" id="sitemap-wnbl"><h2>WNBL</h2><ul class="sitemap-list">{items}</ul></section>'
    if 'id="sitemap-wnbl"' in text:
        text = re.sub(r'<section class="section" id="sitemap-wnbl">.*?</section>', section, text, count=1, flags=re.S)
    else:
        text = text.replace('</main>', section + '</main>', 1)
    HTML_SITEMAP.write_text(text, encoding='utf-8')


def patch_wnba_pages(root: Path) -> list[str]:
    changed = []
    for slug in data.FIFTEEN:
        path = root / 'wnba' / slug / 'index.html'
        original = path.read_text(encoding='utf-8')
        section = pages.wnba_season_section(root, slug)
        if not section:
            raise RuntimeError(f'No WNBL section for {slug}')
        if pages.MARK_START in original and pages.MARK_END in original:
            start = original.index(pages.MARK_START)
            end = original.index(pages.MARK_END) + len(pages.MARK_END)
            updated = original[:start] + section + original[end:]
        elif '<div class="content-grid">' in original:
            updated = original.replace('<div class="content-grid">', section + '<div class="content-grid">', 1)
        else:
            updated = original.replace('</main>', section + '</main>', 1)
        if updated != original:
            path.write_text(updated, encoding='utf-8')
            changed.append(slug)
        elif pages.MARK_START not in updated:
            raise RuntimeError(f'WNBL section missing after patch: {slug}')
    return changed


def patch_homepage_ladder(root: Path) -> None:
    import homepage_rail

    path = root / 'index.html'
    if not path.is_file():
        return
    original = path.read_text(encoding='utf-8')
    ladder = homepage_rail.render_wnbl_ladder(root)
    if not ladder:
        return
    updated = re.sub(
        r'<section class="rail-box" id="wnbl-ladder">.*?</section>',
        lambda _match: ladder,
        original,
        count=1,
        flags=re.S,
    )
    if updated != original:
        path.write_text(updated, encoding='utf-8')
        print('Updated homepage WNBL ladder.')


def rebuild_search(root: Path) -> None:
    import search_index
    text = search_index.document(root)
    path = root / 'search-index.json'
    if not path.is_file() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8')


def build_pages(root: Path, players: list[dict], profiles: dict, photos: dict, label: str, updated: str) -> list[str]:
    curated = data.load_curated(root)
    published = set(data.published_slugs(root))
    ranks = data.build_ranks(players)
    by_slug = {player['slug']: player for player in players}
    missing = [slug for slug in published if slug not in by_slug]
    if missing:
        raise RuntimeError('Curated players missing from the WNBL feed: ' + ', '.join(missing))
    hub_parent = root / 'wnbl'
    hub_parent.mkdir(parents=True, exist_ok=True)
    stub = hub_parent / 'index.html'
    if not stub.is_file():
        stub.write_text('<!doctype html><title>WNBL</title>', encoding='utf-8')
    menu = site_nav.build_menu(root)
    wnba_lines = {slug: data.wnba_line(root, slug) for slug in data.FIFTEEN}
    written = []
    parts = [
        pages.hub_body(players, published, wnba_lines, label, updated),
        pages.directory_body(players, published, label, updated),
    ]
    for slug in published:
        parts.append(pages.player_page_parts(
            root, by_slug[slug], profiles.get(slug), ranks, players, published, curated, photos, label, updated,
        ))
    for part in parts:
        html_text = pages.render_document(part, menu)
        relative = 'wnbl/index.html' if part['route'] == '/wnbl/' else part['route'].strip('/') + '/index.html'
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html_text, encoding='utf-8')
        written.append(part['route'])
    return written


def sync(root: Path = ROOT, force: bool = False) -> int:
    season = data.fetch_season()
    ladder = data.fetch_ladder()
    ladder_path = root / 'data' / 'wnbl' / 'ladder.json'
    ladder_path.parent.mkdir(parents=True, exist_ok=True)
    ladder_path.write_text(json.dumps(ladder, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f"Wrote {ladder_path} ({len(ladder['teams'])} teams).")
    if not data.in_season(season, force=force):
        print(f"Outside the WNBL season window ({season['start_date']} to {season['end_date']}). No update.")
        return 0
    import wnbl_weekly
    try:
        wnbl_weekly.refresh(root)
    except RuntimeError as exc:
        # The weekly article refuses a hero that does not show its lead.
        # The ladder and the rest of the official pages still publish.
        print(f'Weekly article left as it is: {exc}')
    rows = data.fetch_leaders(season['id'])
    players = data.normalize_leaders(rows, root)
    try:
        data.require_fifteen(players)
    except RuntimeError as exc:
        print(f'{exc}. Trying the official per-team WNBL statistics feeds.')
        try:
            team_players = data.normalize_leaders(data.fetch_team_leaders(season['id']), root)
            data.require_fifteen(team_players)
            players = team_players
            print(f'Using official per-team WNBL statistics ({len(players)} player rows).')
        except (RuntimeError, OSError, ValueError) as fallback_exc:
            print(f'Per-team WNBL statistics unavailable: {fallback_exc}')
    try:
        data.require_fifteen(players)
    except RuntimeError as exc:
        # The article is already written. Do not replace the full player file with a short feed.
        print(f'WNBL pages left as they are: {exc}')
        return 0
    published = data.published_slugs(root)
    by_slug = {player['slug']: player for player in players}
    profiles = {}
    for slug in published:
        player = by_slug.get(slug)
        if not player:
            continue
        profiles[slug] = data.fetch_profile(player['id'])
    previous_photos = data.read_json(root / 'data' / 'wnbl' / 'photos.json', {})
    photos = {}
    for slug in published:
        player = by_slug[slug]
        previous = previous_photos.get(slug) or {}
        same_source = previous.get('source') and previous.get('source') == player.get('image') and previous.get('src')
        photo_path = root / previous.get('src', '').lstrip('/')
        if same_source and photo_path.is_file() and 'placeholder' not in (previous.get('credit') or '').lower():
            photos[slug] = previous
            continue
        photos[slug] = save_photo(
            slug, player['name'], player['team'], player.get('image') or '',
            (profiles.get(slug) or {}).get('jersey'), player.get('team_color') or '',
        )
    curated_players = data.load_curated(root).get('players') or {}
    digest = data.content_hash({
        'players': players,
        'profiles': profiles,
        'ladder': ladder['teams'],
        'curated': {slug: curated_players.get(slug) for slug in published},
    })
    updated = data.stamp_updated(root, digest, today_iso())
    data.write_json(root / 'data' / 'wnbl' / 'season.json', season)
    data.write_json(root / 'data' / 'wnbl' / 'players.json', {
        'label': season['label'],
        'season_id': season['id'],
        'season_name': season['name'],
        'updated': updated,
        'players': players,
    })
    data.write_json(root / 'data' / 'wnbl' / 'profiles.json', profiles)
    data.write_json(root / 'data' / 'wnbl' / 'photos.json', photos)
    routes = build_pages(root, players, profiles, photos, season['label'], updated)
    patched = patch_wnba_pages(root)
    patch_homepage_ladder(root)
    nav_changes = patch_nav(root)
    sitemap_urls = ['/wnbl/', '/wnbl/players/'] + [f'/wnbl/players/{slug}/' for slug in published]
    ensure_xml_sitemap(sitemap_urls, updated)
    labels = [('/wnbl/', '2026-27 WNBL'), ('/wnbl/players/', 'WNBL players')]
    for slug in published:
        labels.append((f'/wnbl/players/{slug}/', by_slug[slug]['name']))
    ensure_html_sitemap(labels)
    rebuild_search(root)
    print(f"WNBL {season['label']} updated {updated}. Pages: {len(routes)}. WNBA sections touched: {len(patched)}. Nav pages: {nav_changes}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    return sync(ROOT, force='--force' in argv)


if __name__ == '__main__':
    raise SystemExit(main())
