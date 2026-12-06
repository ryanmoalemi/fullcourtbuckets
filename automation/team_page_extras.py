"""Extra blocks for the 15 WNBA team pages.

Sources:
* api/wnba-standings for the record line (built by build_standings.py).
* data/wnba/team-facts.json, a snapshot of each club's WNBA.com team page
  (automation/fetch_team_facts.py), for team ranks and developmental tags.
* The players' own 2026 season lines in data/wnba/players.
* data/wnba/player-draft.json, team-history.json and schedule-2026.json, snapshots
  of WNBA.com player pages, standings and the league schedule feed
  (automation/fetch_team_extras.py).
* data/wnba/arena-capacity.json, venue-operator or league capacity figures with a
  source URL per arena.

Time-sensitive text sits in data-fcb-dynamic sections that the builder refills
on every run. Nothing here is invented: a missing field is left out.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import unicodedata
from pathlib import Path

BASE = 'https://fullcourtbuckets.com'
FACTS_PATH = ('data', 'wnba', 'team-facts.json')
END = '<!--/fcb-dynamic-->'
CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def _ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')
    return f'{number}{suffix}'


def norm_name(name: str) -> str:
    text = unicodedata.normalize('NFKD', str(name or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z]', '', text.casefold())


_FACTS_CACHE: dict = {}


def load_facts(root) -> dict:
    if root is None:
        return {}
    path = Path(root).joinpath(*FACTS_PATH)
    key = str(path)
    if key not in _FACTS_CACHE:
        try:
            _FACTS_CACHE[key] = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            _FACTS_CACHE[key] = {}
    return _FACTS_CACHE[key]


def team_facts(root, name: str) -> dict:
    return (load_facts(root).get('teams') or {}).get(name) or {}


def facts_checked(root) -> str:
    """Day the WNBA.com snapshot was taken, in Pacific time (the site's clock)."""
    raw = str(load_facts(root).get('checked_at') or '')
    if not raw:
        return ''
    try:
        import datetime as dt
        from zoneinfo import ZoneInfo
        return dt.datetime.fromisoformat(raw).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    except ValueError:
        return raw[:10]


def roster_facts(facts: dict, player_name: str, number: str = '') -> dict:
    roster = facts.get('roster') or {}
    wanted = norm_name(player_name)
    for name, row in roster.items():
        if norm_name(name) == wanted:
            return row
    # Same surname and jersey number (Madison/Madi Scott, accents).
    last = norm_name(str(player_name).split()[-1]) if player_name else ''
    for name, row in roster.items():
        if number and str(row.get('number') or '') == str(number) and norm_name(name.split()[-1]) == last:
            return row
    return {}


def dynamic(tag: str, kind: str, source: str, updated: str, body: str, attrs: str = '') -> str:
    return (
        f'<{tag}{attrs} data-fcb-dynamic="{esc(kind)}" data-fcb-source="{esc(source)}" '
        f'data-fcb-updated="{esc(updated)}">{body}</{tag}>{END}'
    )


def substantive_day(root, team_name: str) -> str:
    """Latest day this team page's record or schedule actually describes."""
    days = [day for day in (standings_day(root), facts_checked(root)) if day]
    if root is not None and team_name:
        for row in team_schedule(root, team_name):
            day = str((row or {}).get('date') or '')[:10]
            if len(day) == 10 and day[4] == '-' and day[7] == '-':
                days.append(day)
    return max(days) if days else ''


def standings_day(root) -> str:
    if root is None:
        return ''
    try:
        data = json.loads((Path(root) / 'api' / 'wnba-standings').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return ''
    return str(data.get('updatedAt') or '')[:10]


def record_text(name: str, standing: dict | None, conference: str) -> str:
    if not standing or not isinstance(standing.get('wins'), int) or not isinstance(standing.get('losses'), int):
        return ''
    text = f'{standing["wins"]}-{standing["losses"]} in the 2026 regular season'
    rank = standing.get('conferenceRank')
    if isinstance(rank, int) and not isinstance(rank, bool):
        text += f', {_ordinal(rank)} in the {conference or "conference"}'
    seed = standing.get('playoffSeed')
    if isinstance(seed, int) and not isinstance(seed, bool) and 1 <= seed <= 8:
        text += f' and the No. {seed} playoff seed'
    return text


def lead_html(root, slot: dict, standing: dict | None, count: int) -> str:
    """One-line lead under the H1: record, seed and roster size."""
    name = slot['full_name']
    conference = str(slot.get('conference') or (standing or {}).get('conference') or '').strip()
    if conference and not conference.endswith('Conference'):
        conference += ' Conference'
    noun = 'player' if count == 1 else 'players'
    record = record_text(name, standing, conference)
    sentence = f'The {name} went {record}. ' if record else ''
    sentence += f'{count} {noun} are on the current roster.'
    return dynamic('p', 'team-status', 'api/wnba-standings', standings_day(root), esc(sentence), ' class="team-lead"')



SUN_SALE_URL = 'https://www.wnba.com/news/wnba-nba-approve-connecticut-sun-sale'
LOTTERY_URL = 'https://www.wnba.com/news/2027-draft-lottery-results'
DREAM_ARENA_URL = 'https://www.wnba.com/news/atlanta-dream-announces-multi-year-agreement-to-play-all-home-games-at-state-farm-arena'
_KEY_FACT_RE = re.compile(r'<p class="team-key-fact">.*?</p>', re.S)


def key_fact_html(slot: dict) -> str:
    """One-line franchise fact under the lead. Empty for teams that do not need one."""
    slug = (slot or {}).get('slug')
    if slug == 'connecticut-sun':
        return (
            '<p class="team-key-fact">The '
            f'<a href="{esc(SUN_SALE_URL)}" target="_blank" rel="noopener">May 13, 2026 WNBA and NBA approval</a> '
            'says the franchise relocates to Houston for the 2027 season. The '
            f'<a href="{esc(LOTTERY_URL)}" target="_blank" rel="noopener">Nov. 15, 2026 draft lottery release</a> '
            'calls that club the Houston Comets and gives it the No. 2 pick.</p>'
        )
    if slug == 'atlanta-dream':
        return (
            '<p class="team-key-fact">The '
            f'<a href="{esc(DREAM_ARENA_URL)}" target="_blank" rel="noopener">Oct. 6, 2026 Dream release</a> '
            'says that in 2027 each team plays 50 regular-season games and the Dream plays all 25 home games at State Farm Arena. '
            'Gateway Center Arena is the 2026 home arena.</p>'
        )
    return ''


def apply_key_fact(page: str, slot: dict) -> str:
    """Keep the key fact inside the directory header, just after the lead."""
    fact = key_fact_html(slot)
    page = _KEY_FACT_RE.sub('', page)
    if not fact:
        return page
    start = page.find('<section class="directory-header">')
    end = page.find('</section>', start)
    if start < 0 or end < 0:
        raise ValueError(f'{slot.get("slug")} is missing a directory header')
    return page[:end] + fact + page[end:]


RANK_LABELS = (('ppg', 'Points'), ('rpg', 'Rebounds'), ('apg', 'Assists'), ('oppg', 'Points allowed'))


def ranks_html(root, slot: dict) -> str:
    facts = team_facts(root, slot['full_name'])
    ranks = facts.get('ranks') or {}
    items = []
    for key, label in RANK_LABELS:
        row = ranks.get(key) or {}
        value, rank = row.get('value'), row.get('rank')
        if value is None or not isinstance(rank, int):
            continue
        items.append(
            f'<li><span class="rank-label">{esc(label)}</span> <strong>{esc(value)}</strong> '
            f'per game <span class="rank-place">({_ordinal(rank)} of 15)</span></li>'
        )
    if not items:
        return ''
    source = esc(facts.get('source') or 'https://www.wnba.com/')
    body = (
        f'<ul class="team-ranks">{"".join(items)}</ul>'
        f'<p class="muted small">League ranks as listed on <a href="{source}" target="_blank" rel="noopener">WNBA.com</a>, '
        f'checked {esc(facts_checked(root))}.</p>'
    )
    return (
        '<section class="section" id="team-ranks"><p class="eyebrow">2026 regular season</p><h2>League ranks</h2>'
        + dynamic('div', 'team-ranks', 'data/wnba/team-facts.json', facts_checked(root), body)
        + '</section>'
    )


# WNBA.com still prints Lynne Roberts in the Sparks background field, but the
# coaches list has no head coach. The team parted ways with her on Sept. 25, 2026
# (https://sparks.wnba.com/news/los-angeles-sparks-part-ways-with-head-coach-lynne-roberts).
# Liberty's coaches list was empty on Nov. 11, 2026, after the Nov. 3 firing
# (https://apnews.com/article/liberty-demarco-fired-a12a4cd0f5459d1b5a5499b3c86a59fa).
# A later name in team-facts replaces this vacancy.
VACANT_HEAD_COACH = {
    'Los Angeles Sparks': 'Lynne Roberts',
    'New York Liberty': 'Chris DeMarco',
}
COACHING_TRACKER = '/wnba/coaching-tracker/'
# WNBA.com still names the departed general manager. The link is the team release.
GM_OVERRIDE = {
    'Indiana Fever': (
        'Amber Cox',
        'Vacant. <a href="https://fever.wnba.com/news/pacers-sports-entertainment-announces-departure-of-amber-cox-indiana-fever-coo-and-gm" target="_blank" rel="noopener">Fever release, Oct. 23, 2026</a>',
    ),
    'Los Angeles Sparks': (
        'Reagan Pebley',
        '<a href="https://sparks.wnba.com/news/los-angeles-sparks-name-ariana-andonian-general-manager" target="_blank" rel="noopener">Ariana Andonian</a>, named Sept. 4, 2026',
    ),
}


def head_coach_vacant(name: str, facts: dict) -> bool:
    departed = VACANT_HEAD_COACH.get(name)
    if not departed:
        return False
    current = str(facts.get('head_coach') or '').strip()
    return current in ('', departed)


def gm_override(name: str, facts: dict) -> str:
    """Team-release general manager line when WNBA.com still names the old GM."""
    row = GM_OVERRIDE.get(name)
    if not row:
        return ''
    departed, line = row
    current = str(facts.get('general_manager') or '').strip()
    if current in ('', departed):
        return line
    return ''


def faq_items(root, slot: dict, standing: dict | None, leaders: dict, count: int) -> list[tuple[str, str]]:
    """Questions answered only from data on this page."""
    name = slot['full_name']
    facts = team_facts(root, name)
    items = []
    conference = str(slot.get('conference') or '').strip()
    record = record_text(name, standing, conference)
    if record:
        items.append((f'What was the {name} record in 2026?', f'The {name} went {record}.'))
    items.append((f'Who is on the {name} roster?', f'{count} players are on the current {name} roster. The table at the top of this page lists each one with number, position and 2026 per-game averages.'))
    for key, label in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
        row = leaders.get(key)
        if row:
            items.append((f'Who led the {name} in {label} in 2026?', f'{row["name"]} led the {name} with {row[key]} {label} per game in the 2026 regular season.'))
    if head_coach_vacant(name, facts):
        items.append((f'Who is the {name} head coach?', f'The {name} head coach job is vacant.'))
    elif facts.get('head_coach'):
        items.append((f'Who is the {name} head coach?', f'{facts["head_coach"]} is the head coach of the {name}, according to WNBA.com.'))
    if facts.get('arena'):
        items.append((f'Where do the {name} play home games?', f'WNBA.com lists {str(facts["arena"]).strip()} as the {name} home arena.'))
    items.append((f'Where can I watch {name} games with other fans?', 'The Full Court Buckets where-to-watch guide lists bars that show WNBA games, many confirmed with staff.'))
    return items


def faq_html(items: list[tuple[str, str]], updated: str) -> str:
    if not items:
        return ''
    rows = ''.join(
        f'<details class="team-faq-item"><summary>{esc(q)}</summary><p>{esc(a)}'
        + (' <a href="/wnba/where-to-watch/">Where to watch WNBA games</a>.' if 'where-to-watch' in a else '')
        + (f' <a href="{COACHING_TRACKER}">WNBA coaching tracker</a>.' if a.endswith('head coach job is vacant.') else '')
        + '</p></details>'
        for q, a in items
    )
    return (
        '<section class="section" id="faq"><p class="eyebrow">Questions</p><h2>Frequently asked questions</h2>'
        + dynamic('div', 'team-faq', 'api/wnba-standings data/wnba/team-facts.json', updated, rows)
        + '</section>'
    )


def faq_schema(items: list[tuple[str, str]], url: str) -> dict | None:
    if not items:
        return None
    return {
        '@type': 'FAQPage', '@id': url + '#faq',
        'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}}
            for q, a in items
        ],
    }


CSV_FIELDS = ('team', 'number', 'player', 'position', 'developmental', 'draft_year', 'draft_round', 'draft_pick', 'drafted_by', 'undrafted', 'ppg', 'rpg', 'apg', 'mpg', 'profile_url')


def csv_name(slot: dict) -> str:
    return f'{slot["slug"]}-roster-2026.csv'


def roster_csv(slot: dict, rows: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator='\n')
    writer.writerow(CSV_FIELDS)
    for row in rows:
        writer.writerow([
            slot['full_name'], row.get('number') or '', row['name'], row.get('position') or '',
            'yes' if row.get('developmental') else 'no',
            *draft_fields(row.get('draft') or {}),
            row.get('pts') or '', row.get('reb') or '', row.get('ast') or '', row.get('min') or '',
            f'{BASE}/wnba/{row["slug"]}/',
        ])
    return buffer.getvalue()


def download_html(slot: dict, route: str, updated: str) -> str:
    name = slot['full_name']
    href = route + csv_name(slot)
    cite = (
        f'Full Court Buckets, "{name} 2026 roster and season averages," '
        f'{BASE}{route}, updated {updated}. CC0 1.0.'
    )
    body = (
        f'<p><a class="data-download" href="{esc(href)}" download>Download the {esc(name)} roster (CSV)</a>. '
        f'<a class="data-download" href="{esc(route + history_csv_name(slot))}" download>season-by-season history (CSV)</a> and '
        f'<a class="data-download" href="{esc(route + schedule_csv_name(slot))}" download>2026 schedule and results (CSV)</a>. '
        f'All released under <a href="{CC0}" target="_blank" rel="noopener">CC0 1.0</a>: free to use with no permission needed.</p>'
        f'<p class="cite-this"><strong>Cite this:</strong> {esc(cite)}</p>'
    )
    return (
        '<section class="section" id="data-download"><p class="eyebrow">Data</p><h2>Download and cite</h2>'
        + dynamic('div', 'team-download', 'data/wnba/players', updated, body)
        + '</section>'
    )


# ---------------------------------------------------------------- phase 2 --

_PORTRAITS: dict = {}


def portraits(root) -> dict:
    """Approved player portraits keyed by slug (content/player-illustrations.json)."""
    if root is None:
        return {}
    key = str(root)
    if key not in _PORTRAITS:
        found = {}
        try:
            data = json.loads((Path(root) / 'content' / 'player-illustrations.json').read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            data = {}
        for row in data.get('portraits') or []:
            if row.get('approved') and row.get('slug') and str(row.get('src') or '').startswith('/'):
                found[row['slug']] = row['src']
        _PORTRAITS[key] = found
    return _PORTRAITS[key]


def initials(name: str) -> str:
    parts = [part for part in re.split(r'[\s-]+', str(name or '')) if part[:1].isalpha()]
    if not parts:
        return '?'
    letters = parts[0][0] + (parts[-1][0] if len(parts) > 1 else '')
    return letters.upper()


def headshot_html(root, slug: str, name: str) -> str:
    """Circle headshot beside a name; an initials avatar when no approved photo exists."""
    src = portraits(root).get(slug)
    if src:
        return (f'<img class="roster-face" src="{esc(src)}" alt="" width="40" height="40" '
                f'loading="lazy" decoding="async">')
    return f'<span class="roster-face roster-face-fallback" aria-hidden="true">{esc(initials(name))}</span>'


def bio_cells(official: dict) -> list[str]:
    """Height, age, experience and school/country from WNBA.com; blank when not listed."""
    raw = official.get('experience')
    exp = str(raw).strip() if raw is not None else ''
    if exp == 'R':
        exp = 'Rookie'
    elif exp:
        exp = f'{exp} yr' if exp == '1' else f'{exp} yrs'
    school = str(official.get('school') or '').strip()
    country = str(official.get('country') or '').strip()
    if school and country and country != 'USA':
        origin = f'{school} / {country}'
    else:
        origin = school or country
    values = [str(official.get('height') or '').strip(), official.get('age'), exp, origin]
    return [esc(v) if v not in (None, '') else '' for v in values]


def _games(root) -> list[dict]:
    if root is None:
        return []
    out = []
    for path in sorted((Path(root) / 'data' / 'games').glob('2026-*.json')):
        try:
            game = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            continue
        if game.get('status') == 'final' and game.get('season') in (2026, None):
            out.append(game)
    return out


def _recaps(slot: dict) -> list:
    try:
        import team_season
        return list(team_season.COVERAGE.get(slot['slug']) or [])
    except Exception:
        return []


def _pbp_index(root) -> dict:
    """Feed game id -> published recap and play-by-play paths."""
    found = {}
    try:
        pages = json.loads((Path(root) / 'data' / 'fcb-game-pages.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        pages = {}
    for espn_id, href in pages.items():
        if isinstance(href, str):
            found[str(espn_id)] = {'pbp': href, 'recap': ''}
    try:
        conf = json.loads((Path(root) / 'data' / 'pbp-games.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        conf = {}
    for espn_id, game in (conf.get('games') or {}).items():
        number = game.get('number')
        pbp = f'/wnba/finals/2026/game-{number}/play-by-play/' if number else ''
        if pbp and not (Path(root) / pbp.strip('/') / 'index.html').is_file():
            pbp = ''
        recap = game.get('recap') or ''
        if recap and not (Path(root) / recap.strip('/') / 'index.html').is_file():
            recap = ''
        slot = found.setdefault(str(espn_id), {'pbp': '', 'recap': ''})
        if pbp:
            slot['pbp'] = pbp
        if recap:
            slot['recap'] = recap
    return found


def _finals_teams(root) -> dict:
    """Abbreviation to full name for the clubs in data/finals-schedule.json."""
    try:
        finals = json.loads((Path(root) / 'data' / 'finals-schedule.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError, TypeError):
        return {}
    names = {}
    for game in _games(root):
        for side in ('home', 'away'):
            t = game.get(side) or {}
            if t.get('abbreviation'):
                names[t['abbreviation']] = t.get('full_name') or t['abbreviation']
    clubs = set()
    for game in finals.get('games') or []:
        for key in ('home', 'away'):
            abbr = game.get(key)
            if isinstance(abbr, str) and abbr:
                clubs.add(abbr)
    return {abbr: names.get(abbr, abbr) for abbr in sorted(clubs)}


def playoff_html(root, slot: dict) -> str:
    """2026 playoff results and next scheduled games, from data/games and data/finals-schedule.json."""
    if root is None:
        return ''
    name = slot['full_name']
    played = []
    abbr = ''
    for game in _games(root):
        home, away = game.get('home') or {}, game.get('away') or {}
        if name not in (home.get('full_name'), away.get('full_name')):
            continue
        mine, other = (home, away) if home.get('full_name') == name else (away, home)
        abbr = mine.get('abbreviation') or abbr
        if not isinstance(mine.get('score'), int) or not isinstance(other.get('score'), int):
            continue
        played.append((game, mine, other, mine is home))
    pbp = _pbp_index(root)
    try:
        finals = json.loads((Path(root) / 'data' / 'finals-schedule.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        finals = {}
    clubs = _finals_teams(root)
    played_ids = {str(game.get('espn_game_id') or '') for game, *_rest in played}
    played_dates = {str(game.get('date') or '') for game, *_rest in played}
    try:
        import finals_series
        champion = bool((finals_series.series(root) or {}).get('champion'))
    except Exception:
        champion = False
    upcoming = [] if champion else [
        g for g in finals.get('games') or []
        if abbr and abbr in (g.get('home'), g.get('away'))
        and str(g.get('espn_game_id') or '') not in played_ids
        and str(g.get('date') or '') not in played_dates
    ]
    if not played and not upcoming:
        return ''
    recaps = {score: (href, label) for href, label, score in _recaps(slot)}
    rows = []
    for game, mine, other, at_home in played:
        won = mine['score'] > other['score']
        score = f'{mine["score"]}-{other["score"]}'
        alt = f'{other["score"]}-{mine["score"]}'
        ot = ' (OT)' if game.get('overtime') else ''
        extra = []
        linked = pbp.get(str(game.get('espn_game_id') or ''), {})
        recap = recaps.get(score) or recaps.get(alt)
        recap_href = (recap[0] if recap else '') or linked.get('recap') or ''
        if recap_href:
            extra.append(f'<a class="inline-link" href="{esc(recap_href)}">Recap</a>')
        page = linked.get('pbp') or ''
        if page:
            extra.append(f'<a class="inline-link" href="{esc(page)}">Play-by-play</a>')
        rows.append(
            f'<tr><td>{esc(game.get("date") or "")}</td>'
            f'<td>{"vs." if at_home else "at"} {esc(other.get("full_name") or "")}</td>'
            f'<td>{"W" if won else "L"} {esc(score)}{ot}</td><td>{" · ".join(extra)}</td></tr>'
        )
    for game in upcoming:
        where = 'vs.' if game.get('home') == abbr else 'at'
        opp = next((t for t in clubs if t != abbr), '')
        tag = ' (if needed)' if game.get('if_needed') else ''
        rows.append(
            f'<tr class="upcoming"><td>{esc(game.get("day") or game.get("date") or "")}</td>'
            f'<td>Finals Game {esc(game.get("game"))}{tag}: {where} {esc(clubs.get(opp, opp))}</td>'
            f'<td>{esc(game.get("time") or "")}</td><td>{esc(game.get("tv") or "")}</td></tr>'
        )
    last = max([g.get('date') or '' for g, *_ in played] + [''])
    checked = f'<p class="muted small">Source check: results through {esc(last)}.</p>' if last else ''
    table = (
        '<div class="table-scroll" role="region" tabindex="0" aria-label="2026 playoff games">'
        '<table><caption>2026 playoff results and upcoming games. Scores from the site\'s committed box scores; '
        'times as published by the league.</caption>'
        '<thead><tr><th scope="col">Date</th><th scope="col">Game</th><th scope="col">Result or time</th>'
        '<th scope="col">Links or TV</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )
    body = dynamic('div', 'team-schedule', 'data/games data/finals-schedule.json', last, checked + table)
    return ('<section class="section" id="schedule"><p class="eyebrow">2026 postseason</p>'
            f'<h2>Playoff results and schedule</h2>{body}</section>')


def franchise_html(root, slot: dict) -> str:
    """Franchise facts as listed on the club's WNBA.com team page. Missing fields stay out."""
    facts = team_facts(root, slot['full_name'])
    if not facts:
        return ''
    source = facts.get('source') or ''
    items = []
    if facts.get('founded'):
        items.append(('First season', esc(facts['founded'])))
    arena = str(facts.get('arena') or '').strip()
    if arena:
        cap, cap_src = arena_capacity(root, slot['full_name'], facts)
        cap_html = ''
        if cap:
            label = f'{cap:,}' + (f' for {cap_src["label"]}' if cap_src.get('label') else '')
            cap_html = (f' (capacity {label}, per <a href="{esc(cap_src["source"])}" target="_blank" '
                        f'rel="noopener">{esc(cap_src["source_name"])}</a>)')
        items.append(('Arena', esc(arena) + cap_html))
    if head_coach_vacant(slot['full_name'], facts):
        items.append(('Head coach', f'Vacant. <a href="{COACHING_TRACKER}">WNBA coaching tracker</a>'))
    elif facts.get('head_coach'):
        items.append(('Head coach', esc(str(facts['head_coach']).strip())))
    gm_line = gm_override(slot['full_name'], facts)
    for key, label in (('general_manager', 'General manager'), ('owner', 'Owner')):
        if key == 'general_manager' and gm_line:
            items.append((label, gm_line))
        elif facts.get(key):
            items.append((label, esc(str(facts[key]).strip())))
    titles = [str(t.get('year')) for t in facts.get('championships') or [] if t.get('year')]
    items.append(('WNBA championships', esc(', '.join(titles)) if titles else 'None'))
    cups = facts.get('commissioners_cup') or []
    if cups:
        items.append(("Commissioner's Cup", esc(', '.join(str(c) for c in cups))))
    site = facts.get('official_site')
    if site:
        items.append(('Official site', f'<a href="{esc(site)}" rel="noopener" target="_blank">{esc(site.split("//")[-1].rstrip("/"))}</a>'))
    dl = ''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in items)
    parts = [f'<dl class="franchise-facts">{dl}</dl>']
    leaders = facts.get('franchise_leaders') or {}
    li = ''.join(
        f'<li>{esc(k.capitalize())}: {esc(v.get("player"))} ({int(v["total"]):,})</li>'
        for k, v in leaders.items() if v.get('player') and isinstance(v.get('total'), int)
    )
    if li:
        parts.append(f'<h3>Franchise career leaders</h3><ul class="teammate-list">{li}</ul>')
    hof = facts.get('hall_of_fame') or []
    if hof:
        rows = ''.join(
            f'<tr><td>{esc(h.get("player") or "")}</td><td>{esc(h.get("position") or "")}</td>'
            f'<td>{esc(h.get("seasons") or "")}</td><td>{esc(h.get("inducted") or "")}</td></tr>'
            for h in hof
        )
        parts.append(
            '<h3>Hall of Famers</h3><div class="table-scroll" role="region" tabindex="0" aria-label="Hall of Famers">'
            '<table><thead><tr><th scope="col">Player</th><th scope="col">Pos</th><th scope="col">With team</th>'
            f'<th scope="col">Inducted</th></tr></thead><tbody>{rows}</tbody></table></div>'
        )
    if cap and cap_src.get('override'):
        parts.append(f'<p class="muted small">{esc(cap_src["override"])}</p>')
    gm_note = ' The general manager line follows the linked team release.' if gm_line else ''
    if source and head_coach_vacant(slot['full_name'], facts):
        credit = (f'<p class="muted small">Head coach status is on the <a href="{COACHING_TRACKER}">WNBA coaching tracker</a>.'
                  f'{gm_note} '
                  f'Other franchise facts as listed on <a href="{esc(source)}" target="_blank" rel="noopener">WNBA.com</a>, '
                  f'checked {esc(facts_checked(root))}.</p>')
    elif source and gm_line:
        credit = (f'<p class="muted small">The general manager line follows the linked team release. '
                  f'Other franchise facts as listed on <a href="{esc(source)}" target="_blank" rel="noopener">WNBA.com</a>, '
                  f'checked {esc(facts_checked(root))}.</p>')
    else:
        credit = (f'<p class="muted small">Franchise facts as listed on <a href="{esc(source)}" target="_blank" '
                  f'rel="noopener">WNBA.com</a>, checked {esc(facts_checked(root))}.</p>') if source else ''
    return ('<section class="section" id="franchise"><p class="eyebrow">Franchise</p>'
            f'<h2>About the {esc(slot["full_name"])}</h2>{"".join(parts)}{credit}</section>')


PRIDE_IMAGE = '/images/illustrations/lgbtq-pickup-basketball-rainbow-court'
PRIDE_IMAGE_WEBP = PRIDE_IMAGE + '.webp'
# 640, 1024, and 1688 px wide WebP files. The page paints the image at up to 1200 px.
PRIDE_IMAGE_SRCSET = ', '.join([
    f'{PRIDE_IMAGE}-640.webp 640w',
    f'{PRIDE_IMAGE}-1024.webp 1024w',
    f'{PRIDE_IMAGE}.webp 1688w',
])
PRIDE_IMAGE_SIZES = '(min-width: 1264px) 1200px, calc(100vw - 32px)'
PRIDE_ALT = (
    'Two players go up for a shot on an outdoor basketball court painted with '
    'rainbow stripes, seen from above near the hoop.'
)
SKY_DI_URL = 'https://sky.wnba.com/diversity-and-inclusion'


def pride_community_html(root, slot: dict) -> str:
    """Chicago Sky Pride Night note plus FCB's LGBTQ+ pickup illustration.

    Only the Sky page gets this block. The Pride Night wording is from the
    team's official Diversity and Inclusion page, checked Dec. 5, 2026. The
    illustration is not a photograph of a real game, court, or player.
    """
    if not slot or slot.get('slug') != 'chicago-sky':
        return ''
    caption = 'Image: Full Court Buckets (AI-generated illustration)'
    figure = (
        f'<figure class="community-photo"><picture>'
        f'<source type="image/webp" srcset="{esc(PRIDE_IMAGE_SRCSET)}" sizes="{esc(PRIDE_IMAGE_SIZES)}">'
        f'<img src="{esc(PRIDE_IMAGE_WEBP)}" alt="{esc(PRIDE_ALT)}" '
        f'width="1688" height="950" decoding="async" loading="lazy">'
        f'</picture><figcaption>{esc(caption)}</figcaption></figure>'
    )
    p1 = (
        f'<p>The official Chicago Sky <a class="inline-link" href="{esc(SKY_DI_URL)}" '
        f'target="_blank" rel="noopener">Diversity and Inclusion page</a> says the team '
        f'celebrates LGBTQ Pride Month in June, and invites players, fans, and employees '
        f'to Pride Night. That page does not list a 2026 date. Use the official team '
        f'site for the next date, tickets, and any community events around the game.</p>'
    )
    p2 = (
        '<p>The illustration above is an AI-generated image of an LGBTQ+ pickup game '
        'on a rainbow-painted outdoor court. It is not a photograph of a real game, '
        'a real court, or any Sky or WNBA player.</p>'
    )
    return (
        '<section class="section" id="pride-night"><p class="eyebrow">Community</p>'
        f'<h2>Pride Night</h2>{figure}{p1}{p2}</section>'
    )


# ------------------------------------------------- draft, history, schedule --

_JSON: dict = {}


def _load(root, name: str) -> dict:
    if root is None:
        return {}
    path = Path(root) / 'data' / 'wnba' / name
    key = str(path)
    if key not in _JSON:
        try:
            _JSON[key] = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            _JSON[key] = {}
    return _JSON[key]


def _as_int(value):
    try:
        return int(str(value).replace(',', '').strip())
    except (TypeError, ValueError):
        return None


def arena_capacity(root, team: str, facts: dict) -> tuple[int | None, dict]:
    """Capacity and its source: the venue/league figure when filed, else WNBA.com's."""
    filed = (_load(root, 'arena-capacity.json').get('teams') or {}).get(team) or {}
    if _as_int(filed.get('capacity')):
        return _as_int(filed['capacity']), filed
    cap = _as_int(facts.get('arena_capacity'))
    if cap:
        return cap, {'source': facts.get('source') or '', 'source_name': 'WNBA.com', 'label': ''}
    return None, {}


def player_draft(root, team: str, name: str) -> dict:
    wanted = norm_name(name)
    rows = (_load(root, 'player-draft.json').get('players') or {}).values()
    for row in rows:
        if row.get('team') == team and norm_name(row.get('player')) == wanted:
            return row
    for row in rows:
        if norm_name(row.get('player')) == wanted:
            return row
    return {}


def draft_text(row: dict) -> str:
    if row.get('undrafted'):
        return 'Undrafted'
    if row.get('year') and row.get('round') and row.get('pick'):
        text = f'{row["year"]} R{row["round"]}, No. {row["pick"]}'
        return f'{text} ({row["drafted_by"]})' if row.get('drafted_by') else text
    return ''


def draft_fields(row: dict) -> list:
    if row.get('undrafted'):
        return ['', '', '', '', 'yes']
    if row.get('year'):
        return [row.get('year') or '', row.get('round') or '', row.get('pick') or '', row.get('drafted_by') or '', 'no']
    return ['', '', '', '', '']


def history_csv_name(slot: dict) -> str:
    return f'{slot["slug"]}-history.csv'


def schedule_csv_name(slot: dict) -> str:
    return f'{slot["slug"]}-schedule-2026.csv'


def team_history(root, team: str) -> list[dict]:
    return list((_load(root, 'team-history.json').get('teams') or {}).get(team) or [])


def history_html(root, slot: dict) -> str:
    rows = team_history(root, slot['full_name'])
    if not rows:
        return ''
    updated = str(_load(root, 'team-history.json').get('checked_at') or '')[:10]
    body = []
    for r in rows:
        wl = f'{r["wins"]}-{r["losses"]}' if isinstance(r.get('wins'), int) and isinstance(r.get('losses'), int) else ''
        body.append(f'<tr><td>{r["season"]}</td><td>{esc(r.get("team_name") or "")}</td><td>{esc(wl)}</td>'
                    f'<td>{esc(r.get("finish") or "")}</td><td>{esc(r.get("playoffs") or "")}</td></tr>')
    table = (
        '<div class="table-scroll" role="region" tabindex="0" aria-label="Season-by-season history">'
        '<table><caption>Season-by-season regular-season record, finish and playoff result.</caption>'
        '<thead><tr><th scope="col">Season</th><th scope="col">Team</th><th scope="col">W-L</th>'
        '<th scope="col">Finish</th><th scope="col">Playoffs</th></tr></thead>'
        f'<tbody>{"".join(body)}</tbody></table></div>'
        '<p class="muted small">Methods: W-L and finish from <a href="https://www.wnba.com/standings" target="_blank" '
        'rel="noopener">WNBA.com standings</a> for 2010 on (finish is the standings rank: by conference through 2015, '
        'league-wide from 2016). For 1997-2009 the W-L is counted from final regular-season scores in the '
        '<a href="https://www.wnba.com/schedule" target="_blank" rel="noopener">WNBA.com schedule</a>, and the finish is '
        'the conference rank from archived WNBA.com standings pages (<a href="https://web.archive.org/" target="_blank" '
        'rel="noopener">Wayback Machine</a>) for 1998, 2002-2004 and 2007-2009. No archived official table was found for '
        '1997, 1999-2001, 2005 or 2006, so those finishes come from <a href="https://www.basketball-reference.com/wnba/" '
        'target="_blank" rel="noopener">Basketball-Reference</a> (not an official source); every W-L in those tables '
        'matches the WNBA.com count. The CSV names the source of each finish. Playoff result from the series line in '
        'the same schedule. Team name is the name the franchise played under that season.</p>'
    )
    return ('<section class="section" id="history"><p class="eyebrow">Franchise history</p>'
            f'<h2>Season by season</h2>{dynamic("div", "team-history", "data/wnba/team-history.json", updated, table)}</section>')


def _team_id(root, team: str):
    for tid, name in (_load(root, 'schedule-2026.json').get('teams') or {}).items():
        if name == team:
            return int(tid)
    return None


def _box_scores(root) -> dict:
    """Final box scores keyed by (date, home full name, away full name)."""
    found = {}
    for game in _games(root):
        home, away = game.get('home') or {}, game.get('away') or {}
        if not isinstance(home.get('score'), int) or not isinstance(away.get('score'), int):
            continue
        key = (str(game.get('date') or ''), home.get('full_name') or '', away.get('full_name') or '')
        if all(key):
            found[key] = game
    return found


def _finals_links(root) -> dict:
    """Date -> recap and play-by-play for Finals games we have published."""
    found = {}
    path = Path(root) / 'data' / 'pbp-games.json'
    try:
        conf = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return found
    for game in (conf.get('games') or {}).values():
        number = game.get('number')
        pbp = f'/wnba/finals/2026/game-{number}/play-by-play/' if number else ''
        if pbp and not (Path(root) / pbp.strip('/') / 'index.html').is_file():
            pbp = ''
        recap = game.get('recap') or ''
        if recap and not (Path(root) / recap.strip('/') / 'index.html').is_file():
            recap = ''
        if game.get('date'):
            found[game['date']] = {'recap': recap, 'pbp': pbp}
    return found


def _place_name(full_name: str) -> str:
    parts = str(full_name or '').split()
    return ' '.join(parts[:-1]) if len(parts) > 1 else str(full_name or '')


def _apply_box_scores(root, games: list, names: dict) -> None:
    """Fill missing scores from data/games and recompute Finals series lines.

    One row per game id. A scheduled row and a completed box for the same id
    stay one game. Series text after a clinching win names the winner.
    """
    boxes = _box_scores(root)
    links = _finals_links(root)
    try:
        best_of = int(json.loads((Path(root) / 'data' / 'finals-schedule.json').read_text(encoding='utf-8')).get('best_of') or 7)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        best_of = 7
    need = best_of // 2 + 1
    finals = []
    for game in games:
        home, away = game.get('home') or {}, game.get('away') or {}
        home_name = names.get(home.get('id')) or ''
        away_name = names.get(away.get('id')) or ''
        box = boxes.get((str(game.get('date') or ''), home_name, away_name))
        if box and not isinstance(home.get('score'), int):
            home['score'] = box['home']['score']
            away['score'] = box['away']['score']
            game['status'] = 3
        game['_recap'] = links.get(game.get('date') or '', {}).get('recap') or ''
        game['_pbp'] = links.get(game.get('date') or '', {}).get('pbp') or ''
        label = str(game.get('label') or '')
        if game.get('type') == 'Playoffs' and label.startswith('WNBA Finals'):
            finals.append(game)
    wins = {}
    for game in finals:
        home, away = game['home'], game['away']
        if not isinstance(home.get('score'), int) or not isinstance(away.get('score'), int):
            continue
        if home['score'] == away['score']:
            continue
        winner = home if home['score'] > away['score'] else away
        loser = away if winner is home else home
        wins[winner['id']] = wins.get(winner['id'], 0) + 1
        wins.setdefault(loser['id'], wins.get(loser['id'], 0))
        leader, trailer = (winner, loser) if wins[winner['id']] >= wins[loser['id']] else (loser, winner)
        high, low = wins[leader['id']], wins[trailer['id']]
        if high >= need and high != low:
            game['series'] = f'{_place_name(names.get(winner["id"]) or "")} won {wins[winner["id"]]}-{wins[loser["id"]]}'
        elif high == low:
            game['series'] = f'Series tied {high}-{low}'
        else:
            game['series'] = f'{leader.get("tricode") or ""} leads {high}-{low}'


def team_schedule(root, team: str) -> list[dict]:
    data = _load(root, 'schedule-2026.json')
    tid = _team_id(root, team)
    names = {int(k): v for k, v in (data.get('teams') or {}).items()}
    raw = []
    seen = set()
    for game in data.get('games') or []:
        if tid not in (game['home']['id'], game['away']['id']):
            continue
        game_id = str(game.get('game_id') or '')
        if game_id and game_id in seen:
            continue
        if game_id:
            seen.add(game_id)
        raw.append({
            'game_id': game_id,
            'date': game.get('date') or '',
            'type': game.get('type') or '',
            'label': game.get('label') or '',
            'status': game.get('status'),
            'arena': game.get('arena') or '',
            'series': game.get('series') or '',
            'home': dict(game.get('home') or {}),
            'away': dict(game.get('away') or {}),
        })
    _apply_box_scores(root, raw, names)
    out = []
    for game in raw:
        home = game['home']['id'] == tid
        mine, other = (game['home'], game['away']) if home else (game['away'], game['home'])
        result = ''
        if isinstance(mine.get('score'), int) and isinstance(other.get('score'), int) and (mine['score'] or other['score']):
            result = f'{"W" if mine["score"] > other["score"] else "L"} {mine["score"]}-{other["score"]}'
        kind = {'Regular Season': 'Regular season', 'Comm Cup': "Commissioner's Cup final"}.get(game['type'], game['type'])
        if game['type'] == 'Playoffs' and game.get('label'):
            kind = f'Playoffs: {game["label"]}'
        out.append({
            'game_id': game['game_id'],
            'date': game.get('date') or '',
            'type': kind,
            'home': home,
            'opponent': names.get(other['id']) or other.get('tricode') or '',
            'result': result,
            'arena': game.get('arena') or '',
            'series': game.get('series') or '',
            'recap': game.get('_recap') or '',
            'pbp': game.get('_pbp') or '',
        })
    return out


def schedule_html(root, slot: dict) -> str:
    if root is None:
        return ''
    games = team_schedule(root, slot['full_name'])
    if not games:
        return ''
    recaps = {score: href for href, label, score in _recaps(slot)}
    updated = str(_load(root, 'schedule-2026.json').get('checked_at') or '')[:10]
    rows, w, l = [], 0, 0
    for g in games:
        score = g['result'][2:] if g['result'][:2] in ('W ', 'L ') else ''
        alt = '-'.join(reversed(score.split('-'))) if score else ''
        recap = g.get('recap') or (recaps.get(score) or recaps.get(alt) if score else '')
        links = []
        if recap:
            links.append(f'<a class="inline-link" href="{esc(recap)}">Recap</a>')
        if g.get('pbp'):
            links.append(f'<a class="inline-link" href="{esc(g["pbp"])}">Play-by-play</a>')
        link = ' · '.join(links)
        if g['type'] == 'Regular season' and g['result']:
            w += g['result'].startswith('W')
            l += g['result'].startswith('L')
        rows.append(f'<tr><td>{esc(g["date"])}</td><td>{esc(g["type"])}</td>'
                    f'<td>{"vs." if g["home"] else "at"} {esc(g["opponent"])}</td><td>{esc(g["result"])}</td>'
                    f'<td>{esc(g["arena"])}</td><td>{link}</td></tr>')
    table = (
        '<div class="table-scroll" role="region" tabindex="0" aria-label="2026 schedule and results">'
        f'<table><caption>Every 2026 game: regular season ({w}-{l}), Commissioner\'s Cup final and playoffs.</caption>'
        '<thead><tr><th scope="col">Date</th><th scope="col">Game</th><th scope="col">Opponent</th>'
        '<th scope="col">Result</th><th scope="col">Arena</th><th scope="col">Links</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        '<p class="muted small">Methods: dates (U.S. Eastern), opponents, arenas and final scores from the '
        '<a href="https://www.wnba.com/schedule?season=2026" target="_blank" rel="noopener">WNBA.com schedule</a>.</p>'
    )
    return ('<section class="section" id="season-schedule"><p class="eyebrow">2026 season</p>'
            f'<h2>Schedule and results</h2>{dynamic("div", "team-season-schedule", "data/wnba/schedule-2026.json", updated, table)}</section>')


def history_csv(root, slot: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator='\n')
    writer.writerow(('franchise', 'season', 'team_name', 'wins', 'losses', 'finish', 'playoffs', 'record_source', 'finish_source'))
    for r in team_history(root, slot['full_name']):
        writer.writerow((slot['full_name'], r['season'], r.get('team_name') or '', r.get('wins') if r.get('wins') is not None else '',
                         r.get('losses') if r.get('losses') is not None else '', r.get('finish') or '', r.get('playoffs') or '',
                         r.get('record_source') or '', r.get('finish_source') or (r.get('record_source') if r.get('finish') else '') or ''))
    return buffer.getvalue()


def refresh_published_schedules(root) -> list[str]:
    """Rewrite team schedule CSVs from the schedule file plus final box scores."""
    changed = []
    for path in sorted(Path(root).glob('wnba/teams/*/*-schedule-2026.csv')):
        try:
            lines = path.read_text(encoding='utf-8').splitlines()
            team = lines[1].split(',', 1)[0]
        except (OSError, IndexError):
            continue
        fresh = schedule_csv(root, {'full_name': team, 'slug': path.parent.name})
        current = path.read_text(encoding='utf-8').replace('\r\n', '\n')
        if fresh != current:
            path.write_text(fresh, encoding='utf-8')
            changed.append(path.relative_to(root).as_posix())
    return changed


def schedule_csv(root, slot: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator='\n')
    writer.writerow(('team', 'date_et', 'game', 'home_away', 'opponent', 'result', 'arena', 'series'))
    for g in team_schedule(root, slot['full_name']):
        writer.writerow((slot['full_name'], g['date'], g['type'], 'home' if g['home'] else 'away',
                         g['opponent'], g['result'], g['arena'], g['series']))
    return buffer.getvalue()
