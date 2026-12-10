#!/usr/bin/env python3
"""Inject the overseas-season block into existing player profiles.

The block is marked so a later run replaces it. It does not touch portraits
or the WNBA stats strip. Stats come from data/international/player-overseas.json.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARK_START = '<!--intl-winter-->'
MARK_END = '<!--/intl-winter-->'
SEASON_H2 = '<h2>Season-by-season stats</h2>'


def esc(value) -> str:
    return html.escape('' if value is None else str(value), quote=True)


def load_players(root: Path = ROOT) -> dict:
    path = root / 'data' / 'international' / 'player-overseas.json'
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


def _stat(value) -> str:
    if value is None or value == '':
        return 'not listed'
    return esc(value)


def render_block(player: dict) -> str:
    """One profile block. No placeholder words, no em dashes."""
    status = player.get('winter_status') or ''
    bits = [
        MARK_START,
        '<section class="section" id="overseas-season">',
        '<p class="eyebrow">Also this winter</p>',
        '<h2>Overseas season 2026-27</h2>',
    ]
    line = player.get('line') or ''
    if line:
        bits.append(f'<p>{line}</p>')
    rows = player.get('club_stats') or []
    if rows:
        body = []
        for row in rows:
            body.append(
                '<tr>'
                f'<th scope="row">{esc(row.get("competition"))}</th>'
                f'<td>{_stat(row.get("gp"))}</td>'
                f'<td>{_stat(row.get("min"))}</td>'
                f'<td>{_stat(row.get("ppg"))}</td>'
                f'<td>{_stat(row.get("rpg"))}</td>'
                f'<td>{_stat(row.get("apg"))}</td>'
                f'<td>{_stat(row.get("fg_pct"))}</td>'
                f'<td>{esc(row.get("as_of") or "")}</td>'
                '</tr>'
            )
        bits.append(
            '<div class="table-scroll" role="region" aria-label="Overseas stats" tabindex="0">'
            '<table><caption>Overseas line. A cell says "not listed" when the cited source did not print that number.</caption>'
            '<thead><tr><th scope="col">Competition</th><th scope="col">GP</th><th scope="col">MIN</th>'
            '<th scope="col">PPG</th><th scope="col">RPG</th><th scope="col">APG</th>'
            '<th scope="col">FG%</th><th scope="col">Source date</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>'
        )
    note = player.get('note') or ''
    if note:
        bits.append(f'<p>{note}</p>')
    links = player.get('links') or []
    if links:
        items = ''.join(f'<li><a href="{esc(href)}">{esc(label)}</a></li>' for label, href in links)
        bits.append(f'<ul>{items}</ul>')
    updated = player.get('updated_label') or ''
    if updated:
        bits.append(f'<p class="intl-note">Overseas stats updated {esc(updated)}.</p>')
    bits.append('</section>')
    bits.append(MARK_END)
    html_text = ''.join(bits)
    if '\u2014' in html_text or '\u2013' in html_text:
        raise RuntimeError(f'em or en dash in overseas block for {player.get("slug")}')
    return html_text


def inject(html_text: str, block: str) -> str:
    if MARK_START in html_text and MARK_END in html_text:
        start = html_text.index(MARK_START)
        end = html_text.index(MARK_END) + len(MARK_END)
        return html_text[:start] + block + html_text[end:]
    anchor = html_text.find(SEASON_H2)
    if anchor < 0:
        return html_text.replace('</main>', block + '</main>', 1)
    nxt = html_text.find('<h2', anchor + len(SEASON_H2))
    if nxt < 0:
        nxt = html_text.find('</main>', anchor)
    if nxt < 0:
        return html_text + block
    return html_text[:nxt] + block + html_text[nxt:]


def apply(root: Path = ROOT) -> list[str]:
    changed = []
    players = load_players(root)
    for slug, player in players.items():
        if not player.get('publish_block'):
            continue
        path = root / 'wnba' / slug / 'index.html'
        if not path.is_file():
            continue
        original = path.read_text(encoding='utf-8')
        block = render_block(player)
        updated = inject(original, block)
        if updated != original:
            path.write_text(updated, encoding='utf-8')
            changed.append(slug)
        elif MARK_START not in updated:
            raise RuntimeError(f'Overseas block missing after inject: {slug}')
    return changed
