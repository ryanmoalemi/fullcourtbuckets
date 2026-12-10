#!/usr/bin/env python3
"""Rebuild international pages from the checked data files.

Skips the commit when nothing changed. Outside October through April it exits
unless --force is set. Unique-angle text lives in intl_build.PUBLISHED and is
not overwritten from the web.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'automation'))

import intl_build  # noqa: E402
import intl_player_block  # noqa: E402

SITEMAP = ROOT / 'pages-sitemap.xml'
HTML_SITEMAP = ROOT / 'sitemap' / 'index.html'
PACIFIC = ZoneInfo('America/Los_Angeles')
SEASON_MONTHS = {10, 11, 12, 1, 2, 3, 4}


def in_season(force: bool) -> bool:
    if force:
        return True
    now = datetime.now(PACIFIC)
    return now.month in SEASON_MONTHS


def ensure_xml(urls: list[str], lastmod: str) -> int:
    text = SITEMAP.read_text(encoding='utf-8')
    added = 0
    for url in urls:
        loc = f'https://fullcourtbuckets.com{url}'
        block = (
            '  <url>\n'
            f'    <loc>{loc}</loc>\n'
            f'    <lastmod>{lastmod}</lastmod>\n'
            '    <priority>0.8</priority>\n'
            '  </url>\n'
        )
        if f'<loc>{loc}</loc>' in text:
            continue
        insert_at = text.rfind('</urlset>')
        for match in re.finditer(r'<loc>([^<]+)</loc>', text):
            if match.group(1) > loc:
                insert_at = text.rfind('  <url>', 0, match.start())
                break
        text = text[:insert_at] + block + text[insert_at:]
        added += 1
    if '\u2014' in text:
        raise RuntimeError('Em dash in pages sitemap')
    SITEMAP.write_text(text, encoding='utf-8')
    return added


def ensure_html(links: list[tuple[str, str]]) -> None:
    text = HTML_SITEMAP.read_text(encoding='utf-8')
    items = ''.join(f'<li><a href="{href}">{label}</a></li>' for href, label in links)
    section = f'<section class="section" id="sitemap-international"><h2>International</h2><ul class="sitemap-list">{items}</ul></section>'
    if 'id="sitemap-international"' in text:
        text = re.sub(
            r'<section class="section" id="sitemap-international">.*?</section>',
            section,
            text,
            count=1,
            flags=re.S,
        )
    else:
        text = text.replace('</main>', section + '</main>', 1)
    HTML_SITEMAP.write_text(text, encoding='utf-8')


def patch_story_lead(root: Path) -> None:
    """Keep the Betts story opening on the same fact the daily job picks."""
    path = root / 'news' / 'lauren-betts-fenerbahce-stats-schedule' / 'index.html'
    if not path.is_file():
        return
    import intl_leads
    lead = intl_leads.text('lauren-betts-story')
    # The fact starts with her name. The page links that name.
    body = lead
    if body.startswith('Lauren Betts '):
        body = (
            '<a class="inline-link" href="/wnba/lauren-betts/" target="_blank" rel="noopener">Lauren Betts</a> '
            + body[len('Lauren Betts '):]
        )
    text = path.read_text(encoding='utf-8')
    start = '<!--intl-lead-->'
    end = '<!--/intl-lead-->'
    block = start + body + end
    if start in text and end in text:
        updated = text[:text.index(start)] + block + text[text.index(end) + len(end):]
    else:
        return
    if updated != text:
        path.write_text(updated, encoding='utf-8')


def write_unpublished(root: Path) -> None:
    lines = [
        '# International pages not published',
        '',
        'These did not clear the bar (at least 3 of 5 unique elements, or a stat that could not be verified). They are not thin standalone URLs.',
        '',
        '## National teams folded into a regional hub',
        '',
    ]
    for slug, text in intl_build.FOLDED.items():
        lines.append(f'- `{slug}`: {text}')
    lines += [
        '',
        '## Tier B and tier C',
        '',
        'The other tier B teams in `national_team_list.csv` did not get a sourced result, a confirmed club tie, and a distinct story together. They are rows on the EuroBasket, AmeriCup, Asia Cup, or AfroBasket hub.',
        '',
        '## Player blocks not added',
        '',
        '- Hailey Van Lith: Tokomanawa Queens placement was not confirmed from a league or club source.',
        '- Chennedy Carter: Sichuan placement was not confirmed.',
        '- Awa Fam: the Superdeporte rest-and-train quote was not re-opened, so no winter status block was published.',
        '- Carla Leite: Çukurova was not confirmed. Her France camp absence is on the France page.',
        '- Deja Kelly: Kavalas was not confirmed.',
        '- Marta Suárez: Valencia was not confirmed from a FIBA roster in this pass.',
        '',
        '## Facts left unconfirmed',
        '',
        '- Zandalasini leaving Schio: one newspaper on Dec 1, and a same-day rewrite of it. Not treated as official.',
        '- Li Yueru leaving Shanxi around Dec 18: quoted by Titan Sports from a Shanxi announcement. The original club post was not opened. The date is still in the future as of Dec 10.',
        '- France vs Ukraine in Riga: scheduled by the FFBB. The score was not re-pulled, so it is not printed. The exposure file still says the group was 3-0 on Dec 1.',
        '- Tima Pouye ACL: not on the federation Cup recap used here.',
        '- WCBA and full-season Turkish league US broadcasts: not confirmed.',
        '- EuroLeague Women play-in dates and the Final Six: not re-checked, so they are not on the page.',
        '- Kennedy Burke as a Türkiye national-team player: listed in the exposure file and not confirmed, so she is excluded.',
        '- Club pay ranges: not published from a citable source.',
        '',
    ]
    path = root / 'docs' / 'international-unpublished.md'
    path.write_text('\n'.join(lines), encoding='utf-8')


def sync(root: Path = ROOT, force: bool = False) -> int:
    if not in_season(force):
        print('Outside the overseas season window (October through April, Pacific). No update.')
        return 0
    import intl_leads
    intl_leads.refresh(root)
    routes = intl_build.build(root)
    if len(routes) < 10:
        raise RuntimeError('International page count dropped sharply')
    intl_player_block.apply(root)
    patch_story_lead(root)
    labels = [(route, route.strip('/').replace('/', ' / ')) for route in routes]
    ensure_xml(routes, '2026-12-10')
    ensure_html(labels)
    write_unpublished(root)
    print(f'Rebuilt {len(routes)} international URLs.')
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    raise SystemExit(sync(force=args.force))


if __name__ == '__main__':
    main()
