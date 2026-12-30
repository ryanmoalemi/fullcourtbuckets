#!/usr/bin/env python3
"""Build static FCB profiles from validated local JSON, never from browser API calls.
Python 3.11+, standard library only. No credentials, scraped biographies, or inferred trades.
"""
from __future__ import annotations
import argparse
import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
import html
import json
import math
from pathlib import Path
import re
import unicodedata
from zoneinfo import ZoneInfo

from analytics import GA4_TAG
import homepage_rail
import internal_links as links
import per_game
import season_teams
import site_nav
import rss_feed
import wnba_sync
import team_hub
import team_names
import team_page_extras as team_extras
import seo_meta
from link_graph import page_url

BASE = 'https://fullcourtbuckets.com'
ROBOTS_TXT = (
    'User-agent: *\n'
    'Allow: /\n'
    'Disallow: /review/\n'
    'Disallow: /data/games/\n'
    '\n'
    'Sitemap: https://fullcourtbuckets.com/sitemap.xml\n'
)
SITEMAP_INDEX_LOCS = (
    '/player-sitemap.xml',
    '/pages-sitemap.xml',
)
ADSENSE_TAG = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6621195315204235" crossorigin="anonymous"></script>'
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*\Z')
# Former ADU articles. Full pages stay blocked. Each path publishes only a tiny
# noindex redirect stub, with no Google Analytics tag, sitemap entry, or menu link.
REMOVED_ADU_PATHS = frozenset({
    'adu-cost.html',
    'adu-feasibility-studies.html',
    'adu-financing.html',
    'adu-garage-conversions.html',
    'adu-handbook.html',
    'adu-permitting.html',
    'adu-rental-income.html',
    'attached-adus.html',
    'detached-adus.html',
    'entitymap.html',
    'jadus.html',
    'pre-approved-adu-plans.html',
    'projects/craftsman-backyard-cottage.html',
    'projects/rice-street-east-block.html',
    'projects/rice-street-west-block.html',
    'san-diego-adus.html',
})
SDADU_ORIGIN = 'https://sandiegoadubuilder.com'
SDADU_HOME = SDADU_ORIGIN + '/'
# Live targets checked on 2026-10-04. Same-path URLs that returned HTTP 200 stay.
# The three project case studies returned 404, so those stubs use the homepage.
ADU_REDIRECT_TARGETS = {
    'adu-cost.html': SDADU_ORIGIN + '/adu-cost.html',
    'adu-feasibility-studies.html': SDADU_ORIGIN + '/adu-feasibility-studies.html',
    'adu-financing.html': SDADU_ORIGIN + '/adu-financing.html',
    'adu-garage-conversions.html': SDADU_ORIGIN + '/adu-garage-conversions.html',
    'adu-handbook.html': SDADU_ORIGIN + '/adu-handbook.html',
    'adu-permitting.html': SDADU_ORIGIN + '/adu-permitting.html',
    'adu-rental-income.html': SDADU_ORIGIN + '/adu-rental-income.html',
    'attached-adus.html': SDADU_ORIGIN + '/attached-adus.html',
    'detached-adus.html': SDADU_ORIGIN + '/detached-adus.html',
    'entitymap.html': SDADU_ORIGIN + '/entitymap.html',
    'jadus.html': SDADU_ORIGIN + '/jadus.html',
    'pre-approved-adu-plans.html': SDADU_ORIGIN + '/pre-approved-adu-plans.html',
    'projects/craftsman-backyard-cottage.html': SDADU_HOME,
    'projects/rice-street-east-block.html': SDADU_HOME,
    'projects/rice-street-west-block.html': SDADU_HOME,
    'san-diego-adus.html': SDADU_ORIGIN + '/san-diego-adus.html',
}
COLUMNS = [('games_played','GP'),('min','MIN'),('pts','PTS'),('reb','REB'),('ast','AST'),
           ('stl','STL'),('blk','BLK'),('turnover','TO'),('fg_pct','FG%'),('fg3_pct','3P%'),('ft_pct','FT%')]
# Reader-facing source line. Published pages do not name or link the data vendor.
STATS_SOURCE = 'Full Court Buckets gathers its own game data and verifies it.'
POSITION_WORDS = {'G': 'guard', 'F': 'forward', 'C': 'center', 'Guard': 'guard', 'Forward': 'forward', 'Center': 'center'}

class BuildError(RuntimeError):
    pass

def adu_redirect_html(relative: str) -> str:
    """Tiny GitHub Pages redirect. No analytics, menu, or article copy."""
    return links.permanent_redirect(ADU_REDIRECT_TARGETS[relative])

def reject_removed_adu(relative, content):
    """Allow only the noindex redirect stub. A full ADU page is still refused."""
    if relative in REMOVED_ADU_PATHS:
        if content != adu_redirect_html(relative):
            raise BuildError('Refusing to publish removed ADU content: '+relative)
        return
    if 'sandiegoadubuilder.com' in content:
        raise BuildError('Refusing to publish removed ADU content: '+relative)

def publish_adu_redirects(root: Path) -> None:
    """Write each stub, replacing a full ADU page if one is still on disk."""
    root = Path(root)
    for relative in REMOVED_ADU_PATHS:
        path = root / relative
        content = adu_redirect_html(relative)
        if path.is_file() and path.read_text(encoding='utf-8') == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')

def esc(value):
    return html.escape('' if value is None else str(value), quote=True)

def value(n, integer=False):
    """Format a stored figure. Counting averages use per_game.shown_average.

    Shooting percentages and game-log totals stay here. Per-game points,
    rebounds, assists, and the other counting averages are recovered from
    the integer total and rounded half up in per_game.
    """
    if isinstance(n, bool) or not isinstance(n, (float, int)) or not math.isfinite(n):
        return '-'
    return str(int(n)) if integer and int(n) == n else f'{n:.1f}'


def row_average(row, key: str) -> str:
    """One-decimal counting average for a season row. '-' when it is missing."""
    if not isinstance(row, dict):
        return '-'
    shown = per_game.shown_average(row.get(key), row.get('games_played'))
    return shown if shown is not None else '-'

def timestamp(raw, short=False):
    try:
        date = dt.datetime.fromisoformat(str(raw).replace('Z','+00:00'))
        if date.tzinfo is not None:
            date = date.astimezone(ZoneInfo('America/Los_Angeles'))
        return date.strftime('%b %d, %Y' if short else '%b %d, %Y at %I:%M %p PT')
    except (ValueError, TypeError):
        return 'Not listed'

def tname(team):
    raw = ((team or {}).get('full_name') or (team or {}).get('name') or '').strip()
    if not raw:
        return 'Team not listed'
    return team_names.public_name(raw)

def team_change_html(profile, linking=None, budget=None):
    """Newest-first sentences. The feed does not say trade, signing, or waiver."""
    lines = []
    for entry in profile.get('team_changes') or []:
        if not isinstance(entry, dict):
            continue
        src, dst, raw = entry.get('from'), entry.get('to'), entry.get('date')
        if not src or not dst or not raw:
            continue
        try:
            day = dt.date.fromisoformat(str(raw)[:10])
        except ValueError:
            continue
        label = f'{day.strftime("%b")} {day.day}, {day.year}'
        src_html = links.linked_team_name(src, linking, budget)
        dst_html = links.linked_team_name(dst, linking, budget)
        lines.append(f'<p class="muted">Joined the {dst_html} from the {src_html} on {esc(label)}.</p>')
    if not lines:
        return ''
    return '<p class="muted small">Team change</p>' + ''.join(lines)

def bio_fields(player):
    # Weight is published only as a plausible number of pounds. A school name is not shown as weight.
    clean = {}
    for key in ('position','height','jersey_number','college','weight'):
        text = str(player.get(key) or '').strip()
        if not text or len(text) > 150:
            continue
        if key == 'weight' and not wnba_sync.plausible_pounds(text):
            continue
        if key == 'height' and not re.search(r'\d',text):
            continue
        if key == 'jersey_number' and not re.fullmatch(r'\d{1,2}',text):
            continue
        if key == 'college' and (not re.search(r'[A-Za-z]',text) or re.fullmatch(r'\d+\s*(?:lbs?|kg)?',text,re.I)):
            continue
        clean[key] = text
    return clean

def pacific_day(raw):
    """Calendar day in Pacific time for a stored timestamp. None when the value is not a date."""
    try:
        date = dt.datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
    except (ValueError, TypeError):
        return None
    if date.tzinfo is None:
        date = date.replace(tzinfo=dt.timezone.utc)
    return date.astimezone(ZoneInfo('America/Los_Angeles')).date()

def long_date(day):
    if day is None:
        return ''
    return f'{day.strftime("%B")} {day.day}, {day.year}'

def stats_day(profile):
    """Last day the player's numbers changed. Falls back to the last check already stored in the file."""
    if not isinstance(profile, dict):
        return None
    return pacific_day(profile.get('stats_updated_at') or profile.get('checked_at'))

def plain_average(n, games):
    """One-decimal counting average from the integer total and games played."""
    return per_game.shown_average(n, games)


_COUNTING_COLUMNS = frozenset({'min', 'pts', 'reb', 'ast', 'stl', 'blk', 'turnover'})


def _season_cell(row, key: str) -> str:
    """Table cell. Counting averages use the recovered total. Percentages stay stored."""
    if key in _COUNTING_COLUMNS:
        return row_average(row, key)
    return value(row.get(key), key == 'games_played')

def plain_games(n):
    if isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n):
        return None
    return str(int(n)) if int(n) == n else f'{n:.1f}'

def season_sentence(row):
    """One sentence from a single season line. Missing numbers are left out, never filled in."""
    if not isinstance(row, dict):
        return ''
    year = row.get('season')
    if isinstance(year, bool) or not isinstance(year, int):
        return ''
    label = 'playoffs' if row.get('season_type') == 3 else 'season'
    bits = []
    for key, word in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
        num = plain_average(row.get(key), row.get('games_played'))
        if num is not None:
            bits.append(f'{num} {word}')
    games = plain_games(row.get('games_played'))
    if bits:
        listed = bits[0] if len(bits) == 1 else ', '.join(bits[:-1]) + ' and ' + bits[-1]
        sentence = f'In the {year} {label} she averaged {listed}'
        if games is not None:
            noun = 'game' if games == '1' else 'games'
            sentence += f' in {games} {noun}'
        return sentence + '.'
    if games is not None:
        noun = 'game' if games == '1' else 'games'
        return f'In the {year} {label} she played {games} {noun}.'
    return ''

def answer_summary(profile, career=True, root=None):
    """One or two plain sentences under the player name. Only facts present on the profile."""
    p = profile.get('player') or {}
    name = (str(p.get('first_name') or '') + ' ' + str(p.get('last_name') or '')).strip()
    fields = bio_fields(p)
    active = profile.get('active_in_provider_feed') is True
    team = profile.get('current_team') if active and isinstance(profile.get('current_team'), dict) else None
    team_name = team_names.public_name(((team or {}).get('full_name') or (team or {}).get('name') or '').strip())
    pos = POSITION_WORDS.get(fields.get('position') or '', '')
    if name and active and pos and team_name:
        lead = f'{name} is a {pos} for the {team_name}.'
    elif name and active and team_name:
        lead = f'{name} plays for the {team_name}.'
    elif name and active and pos:
        lead = f'{name} is a {pos}.'
    elif name and not active:
        if career:
            import career_summary
            # Without the site root, career extras never load and the curated
            # Olympic or draft line is replaced by a generic stat sentence.
            return career_summary.hero_plain(profile, root)
        lead = (
            f'{name} is a {pos} and is not on a current roster.'
            if pos else f'{name} is not on a current roster.'
        )
    elif name:
        lead = f'{name} plays in the WNBA.'
    else:
        lead = ''
    stats = season_sentence(headline(profile)) or combined_season_sentence(profile)
    return ' '.join(part for part in (lead, stats) if part)

def headline(profile):
    """One stored season line. Split team stints stay separate in the table.

    The hero uses hero_line for a combined counting line. This function does
    not invent a table row, and it does not average shooting percentages.
    """
    rows = profile.get('season_stats',[])
    for kind in (2,3):
        selected = [r for r in rows if r['season_type']==kind]
        if not selected:
            continue
        year = max(r['season'] for r in selected)
        latest = [r for r in selected if r['season']==year]
        if len(latest)==1:
            return latest[0]
        aggregate=[r for r in latest if not (r.get('team') or {}).get('id')]
        if len(aggregate)==1:
            return aggregate[0]
        return None
    return None


def _latest_rows(profile):
    """Team lines for the newest season of the first competition that has any."""
    rows = [row for row in profile.get('season_stats') or [] if isinstance(row, dict)]
    for kind in (2, 3):
        selected = [row for row in rows if row.get('season_type') == kind]
        if not selected:
            continue
        year = max(row['season'] for row in selected)
        latest = [row for row in selected if row.get('season') == year]
        return latest
    return []


def _counting_shown(rows, key: str):
    """One-decimal average from summed counting totals. None if any total is missing."""
    total = 0
    games = 0
    for row in rows:
        played = row.get('games_played')
        part = per_game.counting_total(row.get(key), played)
        if part is None:
            return None
        if isinstance(played, bool) or not isinstance(played, (int, float)):
            return None
        games += int(played)
        total += part
    if games <= 0:
        return None
    shown = (Decimal(total) / Decimal(games)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
    return games, f'{shown:.1f}'


def _stint_label(rows) -> str:
    names = []
    for row in rows:
        name = tname(row.get('team'))
        if name and name != 'Team not listed' and name not in names:
            names.append(name)
    if len(rows) > 1 and len(names) <= 1:
        return f'{len(rows)} teams'
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f'{names[0]} and {names[1]}'
    if names:
        return ', '.join(names[:-1]) + ' and ' + names[-1]
    return f'{len(rows)} teams'


def hero_line(profile):
    """Hero numbers for the latest season.

    combined: points, rebounds and assists from summed counting totals.
    Percentages are left off. They are not averaged.
    stints: games played with each team when a counting total cannot be recovered.
    empty: no season line at all. That is not the split-team case.
    single: the one stored line.
    """
    latest = _latest_rows(profile)
    if not latest:
        return {'kind': 'empty'}
    year = latest[0].get('season')
    kind = latest[0].get('season_type')
    competition = 'playoffs' if kind == 3 else 'regular season'
    if len(latest) == 1:
        return {'kind': 'single', 'row': latest[0], 'year': year, 'competition': competition}
    shown = {}
    games = None
    for key in ('pts', 'reb', 'ast'):
        recovered = _counting_shown(latest, key)
        if recovered is None:
            bits = []
            for row in latest:
                played = plain_games(row.get('games_played'))
                label = tname(row.get('team'))
                bits.append(f'{label}, {played} GP' if played else label)
            return {
                'kind': 'stints',
                'year': year,
                'competition': competition,
                'bits': bits,
            }
        games, shown[key] = recovered
    return {
        'kind': 'combined',
        'year': year,
        'competition': competition,
        'games': games,
        'pts': shown['pts'],
        'reb': shown['reb'],
        'ast': shown['ast'],
        'teams': _stint_label(latest),
    }


def hero_note(profile) -> str:
    line = hero_line(profile)
    kind = line['kind']
    if kind == 'empty':
        return 'No season records on this page yet'
    if kind == 'single':
        row = line['row']
        competition = 'regular season' if row.get('season_type') == 2 else 'playoffs'
        return f'{row["season"]} · {competition}'
    if kind == 'stints':
        return f'{line["year"]} · {line["competition"]}'
    return f'{line["year"]} · {line["competition"]} · {line["teams"]}'


def hero_context(profile) -> str:
    line = hero_line(profile)
    if line['kind'] == 'empty':
        return 'A missing line is not shown as zero.'
    if line['kind'] == 'stints':
        return '. '.join(line['bits']) + '.'
    if line['kind'] == 'combined':
        return 'Combined from team totals. Shooting percentages are not averaged.'
    return 'Per-game averages'


def hero_metrics_html(profile) -> str:
    line = hero_line(profile)
    if line['kind'] == 'single':
        row = line['row']
        cells = ''.join(
            f'<div class="metric"><strong>{row_average(row, key)}</strong><span>{label}<small>PER GAME</small></span></div>'
            for key, label in (('pts', 'POINTS'), ('ast', 'ASSISTS'), ('reb', 'REBOUNDS'))
        )
    elif line['kind'] == 'combined':
        cells = ''.join(
            f'<div class="metric"><strong>{esc(line[key])}</strong><span>{label}<small>PER GAME</small></span></div>'
            for key, label in (('pts', 'POINTS'), ('ast', 'ASSISTS'), ('reb', 'REBOUNDS'))
        )
    else:
        cells = ''
    return (
        f'<div class="hero-stats">{cells}'
        f'<div class="stat-context"><b>{esc(hero_note(profile))}</b><span>{esc(hero_context(profile))}</span></div></div>'
    )


def combined_season_sentence(profile) -> str:
    """Plain sentence for a combined latest season. Empty unless the totals add up."""
    line = hero_line(profile)
    if line['kind'] != 'combined':
        return ''
    label = 'playoffs' if line['competition'] == 'playoffs' else 'season'
    teams = line['teams']
    if str(teams).endswith('teams'):
        where = f'across {teams}'
    else:
        where = 'with the ' + str(teams).replace(' and ', ' and the ')
    return (
        f'In the {line["year"]} {label} she averaged {line["pts"]} points, '
        f'{line["reb"]} rebounds and {line["ast"]} assists in {line["games"]} games {where}.'
    )

def validate(profile, slug):
    if not SLUG.fullmatch(slug) or profile.get('slug')!=slug:
        raise BuildError('Invalid or mismatched player slug.')
    p=profile.get('player',{})
    if isinstance(p.get('id'),bool) or not isinstance(p.get('id'),int) or p['id'] <= 0 or not (p.get('first_name') or p.get('last_name')):
        raise BuildError('Missing player identity.')
    seen=set()
    for row in profile.get('season_stats',[]):
        if row.get('player_id')!=p['id'] or row.get('season_type') not in (2,3) or row.get('season',0)<2008:
            raise BuildError('Invalid player, season, or competition in profile.')
        key=(row['season'],row['season_type'],(row.get('team') or {}).get('id'))
        if key in seen:
            raise BuildError('Duplicate season/team row.')
        seen.add(key)
    for game in profile.get('recent_completed_games',[]):
        if game.get('player_id')!=p['id']:
            raise BuildError('Game record belongs to a different player.')
    require_plausible_weight(profile)


def require_plausible_weight(profile) -> None:
    """Stop the build when a stored weight is present and is not a number of pounds."""
    player = profile.get('player') if isinstance(profile.get('player'), dict) else {}
    weight = player.get('weight')
    if wnba_sync.plausible_pounds(weight):
        return
    slug = profile.get('slug') or 'player'
    raise BuildError(f'{slug} weight is not a plausible number of pounds.')

def header(route='/', menu=None):
    if menu is None:
        menu = site_nav.build_menu(Path(__file__).resolve().parents[1])
    return site_nav.render_header(menu, route)

def footer(include_standings=True):
    html_text = site_nav.footer_html(include_standings)
    if links.TIKTOK_URL not in html_text or 'Follow us' not in html_text:
        raise BuildError('Shared footer is missing the TikTok profile.')
    return html_text

def has_standings(root):
    return root is None or (Path(root)/'standings'/'index.html').is_file()

def document(title, description, route, body, structured=None, include_standings=True, menu=None, robots='index,follow,max-image-preview:large'):
    canonical=BASE+route
    schema=json.dumps(structured or {},ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">\n{GA4_TAG}\n{ADSENSE_TAG}\n<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><meta name="description" content="{esc(description)}"><meta name="robots" content="{esc(robots)}"><link rel="canonical" href="{canonical}"><link rel="icon" href="/favicon.svg"><meta property="og:type" content="website"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:url" content="{canonical}"><meta property="og:site_name" content="Full Court Buckets"><meta name="theme-color" content="#ffffff"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800;900&amp;family=Inter:wght@400;500;600;700;800&amp;display=swap" rel="stylesheet"><link rel="stylesheet" href="/wnba/assets/players.css"><link rel="stylesheet" href="/assets/site-nav.css"><script type="application/ld+json">{schema}</script><script src="/assets/site-nav.js" defer></script><script src="/wnba/assets/players.js" defer></script></head><body><a class="skip" href="#content">Skip to content</a>{header(route, menu)}<main id="content" class="wrap">{body}</main>{footer(include_standings)}</body></html>'''

def stats_table(profile, kind, highlight_year=None):
    rows=sorted([r for r in profile.get('season_stats',[]) if r['season_type']==kind],key=lambda r:-r['season'])
    if not rows:
        return ''
    label='Regular season' if kind==2 else 'Playoffs'
    cells=[]
    for r in rows:
        cols=''.join(f'<td>{_season_cell(r, key)}</td>' for key,_ in COLUMNS)
        mark = kind == 2 and highlight_year is not None and r.get('season') == highlight_year
        klass = ' class="rookie-year"' if mark else ''
        cells.append(f'<tr{klass} data-season="{r["season"]}"><th scope="row">{r["season"]}</th><td class="team-cell">{esc(tname(r.get("team")))}</td>{cols}</tr>')
    heads=''.join(f'<th scope="col"><abbr title="{esc({"GP":"Games played","MIN":"Minutes per game","PTS":"Points per game","REB":"Rebounds per game","AST":"Assists per game","STL":"Steals per game","BLK":"Blocks per game","TO":"Turnovers per game","FG%":"Field goal percentage","3P%":"Three-point percentage","FT%":"Free throw percentage"}[text])}">{text}</abbr></th>' for _,text in COLUMNS)
    return f'<div class="competition" data-competition="{kind}"><h3>{label}</h3><div class="table-scroll" role="region" aria-label="{label} season statistics" tabindex="0"><table><caption>{label}: per-game averages, except games played and shooting percentages.</caption><thead><tr><th scope="col">YEAR</th><th scope="col">TEAM</th>{heads}</tr></thead><tbody>{"".join(cells)}</tbody></table></div></div>'

def latest_completed_game(profile):
    """Newest completed game on the page, regular season or playoffs."""
    games = [game for game in profile.get('recent_completed_games') or [] if isinstance(game, dict)]
    if not games:
        return None
    return max(games, key=lambda game: str(game.get('date') or ''))


def game_display(game):
    """The same date, opponent, result, and counting stats the game table prints."""
    tid = (game.get('team') or {}).get('id')
    home = (game.get('home_team') or {}).get('id')
    away = (game.get('visitor_team') or {}).get('id')
    if tid not in (home, away) or tid is None:
        opponent = 'Opponent not listed'
        outcome = '-'
    else:
        at_home = tid == home
        opponent = ('vs. ' if at_home else '@ ') + tname(game.get('visitor_team' if at_home else 'home_team'))
        ours, theirs = (game.get('home_score'), game.get('away_score')) if at_home else (game.get('away_score'), game.get('home_score'))
        outcome = (('W' if ours > theirs else 'L' if ours < theirs else 'T') + f' {ours}-{theirs}') if isinstance(ours, (int, float)) and isinstance(theirs, (int, float)) else '-'
    kind = 'Playoffs' if game.get('postseason') is True else 'Regular' if game.get('postseason') is False else 'Not listed'
    return {
        'date': timestamp(game.get('date'), True),
        'opponent': opponent,
        'kind': kind,
        'outcome': outcome,
        'pts': value(game.get('pts'), True),
        'reb': value(game.get('reb'), True),
        'ast': value(game.get('ast'), True),
    }


def career_high_note(slug: str) -> str:
    """Recap link under the game log. Empty unless our logs and an FCB recap agree."""
    import career_high_recap
    return career_high_recap.note_html(slug)


def game_table(profile, include_note=True):
    games=profile.get('recent_completed_games',[])
    if not games:
        return ''
    rows=[]
    for g in sorted(games,key=lambda r:str(r.get('date','')),reverse=True):
        shown = game_display(g)
        nums=''.join(f'<td>{value(g.get(k),True)}</td>' for k in ('pts','reb','ast','stl','blk','turnover'))
        rows.append(f'<tr><th scope="row">{esc(shown["date"])}</th><td class="team-cell">{esc(shown["opponent"])}</td><td>{shown["kind"]}</td><td>{shown["outcome"]}</td><td>{esc(g.get("minutes") or "Not listed")}</td>{nums}</tr>')
    note = f'<p class="muted small">Recent games: {esc(profile.get("game_log_window_start"))} onward. Dates shown in Pacific time. This is not a complete career game log.</p>' if include_note else ''
    return f'''<section id="games" class="section"><p class="eyebrow">Completed games</p><h2>Recent game log</h2>{note}<div class="table-scroll" role="region" tabindex="0" aria-label="Recent completed game statistics"><table><caption>Regular-season and playoff games are labeled separately.</caption><thead><tr><th scope="col">DATE</th><th scope="col">OPPONENT</th><th scope="col">TYPE</th><th scope="col">RESULT</th><th scope="col">MIN</th><th scope="col">PTS</th><th scope="col">REB</th><th scope="col">AST</th><th scope="col">STL</th><th scope="col">BLK</th><th scope="col">TO</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>'''


def player_name(profile) -> str:
    p = profile.get('player') or {}
    return (str(p.get('first_name') or '') + ' ' + str(p.get('last_name') or '')).strip()


def faq_stat_kind(question: str) -> str:
    """Season averages, games played, and last-game answers are rebuilt from page data."""
    text = str(question or '').casefold()
    if 'college' in text:
        return ''
    if 'last game' in text:
        return 'last_game'
    if 'rookie year' in text:
        return 'rookie'
    if 'three-point percentage' in text or '3-point percentage' in text:
        return 'three_point'
    if 'how many years' in text and 'wnba' in text:
        return 'years'
    if text.startswith('which teams') or 'teams has' in text:
        return 'teams'
    if 'fiba' in text:
        return 'fiba'
    if 'points per game' in text or 'tracked game' in text or re.search(r'\bstats\b', text):
        return 'season'
    return ''


def regular_season_years(profile) -> list[int]:
    years = set()
    for row in profile.get('season_stats') or []:
        if not isinstance(row, dict) or row.get('season_type') != 2:
            continue
        year = row.get('season')
        if isinstance(year, bool) or not isinstance(year, int):
            continue
        years.add(year)
    return sorted(years)


def years_are_continuous(years) -> bool:
    """True when every year from the first to the last is present."""
    ordered = sorted({year for year in years if isinstance(year, int) and not isinstance(year, bool)})
    if len(ordered) <= 1:
        return True
    return ordered == list(range(ordered[0], ordered[-1] + 1))


def format_season_years(years, *, prose: bool = False) -> str:
    """Years on record. A range is used only when the years are continuous.

    A gap is written out (2010, 2015, 2016). A continuous run is 2018 to 2026
    in a sentence and 2018–2026 on a label.
    """
    ordered = sorted({year for year in years if isinstance(year, int) and not isinstance(year, bool)})
    if not ordered:
        return ''
    if len(ordered) == 1:
        return str(ordered[0])
    if years_are_continuous(ordered):
        if prose:
            return f'{ordered[0]} to {ordered[-1]}'
        return f'{ordered[0]}\u2013{ordered[-1]}'
    return ', '.join(str(year) for year in ordered)


_ALL_STAR_SLUGS = frozenset({'west', 'east'})


def verified_pre2008_career(profile, root=None):
    """Regular-season years and team names when a checked career started before 2008.

    Season rows in this project start in 2008. The cross-check keeps earlier
    seasons, so a count taken only from the page would be short. Returns None
    when the player debuted in 2008 or later, or when that earlier career was
    not checked.
    """
    if root is None or not isinstance(profile, dict):
        return None
    player = profile.get('player') if isinstance(profile.get('player'), dict) else {}
    player_id = player.get('id')
    if isinstance(player_id, bool) or not isinstance(player_id, int):
        return None
    key = str(Path(root).resolve())
    if key not in _SEASON_TABLES:
        _SEASON_TABLES[key] = season_teams.load_table(Path(root))
    table = _SEASON_TABLES[key]
    players = table.get('players') if isinstance(table.get('players'), dict) else {}
    entry = players.get(str(player_id))
    if not isinstance(entry, dict) or entry.get('status') != 'ok':
        return None
    years = set()
    teams = []
    for stint in entry.get('stints') or []:
        if not isinstance(stint, dict) or stint.get('season_type') != 2:
            continue
        year = stint.get('season')
        if isinstance(year, bool) or not isinstance(year, int):
            continue
        slug = stint.get('team_slug')
        if slug in _ALL_STAR_SLUGS:
            continue
        years.add(year)
        team = season_teams.team_for_slug(slug, table) if slug else None
        label = tname(team) if team else ''
        if label and label != 'Team not listed' and label not in teams:
            teams.append(label)
    ordered = sorted(years)
    if not ordered or ordered[0] >= 2008:
        return None
    return ordered, teams


def _sat_out_sentence(gaps: list[int]) -> str:
    if not gaps:
        return ''
    if len(gaps) == 1:
        return f' She sat out the {gaps[0]} season.'
    return f' She sat out the {_listed([str(year) for year in gaps])} seasons.'


def years_faq_answer(profile, name: str, root=None) -> str:
    """WNBA season count. Players who debuted before 2008 use the checked full span.

    A range is used only when those seasons are continuous. A gap lists the years
    that were actually played, or names the seasons that were sat out.
    """
    checked = verified_pre2008_career(profile, root)
    if checked:
        years, teams = checked
        count = len(years)
        noun = 'WNBA season' if count == 1 else 'WNBA seasons'
        gaps = [year for year in range(years[0], years[-1] + 1) if year not in set(years)]
        team_bit = f', all with the {teams[0]}' if len(teams) == 1 else ''
        return (
            f'{name} played {count} {noun}{team_bit}, from {years[0]} to {years[-1]}.'
            f'{_sat_out_sentence(gaps)}'
        )
    years = regular_season_years(profile)
    if not years:
        return ''
    count = len(years)
    noun = 'regular season' if count == 1 else 'regular seasons'
    verb = 'played' if not on_current_roster(profile) else 'has'
    if count > 4 and years_are_continuous(years):
        return f'{name} {verb} {count} {noun}, from {years[0]} to {years[-1]}.'
    return f'{name} {verb} {count} {noun}: {_listed([str(year) for year in years])}.'


def three_point_faq_answer(profile, name: str) -> str:
    """The same 3P% the season table prints for the headline row."""
    row = headline(profile)
    if not row:
        return ''
    pct = value(row.get('fg3_pct'))
    year = row.get('season')
    if pct == '-' or not year:
        return ''
    competition = 'regular season' if row.get('season_type') == 2 else 'playoffs'
    return f"In the {year} {competition}, {name}'s three-point percentage is {pct}."


def rookie_faq_answer(profile, name: str) -> str:
    """First regular-season year after coverage starts, so a pre-2008 career is not guessed."""
    years = regular_season_years(profile)
    if not years:
        return ''
    first = years[0]
    coverage = profile.get('coverage_start')
    if not isinstance(coverage, int) or isinstance(coverage, bool):
        coverage = 2008
    if first <= coverage:
        return ''
    rows = [
        row for row in profile.get('season_stats') or []
        if isinstance(row, dict) and row.get('season') == first and row.get('season_type') == 2
    ]
    games = plain_games(rows[0].get('games_played')) if len(rows) == 1 else None
    sentence = f'The first regular-season row for {name} is {first}.'
    if games:
        sentence += f' She played {games} games in that row.'
    return sentence


def _team_list(names: list[str]) -> str:
    """'the Fever, Lynx and Storm': one 'the', and no Oxford comma."""
    if not names:
        return ''
    if len(names) == 1:
        return f'the {names[0]}'
    if len(names) == 2:
        return f'the {names[0]} and {names[1]}'
    return 'the ' + ', '.join(names[:-1]) + ' and ' + names[-1]


def _club_parts(label: str) -> list[str]:
    """Clubs inside one season label, in the order they were joined.

    A season that adds two stints is stored as "Sun and Tempo". Treating that
    whole string as one club, then joining it with "and", reads
    "the Sun and Sun and Tempo".
    """
    text = str(label or '').strip()
    if not text or text == 'Team not listed':
        return []
    if ', and ' in text:
        head, last = text.rsplit(', and ', 1)
        parts = [part.strip() for part in head.split(', ')] + [last.strip()]
    elif ' and ' in text:
        parts = [part.strip() for part in text.split(' and ')]
    else:
        parts = [text]
    return [part for part in parts if part]


def teams_faq_answer(profile, name: str) -> str:
    """Teams in first-appearance order. Never mention the stats table."""
    names = []
    rows = [row for row in profile.get('season_stats') or [] if isinstance(row, dict) and row.get('season_type') == 2]
    for row in sorted(rows, key=lambda item: item.get('season') or 0):
        for team in _club_parts(tname(row.get('team'))):
            if team not in names:
                names.append(team)
    if not names:
        return ''
    sentence = f'{name} has played for {_team_list(names)}.'
    current = profile.get('current_team')
    if profile.get('active_in_provider_feed') is True and isinstance(current, dict):
        current_name = tname(current)
        if current_name and current_name != 'Team not listed' and current_name not in names:
            sentence += f' Her current team is the {current_name}.'
    return sentence


def fiba_faq_answer(profile, name: str, root: Path) -> str:
    """Link the FIBA story only when that story names this player."""
    path = Path(root) / 'news' / 'fiba-womens-basketball-world-cup-2026' / 'index.html'
    if not path.is_file():
        return ''
    last = name.split()[-1] if name else ''
    if not last or last not in path.read_text(encoding='utf-8'):
        return ''
    return (
        f'Full Court Buckets covers {name} in '
        '<a href="/news/fiba-womens-basketball-world-cup-2026/">Team USA at the 2026 Women\'s World Cup</a>.'
    )


_FAQ_ANCHOR = re.compile(r'<a href="(/[^"]+)">([^<]+)</a>')


def faq_answer_html(answer: str) -> str:
    """Escape answer text. Keep same-tab links that the builder inserted."""
    if '<a href="' not in answer:
        return esc(answer)
    parts = []
    pos = 0
    for match in _FAQ_ANCHOR.finditer(answer):
        parts.append(esc(answer[pos:match.start()]))
        parts.append(f'<a href="{esc(match.group(1))}">{esc(match.group(2))}</a>')
        pos = match.end()
    parts.append(esc(answer[pos:]))
    return ''.join(parts)


def _year_list(years) -> str:
    bits = [str(year) for year in years]
    if len(bits) == 1:
        return bits[0]
    if len(bits) == 2:
        return f'{bits[0]} and {bits[1]}'
    return ', '.join(bits[:-1]) + ', and ' + bits[-1]


def _listed(bits: list[str]) -> str:
    if not bits:
        return ''
    if len(bits) == 1:
        return bits[0]
    if len(bits) == 2:
        return f'{bits[0]} and {bits[1]}'
    return ', '.join(bits[:-1]) + ', and ' + bits[-1]


def season_faq_answer(profile, name: str) -> str:
    """Season averages and games played from the same row as the hero and the stats table."""
    row = headline(profile)
    if row:
        bits = []
        for key, word in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
            num = row_average(row, key)
            if num != '-':
                bits.append(f'{num} {word}')
        games = value(row.get('games_played'), True)
        year = row.get('season')
        competition = 'regular season' if row.get('season_type') == 2 else 'playoffs'
        team = tname(row.get('team'))
        noun = 'game' if games == '1' else 'games'
        team_bit = f' for the {team}' if team and team != 'Team not listed' else ''
        if bits and games != '-':
            return f'In the {year} {competition}, {name} averaged {_listed(bits)} in {games} {noun}{team_bit}.'
        if games != '-':
            return f'In the {year} {competition}, {name} played {games} {noun}{team_bit}.'
    games = [game for game in profile.get('recent_completed_games') or [] if isinstance(game, dict)]
    if not profile.get('season_stats') and games:
        return tracked_games_answer(name, games, profile)
    if profile.get('season_stats'):
        return f"{name}'s latest season is listed by team, not as one combined average."
    return 'Season averages are not listed yet.'


def tracked_games_answer(name: str, games: list, profile) -> str:
    """Averages of the games in the log. One game stays singular."""
    count = len(games)
    noun = 'game' if count == 1 else 'games'

    def mean(key):
        nums = []
        for game in games:
            num = game.get(key)
            if isinstance(num, bool) or not isinstance(num, (int, float)) or not math.isfinite(num):
                return None
            nums.append(float(num))
        if not nums:
            return None
        return per_game.shown_mean(nums)

    bits = []
    for key, word in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
        num = mean(key)
        if num is not None:
            bits.append(f'{num} {word}')
    team = tname(profile.get('current_team') if isinstance(profile.get('current_team'), dict) else None)
    team_bit = f' for the {team}' if team and team != 'Team not listed' else ''
    if not bits:
        return f'In her most recent {count} tracked {noun}, a points average is not listed{team_bit}.'
    return f'In her most recent {count} tracked {noun}, {name} averaged {_listed(bits)}{team_bit}.'


def last_game_answer(profile, name: str) -> str:
    """Last completed game, including playoffs, using the game table's date and numbers."""
    game = latest_completed_game(profile)
    if not game:
        return 'A completed game is not listed yet.'
    shown = game_display(game)
    bits = []
    for key, word in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
        if shown[key] not in ('', '-'):
            bits.append(f'{shown[key]} {word}')
    played = f'{name} had {_listed(bits)}' if bits else f'{name} played'
    kind = f', {shown["kind"]}' if shown['kind'] not in ('', 'Not listed') else ''
    result = f' in a {shown["outcome"]}' if shown['outcome'] not in ('', '-') else ''
    return f'In her most recent completed game ({shown["date"]}, {shown["opponent"]}{kind}), {played}{result}.'


def _faq_quote(answer: str) -> str:
    """Short page quote so a needs-fix issue can name both texts."""
    text = re.sub(r'\s+', ' ', '' if answer is None else str(answer)).strip()
    if len(text) > 180:
        return text[:177].rstrip() + '...'
    return text


def _faq_conflict(slug: str, detail: str, answer: str) -> str:
    return f'{slug} FAQ does not match the stats table: {detail}; page says "{_faq_quote(answer)}".'


def faq_table_mismatches(profile, pairs) -> list[str]:
    """Season, games-played, and last-game answers that disagree with the tables."""
    slug = profile.get('slug') or 'player'
    row = headline(profile)
    game = latest_completed_game(profile)
    shown = game_display(game) if game else None
    logged = [item for item in profile.get('recent_completed_games') or [] if isinstance(item, dict)]
    problems = []
    for question, answer in pairs:
        kind = faq_stat_kind(question)
        if kind == 'season' and row:
            for key, word in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
                num = row_average(row, key)
                if num != '-' and f'{num} {word}' not in answer:
                    problems.append(_faq_conflict(slug, f'table says {num} {word}', answer))
            games = value(row.get('games_played'), True)
            if games != '-' and f'in {games} game' not in answer and f'played {games} game' not in answer:
                problems.append(_faq_conflict(slug, f'table says {games} games played', answer))
            year = row.get('season')
            if year and str(year) not in answer:
                problems.append(_faq_conflict(slug, f'table says season {year}', answer))
        elif kind == 'season' and not profile.get('season_stats') and logged:
            noun = 'game' if len(logged) == 1 else 'games'
            if f'{len(logged)} tracked {noun}' not in answer:
                problems.append(_faq_conflict(slug, f'game log says {len(logged)} tracked {noun}', answer))
            if len(logged) == 1 and f'{len(logged)} tracked games' in answer:
                problems.append(_faq_conflict(slug, 'game log says 1 tracked game', answer))
            for key, word in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
                nums = []
                for item in logged:
                    num = item.get(key)
                    if isinstance(num, bool) or not isinstance(num, (int, float)) or not math.isfinite(num):
                        nums = []
                        break
                    nums.append(float(num))
                if not nums:
                    continue
                shown_avg = per_game.shown_mean(nums)
                if f'{shown_avg} {word}' not in answer:
                    problems.append(_faq_conflict(slug, f'game log says {shown_avg} {word}', answer))
        elif kind == 'season' and not row:
            if re.search(r'\d+\.\d+\s+points', answer):
                problems.append(_faq_conflict(slug, 'table does not show one season average', answer))
        elif kind == 'last_game' and shown:
            if shown['date'] not in ('', 'Not listed') and shown['date'] not in answer:
                problems.append(_faq_conflict(slug, f'game table says {shown["date"]}', answer))
            for key, word in (('pts', 'points'), ('reb', 'rebounds'), ('ast', 'assists')):
                num = shown[key]
                if num not in ('', '-') and f'{num} {word}' not in answer:
                    problems.append(_faq_conflict(slug, f'game table says {num} {word}', answer))
        elif kind == 'last_game':
            if re.search(r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b', answer):
                problems.append(_faq_conflict(slug, 'game table has no last-game date', answer))
        elif kind == 'three_point' and row:
            pct = value(row.get('fg3_pct'))
            if pct != '-' and pct not in answer:
                problems.append(_faq_conflict(slug, f'table says {pct} three-point percentage', answer))
            year = row.get('season')
            if year and str(year) not in answer:
                problems.append(_faq_conflict(slug, f'table says season {year}', answer))
    return problems


def assert_faq_matches_tables(profile, pairs) -> None:
    """Raise when a season, games-played, or last-game FAQ disagrees with the tables.

    The message names the table value and the page text. A single page's failure
    does not stop the site build; heal_stat_text keeps that page and files an issue.
    """
    problems = faq_table_mismatches(profile, pairs)
    if problems:
        raise BuildError('\n'.join(problems))


def curated_faq_pairs(profile, root: Path):
    """Load rewritten Q&As from data/wnba/faq/{slug}.json. A missing file means no FAQ."""
    slug = profile.get('slug') or ''
    path = Path(root) / 'data' / 'wnba' / 'faq' / f'{slug}.json'
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildError(f'Unreadable curated FAQ for {slug}.') from exc
    if not isinstance(data, dict):
        raise BuildError(f'Curated FAQ for {slug} must be a JSON object.')
    file_slug = data.get('slug')
    if file_slug not in (None, '') and file_slug != slug:
        raise BuildError(f'Curated FAQ slug does not match {slug}.')
    items = data.get('items') or []
    if not isinstance(items, list):
        raise BuildError(f'Curated FAQ items for {slug} must be a list.')
    pairs = []
    for item in items:
        if not isinstance(item, dict):
            raise BuildError(f'Invalid curated FAQ item for {slug}.')
        question = item.get('question')
        answer = item.get('answer')
        if not isinstance(question, str) or not question.strip() or not isinstance(answer, str) or not answer.strip():
            raise BuildError(f'Curated FAQ item for {slug} is missing a question or answer.')
        pairs.append((question.strip(), answer.strip()))
    return pairs

def on_current_roster(profile) -> bool:
    """True only for a player listed on a current roster. Inactive players use the short record."""
    return isinstance(profile, dict) and profile.get('active_in_provider_feed') is True


_SEASON_TABLES = {}


def expand_team_label(name: str) -> set[str]:
    """Split a combined club label into the clubs it names."""
    text = str(name or '').strip()
    if not text:
        return set()
    if ', and ' in text:
        head, last = text.rsplit(', and ', 1)
        parts = [part.strip() for part in head.split(', ')] + [last.strip()]
        return {part for part in parts if part}
    if ' and ' in text:
        left, right = text.split(' and ', 1)
        return {left.strip(), right.strip()}
    return {text}


def _public_team_name(team) -> str:
    if not isinstance(team, dict):
        return ''
    raw = str(team.get('full_name') or team.get('name') or '').strip()
    return team_names.public_name(raw) if raw else ''


def season_cross_check(profile, root=None) -> dict:
    """Regular seasons from 2008 on, compared with the stored team cross-check.

    The cross-check is not copied onto the page. missing lists seasons it has
    and this profile does not. games lists seasons whose games played disagree.
    teams lists seasons whose clubs do not match the cross-check.
    checked is false when this player has no successful cross-check.
    """
    empty = {'missing': [], 'games': [], 'extra': [], 'teams': [], 'checked': False, 'team_years': {}}
    if not isinstance(profile, dict) or root is None:
        return empty
    key = str(Path(root).resolve())
    if key not in _SEASON_TABLES:
        _SEASON_TABLES[key] = season_teams.load_table(Path(root))
    table = _SEASON_TABLES[key]
    player = profile.get('player') if isinstance(profile.get('player'), dict) else {}
    player_id = player.get('id')
    players = table.get('players') if isinstance(table.get('players'), dict) else {}
    entry = players.get(str(player_id))
    if not isinstance(entry, dict) or entry.get('status') != 'ok':
        return empty
    coverage = profile.get('coverage_start')
    if isinstance(coverage, bool) or not isinstance(coverage, int):
        coverage = 2008
    ours = {}
    ours_teams = {}
    for row in profile.get('season_stats') or []:
        if not isinstance(row, dict) or row.get('season_type') != 2:
            continue
        year = row.get('season')
        games = row.get('games_played')
        if isinstance(year, bool) or not isinstance(year, int) or year < coverage:
            continue
        if isinstance(games, bool) or not isinstance(games, int):
            games = 0
        ours[year] = ours.get(year, 0) + games
        for name in expand_team_label(_public_team_name(row.get('team'))):
            ours_teams.setdefault(year, set()).add(name)
    theirs = {}
    theirs_teams = {}
    for item in season_teams.player_stints(table, player_id):
        if item.get('season_type') != 2:
            continue
        year = item.get('season')
        games = item.get('games_played')
        if isinstance(year, bool) or not isinstance(year, int) or year < coverage:
            continue
        if isinstance(games, bool) or not isinstance(games, int):
            continue
        theirs[year] = theirs.get(year, 0) + games
        club = season_teams.team_for_slug(item.get('team_slug'), table)
        for name in expand_team_label(_public_team_name(club)):
            theirs_teams.setdefault(year, set()).add(name)
    team_years = {
        year: sorted(names)
        for year, names in theirs_teams.items()
        if names
    }
    return {
        'missing': sorted(set(theirs) - set(ours)),
        'games': sorted(year for year in set(ours) & set(theirs) if ours[year] != theirs[year]),
        'extra': sorted(set(ours) - set(theirs)),
        'teams': sorted(
            year for year in set(ours_teams) & set(theirs_teams)
            if ours_teams[year] != theirs_teams[year]
        ),
        'checked': True,
        'team_years': team_years,
    }


def player_facts(root, slug: str) -> list[dict]:
    """Hand-checked notes in data/wnba/player-facts.json. Empty when none are stored."""
    if root is None or not slug:
        return []
    path = Path(root) / 'data' / 'wnba' / 'player-facts.json'
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    rows = data.get(slug) if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    clean = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        text = str(row.get('text') or '').strip()
        href = str(row.get('href') or '').strip()
        label = str(row.get('label') or '').strip()
        if text and href and label:
            clean.append({'text': text, 'href': href, 'label': label})
    return clean


def player_facts_html(root, slug: str) -> str:
    """Sourced notes under the overview, which sits below the stats table."""
    rows = player_facts(root, slug)
    if not rows:
        return ''
    items = []
    for row in rows:
        href = row['href']
        external = href.startswith('http://') or href.startswith('https://')
        extra = ' target="_blank" rel="noopener"' if external else ''
        items.append(
            f'<li>{esc(row["text"])} '
            f'<a href="{esc(href)}"{extra}>{esc(row["label"])}</a>.</li>'
        )
    return '<h3>Career notes</h3><ul class="career-notes">' + ''.join(items) + '</ul>'


def stat_notes_html(slug, root=None) -> str:
    """Hand-written record notes kept in data/wnba/stat-notes.json so rebuilds keep them."""
    base = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    try:
        notes = json.loads((base / 'data' / 'wnba' / 'stat-notes.json').read_text(encoding='utf-8')).get(slug) or []
    except (OSError, ValueError, AttributeError):
        return ''
    return ''.join(f'<p class="finals-record">{note}</p>' for note in notes if isinstance(note, str) and note.strip())


_WNBA_PLAYER_URL = re.compile(r'https://www\.wnba\.com/player/\d+/[a-z0-9-]+')
_WNBA_URLS: dict[str, dict[str, str]] = {}


def _stored_wnba_urls(root) -> dict[str, str]:
    """Official league player pages already stored in this repo, keyed by slug."""
    key = str(Path(root).resolve())
    if key in _WNBA_URLS:
        return _WNBA_URLS[key]
    found: dict[str, str] = {}

    def take(slug: str, url: str) -> None:
        slug = (slug or '').strip().strip('/')
        url = _WNBA_PLAYER_URL.search(url or '')
        if not slug or not url:
            return
        clean = re.sub(r'/(?:bio|profile)$', '', url.group(0))
        found.setdefault(slug, clean)

    base = Path(root)
    for folder in (base / 'data' / 'wnba' / 'faq', base / 'data' / 'wnba' / 'career-sources'):
        if not folder.is_dir():
            continue
        for path in folder.glob('*.json'):
            try:
                text = path.read_text(encoding='utf-8')
            except OSError:
                continue
            for match in _WNBA_PLAYER_URL.finditer(text):
                take(path.stem, match.group(0))
    draft = base / 'data' / 'wnba' / 'player-draft.json'
    index_path = base / 'data' / 'wnba' / 'players-index.json'
    if draft.is_file() and index_path.is_file():
        try:
            players = json.loads(draft.read_text(encoding='utf-8')).get('players') or {}
            index = json.loads(index_path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            players, index = {}, {}
        by_name = {}
        for entry in index.get('players') or []:
            name = str(entry.get('name') or '').strip().casefold()
            slug = str(entry.get('slug') or '')
            if name and slug and name not in by_name:
                by_name[name] = slug
        for row in players.values():
            if not isinstance(row, dict):
                continue
            slug = by_name.get(str(row.get('player') or '').strip().casefold())
            if slug and row.get('source'):
                take(slug, str(row.get('source')))
    _WNBA_URLS[key] = found
    return found


def official_career_url(profile, root=None) -> str:
    """League player page when this repo already stored one. Empty otherwise."""
    if root is None or not isinstance(profile, dict):
        return ''
    slug = str(profile.get('slug') or '')
    if not slug:
        return ''
    return _stored_wnba_urls(root).get(slug, '')


def coverage_note_html(profile, root=None) -> str:
    """Say the page starts in 2008 when the checked career started earlier.

    The link is an official WNBA.com player page already stored for this slug.
    The season rows are not labeled a career total.
    """
    if not verified_pre2008_career(profile, root):
        return ''
    href = official_career_url(profile, root)
    link = ''
    if href:
        link = f' <a href="{esc(href)}" target="_blank" rel="noopener">Official career record</a>.'
    return (
        '<p class="muted small coverage-note">FCB season data begins in 2008.'
        f'{link} These rows are not a career total.</p>'
    )


def partial_record_html(profile, root=None) -> str:
    """Say the record is partial when a season or its games played could not be verified.

    The sentence names the years. It does not add games, averages, or a career total.
    """
    check = season_cross_check(profile, root)
    if not check['missing'] and not check['games']:
        return ''
    bits = ['This record is partial.']
    if check['missing']:
        bits.append(f'Verified statistics on this page do not include {_year_list(check["missing"])}.')
    if check['games']:
        bits.append(f'Games played for {_year_list(check["games"])} on this page could not be confirmed.')
    return f'<p class="partial-record">{esc(" ".join(bits))}</p>'


def career_summary_team_conflicts(profile, root, team_years: dict) -> list[str]:
    """Years the career summary would assign to a club the cross-check does not.

    Summary sentences are built from the regular-season spans. A span that names
    the wrong club is the sentence that would say that club for that year.
    """
    if not team_years:
        return []
    import career_summary
    problems = []
    for span in career_summary._spans(career_summary._rows(profile, 2)):
        named = expand_team_label(span.get('team') or '')
        if not named:
            continue
        start, end = span.get('start'), span.get('end')
        if not isinstance(start, int) or not isinstance(end, int):
            continue
        for year in range(start, end + 1):
            expected = set(team_years.get(year) or [])
            if not expected or named == expected or named.issubset(expected):
                continue
            problems.append(f"{year} {span['team']}")
    return problems


def require_flagged_season_gap(profile, page: str, root) -> None:
    """Stop the build when a checked player's seasons, clubs, or games still disagree.

    A matching record must not be labeled partial. Flagging the page does not
    allow the disagreement through. The career summary is blocked when it names
    a club for a year the cross-check does not.
    """
    check = season_cross_check(profile, root)
    if not check['checked']:
        return
    slug = profile.get('slug') or 'player'
    incomplete = bool(check['missing'] or check['games'] or check['extra'] or check['teams'])
    if incomplete:
        raise BuildError(f'{slug} seasons or games do not match the cross-check.')
    conflicts = career_summary_team_conflicts(profile, root, check.get('team_years') or {})
    if conflicts:
        raise BuildError(f'{slug} career summary names the wrong team: {", ".join(conflicts)}.')
    if 'This record is partial.' in page:
        raise BuildError(f'{slug} is flagged partial without a season or games disagreement.')


_NOT_WIDELY_RE = re.compile(r'not widely (?:reported|publicized)', re.I)
_DROP_TOPIC_RE = re.compile(
    r"\b(?:kids?|children|child|nationalit(?:y|ies)|citizenship|salary|salaries|"
    r"contract|net worth|how old|years old|\bage\b|birthday|\bborn\b|"
    r"parents?|\bmom\b|mother|\bdad\b|father|injur(?:y|ed|ies)|"
    r"retire[ds]?|retirement|\bmvp\b|championships?|\brings?\b|"
    r"draft|shoe|endorsement)\b",
    re.I,
)
_RELATIONSHIP_RE = re.compile(
    r"\b(?:dating|married|marriage|husband|wife|boyfriend|girlfriend|fianc\w*|engaged|partner)\b",
    re.I,
)


def normalize_question(question: str, name: str = '') -> str:
    """Question text with the player name and punctuation removed, for duplicate checks."""
    text = html.unescape(str(question or '')).casefold().replace('\u2019', "'")
    name = html.unescape(str(name or '')).casefold().replace('\u2019', "'").strip()
    if name:
        text = re.sub(rf'{re.escape(name)}(?:\'s)?', ' ', text)
        plain = name.replace("'", '')
        if plain and plain != name:
            text = re.sub(rf'{re.escape(plain)}(?:\'s)?', ' ', text)
    parts = [part for part in re.split(r'[^a-z0-9]+', name) if len(part) >= 2]
    for part in sorted(set(parts), key=len, reverse=True):
        text = re.sub(rf'\b{re.escape(part)}\b', ' ', text)
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


# Curated search FAQs replace the shorter related-search block, so each of these
# pages has one bottom section. A'ja Wilson stays on the same path.
SEARCH_FAQ_SLUGS = frozenset({
    'sophie-cunningham', 'caitlin-clark', 'angel-reese', 'paige-bueckers', 'azzi-fudd',
    'brittney-griner', 'cameron-brink', 'kelsey-plum', 'hailey-van-lith', 'lauren-betts',
    'olivia-miles', 'dijonai-carrington', 'kelsey-mitchell', 'lexie-hull', 'napheesa-collier',
    'rickea-jackson', 'sabrina-ionescu', 'aliyah-boston', 'alyssa-thomas', 'breanna-stewart',
    'candace-parker', 'flaujae-johnson', 'natasha-cloud', 'satou-sabally', 'skylar-diggins',
    'sue-bird',
    'becky-hammon', 'chelsea-gray', 'gabby-williams', 'jackie-young', 'liz-cambage',
    'diana-taurasi', 'marina-mabrey', 'sonia-citron', 'chennedy-carter', 'dewanna-bonner',
    'gabriela-jaquez', 'lexie-brown', 'maya-moore', 'raven-johnson', 'allisha-gray',
    'arike-ogunbowale', 'kamilla-cardoso', 'kayla-mcbride', 'kiki-rice', 'nneka-ogwumike',
    'rhyne-howard', 'shakira-austin', 'veronica-burton', 'dearica-hamby', 'jonquel-jones',
    'kahleah-copper', 'jewell-loyd', 'kiki-iriafen', 'nalyssa-smith', 'natasha-howard',
    'natisha-hiedeman', 'rae-burrell', 'alanna-smith', 'awa-fam', 'bridget-carleton',
    'carla-leite', 'chiney-ogwumike', 'dominique-malonga', 'kara-braxton', 'monique-billings',
    'deja-kelly', 'han-xu', 'isabelle-harrison', 'kaitlyn-chen', 'odyssey-sims',
    'aaliyah-nye', 'alysha-clark', 'aneesah-morrow', 'elena-delle-donne', 'emily-engstler',
    'georgia-amoore', 'gianna-kneepkens', 'jacy-sheldon', 'jordin-canada', 'justine-pissott',
    'madina-okot', 'makayla-timpson', 'marine-johannes', 'marta-suarez', 'rori-harmon',
    'sarah-ashlee-barker', 'taniya-latson', 'aaliyah-edwards', 'brittney-sykes', 'chloe-bibby',
    'cotie-mcmahon', 'courtney-vandersloot', 'dana-evans', 'erica-wheeler', 'kara-lawson',
    'kayla-thornton', 'layshia-clarendon', 'li-yueru', 'maddy-westbeld', 'naz-hillmon',
    'nyara-sabally', 'renee-montgomery', 'saniya-rivers', 'tamika-catchings', 'tiffany-hayes',
    'angela-dugalic', 'awak-kuier', 'brianna-turner', 'charlisse-leger-walker', 'grace-vanslooten',
    'myisha-hines-allen', 'olivia-nelson-ododa', 'sydney-colson', 'tina-charles', 'ariel-atkins',
    'brionna-jones', 'cecilia-zandalasini', 'diamond-miller', 'glory-johnson', 'kalani-brown',
    'kiah-stokes', 'maddy-siegrist', 'michaela-onyenwere', 'raegan-beers', 'rebecca-allen',
    'serah-williams', 'tayler-hill', 'tyasha-harris', 'zia-cooke', 'alissa-pili',
    'cheyenne-parker-tyus', 'damiris-dantas', 'jade-melbourne', 'julie-allemand', 'katie-lou-samuelson',
    'kia-nurse', 'leonie-fiebich', 'marta-xargay', 'monique-akoa-makani', 'natasha-mack',
    'penny-taylor', 'rachel-banham', 'saylor-poffenbarger', 'stefanie-dolson', 'swin-cash',
    'te-hina-paopao', 'aerial-powers', 'aziaha-james', 'betnijah-laney-hamilton', 'chamique-holdsclaw',
    'chance-gray', 'ezi-magbegor', 'haley-jones', 'jovana-nogic', 'kaila-charles',
    'kierstan-bell', 'lexi-held', 'lucy-olsen', 'mai-yamamoto', 'mercedes-russell',
    'monica-wright', 'sami-whitcomb', 'temi-fagbenle', 'tiffany-mitchell', 'anneli-maley',
    'azura-stevens', 'dorka-juhasz', 'holly-winterburn', 'karlie-samuelson', 'leila-lacan',
    'lindsay-whalen', 'maria-conde', 'maya-caldwell', 'shatori-walker-kimbrough', 'shay-ciezki',
    'stephanie-talbot', 'sylvia-fowles', 'tea-cooper', 'tina-thompson', 'aari-mcdonald',
    'angel-mccoughtry', 'ashlon-jackson', 'cassandre-prosper', 'cheryl-ford', 'kathryn-westbeld',
    'kennedy-burke', 'lauren-jackson', 'mackenzie-holmes', 'miela-sowah', 'noelle-quinn',
    'seimone-augustus', 'sug-sutton', 'teonni-key', 'aicha-coulibaly', 'anastasiia-olairi-kosu',
    'aubrey-griffin', 'candice-dupree', 'emma-cechova', 'indya-nivar', 'isobel-borlase',
    'jordan-harrison', 'jordan-horston', 'katie-smith', 'laeticia-amihere', 'marine-fauthoux',
    'noemie-brochant', 'nyadiew-puoch', 'raquel-carrera', 'rebekah-gardner', 'sania-feagin',
    'taina-mair', 'teaira-mccowan', 'elizabeth-kitley', 'emma-meesseman', 'grace-berger',
    'iliana-rupert', 'jj-quinerly', 'julie-vanloo', 'kara-dunn', 'kiana-williams',
    'lindsey-harding', 'nell-angloma', 'shey-peddy', 'sika-kone', 'theresa-plaisance',
    'allie-quigley', 'antonia-delaere', 'diamond-deshields', 'frieda-buhner', 'jaylyn-sherrod',
    'juste-jocyte', 'laura-juskaite', 'ndjakalenga-mwenentanda', 'rebekkah-brunson', 'teja-oblak',
    'tonie-morgan', 'amy-okonkwo', 'bria-hartley', 'briann-january', 'cappie-pondexter',
    'charli-collier', 'ivory-latta', 'kristi-toliver', 'shyanne-sellers', 'tamera-young',
    'taylor-thierry', 'valeriane-ayayi', 'ashten-prechtel', 'crystal-dangerfield', 'didi-richards',
    'liatu-king', 'maria-kliundikova', 'rayah-marshall', 'shoni-schimmel', 'ticha-penicheiro',
    'kathleen-doyle', 'megan-walker', 'peyton-williams', 'alana-beard', 'celeste-taylor',
    'costanza-verona', 'courtney-paris', 'jaelyn-brown', 'kyara-linskens', 'lindsay-allen',
    'ruth-riley', 'sevgi-uzun', 'shannon-bobbitt', 'candice-wiggins', 'destanni-henderson',
    'kitija-laksa', 'moriah-jefferson', 'tanisha-wright', 'victoria-vivians', 'asia-taylor',
    'roneeka-hodges', 'amber-harris', 'camryn-taylor', 'christyn-williams', 'danielle-adams',
    'imani-mcgee-stafford', 'janel-mccarville', 'jihyun-park', 'karima-christmas-kelly', 'kristy-wallace',
    'michelle-campbell', 'quionche-carter', 'sam-thomas', 'danielle-robinson', 'delisha-milton-jones',
    'emese-hof', 'mariella-fasoula', 'morgan-tuck', 'natalie-achonwa', 'nicole-powell', 'alex-montgomery',
    'allison-hightower', 'carolyn-swords', 'deanna-nolan', 'dulcy-fankam-mendjiadeu', 'erica-mccall',
    'latoya-sanders', 'li-meng', 'marquesha-davis', 'tan-white', 'chelsea-dungee', 'crystal-bradford',
})
RELATED_SEARCH_HOLD = frozenset({'aja-wilson'}) | SEARCH_FAQ_SLUGS
CURATED_FAQ_SLUGS = frozenset({'aja-wilson'}) | SEARCH_FAQ_SLUGS
_REPEAT_LIMIT = 2
_STAT_FAMILY = frozenset({'stats', 'assists', 'rebounds', 'points'})
_SKIP_TOPICS = frozenset({'drop', 'career_games', 'college_stats', ''})
_NAME_FILLER = frozenset({
    'wnba', 'player', 'basketball', 'the', 'and', 'for', 'her', 'she',
})
_QUESTION_START = re.compile(
    r'^(how|what|which|who|where|when|is|are|does|did|do|can|was)\b',
    re.I,
)
_DISK_CANDIDATE_CACHE: dict = {}


def _date_range_ok(value) -> bool:
    if isinstance(value, str) and value.strip():
        return True
    if isinstance(value, dict):
        start = value.get('start')
        end = value.get('end')
        return isinstance(start, str) and start.strip() and isinstance(end, str) and end.strip()
    return False


def _folded_tokens(text: str) -> list[str]:
    folded = unicodedata.normalize('NFKD', str(text or ''))
    folded = ''.join(ch for ch in folded if not unicodedata.combining(ch))
    return [part for part in re.split(r'[^a-z0-9]+', folded.casefold()) if part]


def _edit_distance(left: str, right: str) -> int:
    if abs(len(left) - len(right)) > 2:
        return 3
    prev = list(range(len(right) + 1))
    for i, ca in enumerate(left, 1):
        cur = [i]
        for j, cb in enumerate(right, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _name_forms(profile, record_player: str = '') -> list[tuple[str, ...]]:
    """Accepted name token lists, including a former name carried by the slug."""
    found = []
    seen = set()

    def add(text: str) -> None:
        tokens = tuple(part for part in _folded_tokens(text) if len(part) > 1 and not part.isdigit())
        if len(tokens) < 2 or tokens in seen:
            return
        seen.add(tokens)
        found.append(tokens)

    add(player_name(profile))
    add(record_player)
    slug = str(profile.get('slug') or '')
    add(' '.join(part for part in slug.split('-') if part and not part.isdigit()))
    return found


def _form_match(form: tuple[str, ...], query_tokens: list[str]) -> str:
    """exact when every name token is in the query, misspelling when one is off by a letter or two."""
    used = [False] * len(query_tokens)
    inexact = False
    for name in form:
        exact_at = next((index for index, token in enumerate(query_tokens) if not used[index] and token == name), None)
        if exact_at is not None:
            used[exact_at] = True
            continue
        fuzzy_at = None
        for index, token in enumerate(query_tokens):
            if used[index] or len(token) < 3 or len(name) < 3 or abs(len(token) - len(name)) > 2:
                continue
            if token in _NAME_FILLER:
                continue
            if _edit_distance(token, name) <= 2:
                fuzzy_at = index
                break
        if fuzzy_at is None:
            return 'miss'
        used[fuzzy_at] = True
        inexact = True
    return 'misspelling' if inexact else 'exact'


def _name_status(query: str, forms: list[tuple[str, ...]]) -> str:
    tokens = _folded_tokens(query)
    statuses = [_form_match(form, tokens) for form in forms]
    if 'exact' in statuses:
        return 'exact'
    if 'misspelling' in statuses:
        return 'misspelling'
    return 'other'


def _query_topic(query: str) -> str:
    raw = unicodedata.normalize('NFKD', str(query or ''))
    raw = ''.join(ch for ch in raw if not unicodedata.combining(ch)).casefold()
    if _DROP_TOPIC_RE.search(raw) or re.search(r'\b(?:net worth|measurements?)\b', raw):
        return 'drop'
    if _RELATIONSHIP_RE.search(raw):
        return 'relationship'
    if 'last game' in raw:
        return 'last_game'
    if 'rookie' in raw and 'year' in raw:
        return 'rookie'
    if 'three-point' in raw or '3-point' in raw or 'three point' in raw:
        return 'three_point'
    if (('how many years' in raw) or ('how long' in raw)) and 'wnba' in raw:
        return 'years'
    if 'how many games' in raw:
        return 'career_games'
    if 'college' in raw and 'stats' in raw:
        return 'college_stats'
    if re.search(r'\bstats\b', raw):
        return 'stats'
    if 'assists per game' in raw:
        return 'assists'
    if 'rebounds per game' in raw or re.search(r'\brebounds\b', raw):
        return 'rebounds'
    if 'points per game' in raw or re.search(r'\bppg\b', raw) or re.search(r'\bpoints\b', raw):
        return 'points'
    if re.search(r'\b(?:how tall|height)\b', raw):
        return 'height'
    if re.search(r'\b(?:college|university)\b', raw):
        return 'college'
    if re.search(r'\bposition\b', raw):
        return 'position'
    if re.search(r'\b(?:jersey|uniform number)\b', raw) or 'what number' in raw:
        return 'jersey'
    if re.search(r'\bweigh', raw):
        return 'weight'
    if re.search(r'\b(?:what team|which team|plays for|play for|current team)\b', raw) or re.search(r'\bplaying\b', raw):
        return 'team'
    if 'fiba' in raw:
        return 'fiba'
    if re.search(r'\bwho is\b', raw) or re.search(r'\b(?:bio|facts)\b', raw):
        return 'who'
    return ''


def _verbatim_question(query: str, name: str) -> str:
    """Keep a question that is already a sentence and already uses the player's name."""
    text = ' '.join(str(query or '').split())
    if not text or not text[:1].isupper():
        return ''
    if not (text.endswith('?') or _QUESTION_START.match(text)):
        return ''
    folded_name = ' '.join(_folded_tokens(name))
    if not folded_name or folded_name not in ' '.join(_folded_tokens(text)):
        return ''
    return text


def _phrase_question(topic: str, name: str, query: str) -> str:
    verbatim = _verbatim_question(query, name)
    if verbatim:
        return verbatim
    if topic == 'relationship':
        raw = query.casefold()
        if any(word in raw for word in ('dating', 'boyfriend', 'girlfriend')):
            return f'Who is {name} dating?'
        return f'Is {name} married?'
    templates = {
        'stats': "What are {name}'s stats?",
        'assists': "What are {name}'s assists per game?",
        'rebounds': "What are {name}'s rebounds per game?",
        'points': "What are {name}'s points per game?",
        'height': "How tall is {name}?",
        'rookie': "What was {name}'s rookie year?",
        'years': "How long has {name} been in the WNBA?",
        'position': "What position does {name} play?",
        'team': "What team does {name} play for?",
        'who': "Who is {name}?",
        'college': "Where did {name} go to college?",
        'jersey': "What number does {name} wear?",
        'weight': "How much does {name} weigh?",
        'three_point': "What is {name}'s three-point percentage?",
        'last_game': "What did {name} score in her last game?",
        'fiba': "Where can I read about {name} and the 2026 FIBA World Cup?",
    }
    template = templates.get(topic)
    return template.format(name=name) if template else ''


def _impressions(item: dict) -> int:
    value = item.get('impressions')
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return int(value)


def _usable_answer(answer: str) -> str:
    text = str(answer or '').strip()
    if not text or _NOT_WIDELY_RE.search(text):
        return ''
    lowered = text.casefold()
    if 'balldontlie' in lowered or 'espn' in lowered:
        return ''
    return text


def _related_player_label(profile, root) -> str:
    slug = str(profile.get('slug') or '')
    path = Path(root) / 'data' / 'wnba' / 'related-searches' / f'{slug}.json'
    if not path.is_file():
        return ''
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return ''
    player = data.get('player') if isinstance(data, dict) else ''
    return player.strip() if isinstance(player, str) else ''


def _collapse_stat_family(items: list[dict]) -> list[dict]:
    """One stats question per page. A narrower stat stays available if the broad one is dropped later."""
    family = [item for item in items if item['topic'] in _STAT_FAMILY]
    rest = [item for item in items if item['topic'] not in _STAT_FAMILY]
    if not family:
        return rest
    family.sort(key=lambda item: (-item['impressions'], item['topic'] != 'stats', item['question']))
    winner = dict(family[0])
    winner['shadows'] = family[1:]
    rest.append(winner)
    return rest


def _topic_candidates(profile, root) -> list[dict]:
    """Answerable questions for one player, after misspellings, other people, and bare names are removed."""
    slug = str(profile.get('slug') or '')
    if slug in RELATED_SEARCH_HOLD:
        return []
    name = player_name(profile)
    forms = _name_forms(profile, _related_player_label(profile, root))
    if not forms:
        return []
    grouped = {}
    for index, item in enumerate(load_related_searches(profile, root)):
        query = item['query'].strip()
        if _name_status(query, forms) != 'exact':
            continue
        topic = _query_topic(query)
        if topic in _SKIP_TOPICS:
            continue
        question = _phrase_question(topic, name, query)
        if not question:
            continue
        answer = _usable_answer(answer_related_query(profile, question, root))
        if not answer:
            continue
        impressions = _impressions(item)
        current = grouped.get(topic)
        if current is None or impressions > current['impressions']:
            grouped[topic] = {
                'topic': topic,
                'question': question,
                'answer': answer,
                'impressions': impressions,
                'name': name,
                'order': index,
                'shadows': [],
            }
    return _collapse_stat_family(list(grouped.values()))


def load_related_searches(profile, root: Path) -> list[dict]:
    """Real search queries for one player. Missing file means there is nothing to show."""
    slug = str(profile.get('slug') or '')
    if slug in RELATED_SEARCH_HOLD:
        return []
    path = Path(root) / 'data' / 'wnba' / 'related-searches' / f'{slug}.json'
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildError(f'Related searches for {slug} could not be read.') from exc
    if not isinstance(data, dict) or data.get('slug') != slug:
        raise BuildError(f'Related searches slug does not match {slug}.')
    for key in ('player', 'source'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise BuildError(f'Related searches for {slug} are missing {key}.')
    if not _date_range_ok(data.get('date_range')):
        raise BuildError(f'Related searches for {slug} are missing date_range.')
    queries = data.get('queries')
    if not isinstance(queries, list):
        raise BuildError(f'Related searches for {slug} have no query list.')
    cleaned = []
    seen = set()
    for item in queries:
        if not isinstance(item, dict) or not isinstance(item.get('query'), str) or not item['query'].strip():
            raise BuildError(f'Related search for {slug} is missing a query.')
        query = item['query'].strip()
        if query in seen:
            continue
        seen.add(query)
        cleaned.append(item)
    return cleaned


def _listed_field(profile, key: str) -> str:
    return bio_fields((profile or {}).get('player') or {}).get(key) or ''


def _with_numbers(answer: str) -> str:
    """Keep a stats sentence only when it states a number from the page."""
    text = str(answer or '').strip()
    if not text or 'not listed' in text.casefold() or not re.search(r'\d', text):
        return ''
    return text


def _couples_fact(profile, root) -> str:
    """Status and partner from data/wnba_couples.json. Empty when the player is not listed."""
    try:
        import build_couples
    except ImportError:
        return ''
    slug = profile.get('slug') or ''
    mapped = build_couples.couples_by_slug(root)
    if slug not in mapped:
        return ''
    partner, couple = mapped[slug]
    partner = str(partner or '').strip().rstrip('.')
    status = couple.get('status') or ''
    name = player_name(profile) or 'This player'
    if status == 'Married':
        return f'{name} is married to {partner}.'
    if status == 'Engaged':
        return f'{name} is engaged to {partner}.'
    if status == 'Dating':
        return f'{name} is dating {partner}.'
    return ''


def _single_average_answer(profile, name: str, key: str, word: str) -> str:
    """One per-game figure from the same season row the table prints."""
    row = headline(profile)
    if not row:
        return ''
    number = row_average(row, key)
    games = value(row.get('games_played'), True)
    year = row.get('season')
    if number == '-' or games == '-' or not year:
        return ''
    competition = 'regular season' if row.get('season_type') == 2 else 'playoffs'
    team = tname(row.get('team'))
    noun = 'game' if games == '1' else 'games'
    team_bit = f' for the {team}' if team and team != 'Team not listed' else ''
    return f'In the {year} {competition}, {name} averaged {number} {word} in {games} {noun}{team_bit}.'


def answer_related_query(profile, query: str, root) -> str:
    """Answer one real search query from stored stats or the couples list. Empty if unverified."""
    text = str(query or '').casefold()
    if not text.strip() or _DROP_TOPIC_RE.search(text):
        return ''
    name = player_name(profile) or 'This player'
    if _RELATIONSHIP_RE.search(text):
        return _couples_fact(profile, root)
    if 'last game' in text:
        return _with_numbers(last_game_answer(profile, name))
    if 'rookie' in text and 'year' in text:
        return rookie_faq_answer(profile, name)
    if 'three-point' in text or '3-point' in text or 'three point percentage' in text:
        return three_point_faq_answer(profile, name)
    if (('how many years' in text) or ('how long' in text)) and 'wnba' in text:
        return years_faq_answer(profile, name, root)
    if re.search(r'\b(?:which teams|what teams|teams has|teams did)\b', text):
        return teams_faq_answer(profile, name)
    if 'fiba' in text:
        return fiba_faq_answer(profile, name, root)
    if 'assists per game' in text and not re.search(r'\bstats\b', text):
        return _single_average_answer(profile, name, 'ast', 'assists')
    if 'rebounds per game' in text and not re.search(r'\bstats\b', text):
        return _single_average_answer(profile, name, 'reb', 'rebounds')
    if ('points per game' in text or re.search(r'\bppg\b', text)) and not re.search(r'\bstats\b', text):
        return _single_average_answer(profile, name, 'pts', 'points')
    if re.search(r'\b(?:stats|points per game|ppg|averages?|rebounds per game|assists per game)\b', text):
        return _with_numbers(season_faq_answer(profile, name))
    if re.search(r'\b(?:how tall|height)\b', text):
        height = _listed_field(profile, 'height')
        return f'{name} is listed at {height}.' if height else ''
    if re.search(r'\b(?:college|university)\b', text) and 'stats' not in text:
        college = _listed_field(profile, 'college')
        return f'{name} is listed with {college}.' if college else ''
    if re.search(r'\bposition\b', text):
        position = _listed_field(profile, 'position')
        label = {'G': 'guard', 'F': 'forward', 'C': 'center'}.get(position, position)
        return f'{name} is listed as a {label}.' if label else ''
    if re.search(r'\b(?:jersey|what number|uniform number)\b', text):
        number = _listed_field(profile, 'jersey_number')
        return f'{name} is listed at number {number}.' if number else ''
    if re.search(r'\bweigh(?:s|t)?\b', text):
        weight = _listed_field(profile, 'weight')
        return f'{name} is listed at {weight}.' if weight else ''
    if re.search(r'\b(?:what team|which team|plays for|play for|current team)\b', text):
        if on_current_roster(profile):
            team = profile.get('current_team') if isinstance(profile.get('current_team'), dict) else None
            shown = tname(team)
            return f'{name} is listed with the {shown}.' if shown and shown != 'Team not listed' else ''
        teams = teams_faq_answer(profile, name)
        base = f'{name} is not on a current roster.'
        return f'{base} {teams}' if teams else base
    if re.search(r'\bwho is\b', text):
        import career_summary
        slug = str(profile.get('slug') or '')
        return answer_summary(profile, career=career_summary.released(root, slug), root=root)
    return ''


def _disk_topic_candidates(root: Path) -> dict:
    """Candidates for every related-search file that has a player record on disk."""
    folder = Path(root) / 'data' / 'wnba' / 'related-searches'
    if not folder.is_dir():
        return {}
    signature = tuple(sorted(
        (path.name, path.stat().st_mtime_ns, path.stat().st_size)
        for path in folder.glob('*.json')
    ))
    key = (str(Path(root).resolve()), signature)
    cached = _DISK_CANDIDATE_CACHE.get(key)
    if cached is not None:
        return cached
    found = {}
    players = Path(root) / 'data' / 'wnba' / 'players'
    for path in sorted(folder.glob('*.json')):
        slug = path.stem
        if slug in RELATED_SEARCH_HOLD:
            continue
        profile_path = players / f'{slug}.json'
        if not profile_path.is_file():
            continue
        try:
            profile = json.loads(profile_path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as exc:
            raise BuildError(f'Related searches for {slug} could not be matched to a player.') from exc
        found[slug] = _topic_candidates(profile, root)
    _DISK_CANDIDATE_CACHE[key] = found
    return found


def _limit_repeated_questions(by_slug: dict) -> dict:
    """The same normalized question is published on at most two pages."""
    ranked = []
    for slug, items in by_slug.items():
        for item in items:
            ranked.append((-item['impressions'], slug, item['question'], item))
    ranked.sort()
    counts = {}
    kept = {slug: [] for slug in by_slug}
    for _neg, slug, _question, item in ranked:
        key = normalize_question(item['question'], item['name']) or item['question'].casefold()
        chosen = item
        if counts.get(key, 0) >= _REPEAT_LIMIT:
            chosen = None
            for shadow in item.get('shadows') or []:
                shadow_key = normalize_question(shadow['question'], item['name']) or shadow['question'].casefold()
                if counts.get(shadow_key, 0) >= _REPEAT_LIMIT:
                    continue
                counts[shadow_key] = counts.get(shadow_key, 0) + 1
                chosen = shadow
                break
            if chosen is None:
                continue
        else:
            counts[key] = counts.get(key, 0) + 1
        kept[slug].append(chosen)
    pairs = {}
    for slug, items in kept.items():
        items.sort(key=lambda item: (-item['impressions'], item.get('order', 0)))
        pairs[slug] = [(item['question'], item['answer']) for item in items]
    return pairs


def related_search_pairs(profile, root: Path):
    """Real queries that can be answered from this repo. Unanswerable queries are dropped."""
    slug = str(profile.get('slug') or '')
    if slug in RELATED_SEARCH_HOLD:
        return []
    own = _topic_candidates(profile, root)
    others = dict(_disk_topic_candidates(root))
    others[slug] = own
    pairs = _limit_repeated_questions(others).get(slug, [])
    assert_faq_matches_tables(profile, pairs)
    assert_relationship_faq_matches_couples(slug, pairs, root)
    return pairs


def curated_answer_pairs(profile, root: Path):
    """Keep a curated FAQ exactly, except season answers rebuilt from the page tables."""
    raw = curated_faq_pairs(profile, root)
    if not raw:
        return []
    name = player_name(profile) or 'This player'
    slug = profile.get('slug') or 'player'
    pairs = []
    for question, answer in raw:
        kind = faq_stat_kind(question)
        if kind == 'season':
            answer = season_faq_answer(profile, name)
        elif kind == 'last_game':
            answer = last_game_answer(profile, name)
        elif kind == 'years':
            answer = years_faq_answer(profile, name, root)
        elif kind == 'three_point':
            answer = three_point_faq_answer(profile, name)
        elif kind == 'rookie':
            answer = rookie_faq_answer(profile, name)
        elif kind == 'teams':
            answer = teams_faq_answer(profile, name)
        elif kind == 'fiba':
            answer = fiba_faq_answer(profile, name, root)
        if kind in {'years', 'three_point', 'rookie', 'teams', 'fiba'} and not answer:
            raise BuildError(f'{slug} FAQ could not be answered from the page data: {question}')
        pairs.append((question, answer))
    assert_faq_matches_tables(profile, pairs)
    assert_relationship_faq_matches_couples(slug, pairs, root)
    return pairs


def faq_answer_pairs(profile, root: Path):
    """Curated slugs use data/wnba/faq/{slug}.json. Every other page uses related searches.

    The old template files are not published. No file, or no query this page can
    answer from stored stats or the couples list, means no section.
    """
    slug = profile.get('slug') or ''
    if slug in CURATED_FAQ_SLUGS:
        return curated_answer_pairs(profile, root)
    return related_search_pairs(profile, root)


def assert_relationship_faq_matches_couples(slug: str, pairs, root: Path) -> None:
    """Dating and married answers must agree with data/wnba_couples.json when a player is listed."""
    try:
        import build_couples
    except ImportError:
        return
    mapped = build_couples.couples_by_slug(root)
    if slug not in mapped:
        return
    partner, couple = mapped[slug]
    status = couple.get('status') or ''
    problems = []
    for question, answer in pairs:
        reason = build_couples.relationship_faq_conflict(status, partner, question, answer)
        if reason:
            problems.append(f'{slug} FAQ contradicts the Couples page ({question}): {reason}.')
    if problems:
        raise BuildError('\n'.join(problems))


def faq_section(profile, root=None):
    """Render the bottom questions. Curated slugs keep the search FAQ. Others use related searches.

    Misspellings, other people, bare names, and near-duplicates are dropped from
    related searches. No file, or nothing answerable, means no block and no schema.
    """
    if root is None:
        root = Path(__file__).resolve().parents[1]
    pairs = faq_answer_pairs(profile, root)
    if not pairs:
        return '', None
    items = ''.join(
        f'<div class="faq-item"><h3>{esc(q)}</h3><p>{faq_answer_html(a)}</p></div>'
        for q, a in pairs
    )
    slug = profile.get('slug') or ''
    if slug in CURATED_FAQ_SLUGS:
        eyebrow, heading = 'Player FAQ', 'Frequently asked questions'
    else:
        eyebrow, heading = 'FAQ', 'Quick answers'
    block = (
        f'<section class="section" id="faq">'
        f'<p class="eyebrow">{eyebrow}</p>'
        f'<h2>{heading}</h2>'
        f'{items}'
        f'</section>'
    )
    entity = {
        '@type': 'FAQPage',
        '@id': f'{BASE}/wnba/{slug}/#faq',
        'mainEntity': [
            {
                '@type': 'Question',
                'name': q,
                'acceptedAnswer': {'@type': 'Answer', 'text': a},
            }
            for q, a in pairs
        ],
    }
    return block, entity

def teammates_html(profile, linking, budget):
    """Current teammates only, from the same roster. Partial lists say so."""
    if not linking or profile.get('active_in_provider_feed') is not True:
        return ''
    team = profile.get('current_team') or {}
    slot = linking['by_id'].get(team.get('id')) if isinstance(team, dict) else None
    if not slot:
        return ''
    others = [player for player in slot['players'] if player['slug'] != profile.get('slug')]
    chosen = []
    for player in others:
        if not budget.take():
            break
        chosen.append(player)
    if not chosen:
        return ''
    items = ''.join(
        f'<li>{links.inline_link(player["name"], "/wnba/"+player["slug"]+"/")}</li>'
        for player in chosen
    )
    sentence = 'Other players listed on this roster.' if len(chosen) == len(others) else 'Some of the other players listed on this roster.'
    return (
        '<section class="section" id="teammates"><p class="eyebrow">Same roster</p><h2>Teammates</h2>'
        f'<p>{sentence}</p><ul class="teammate-list">{items}</ul></section>'
    )

# Archive provider id -> slug to keep. Same person, two ids. The other slug is a redirect stub.
DUPLICATE_PLAYER_IDS = {
    99338: 'alicia-florez-245094',
}
DESCRIPTION_MAX = 155
TITLE_LIMIT = 70
# viewership-attendance is an evergreen guide, not a player profile. Leave it out
# of the orphan-player redirect pass.
SKIP_PLAYER_DIRS = frozenset({'teams', 'assets', 'couples', 'viewership-attendance', 'team-revenue', 'owners', 'where-to-watch', 'finals', 'coaching-tracker', 'draft-lottery-2027', 'data', 'schedule'})


def cap_description(text, limit=DESCRIPTION_MAX) -> str:
    """Trim at a word boundary. Descriptions stay at or under the limit."""
    cleaned = re.sub(r'\s+', ' ', '' if text is None else str(text)).strip()
    if len(cleaned) <= limit:
        return cleaned
    clipped = cleaned[:limit + 1]
    if ' ' in clipped:
        clipped = clipped.rsplit(' ', 1)[0]
    return clipped.rstrip(' ,;:') or cleaned[:limit].rstrip()


def player_title(name: str) -> str:
    """Sentence-case '<Name> WNBA stats and profile', 45-65 characters (see seo_meta)."""
    return seo_meta.player_title(name)


def player_has_records(profile) -> bool:
    return bool(profile.get('season_stats'))


def player_has_playoff_stats(profile) -> bool:
    """True only when a playoff season row is on the same profile as the stats table."""
    return any(
        isinstance(row, dict) and row.get('season_type') == 3
        for row in profile.get('season_stats') or []
    )


def player_indexable(profile, root) -> bool:
    """Pages with no season stats are noindex and stay out of the sitemap."""
    return player_has_records(profile)


def player_description(profile, root=None, meta=True) -> str:
    fit = seo_meta.player_description if meta else (lambda t: t)
    p = profile.get('player') or {}
    name = (str(p.get('first_name') or '') + ' ' + str(p.get('last_name') or '')).strip()
    if player_has_records(profile):
        records = 'regular-season and playoff records' if player_has_playoff_stats(profile) else 'regular-season records'
        text = f'{name} WNBA season statistics, {records}, team information and recent game logs.'
        if 'playoff' in text.casefold() and not player_has_playoff_stats(profile):
            raise BuildError(f'{profile.get("slug") or name} mentions playoffs without playoff stats.')
        years = sorted({r['season'] for r in profile.get('season_stats') or [] if isinstance(r.get('season'), int)})
        if years:
            check = season_cross_check(profile, root) if root is not None else {'missing': [], 'games': []}
            if check['missing'] or check['games']:
                extra = ' This record is partial.'
            else:
                span = format_season_years(years, prose=True)
                extra = f' Seasons on record: {span}.'
            if len(text + extra) <= DESCRIPTION_MAX:
                text += extra
        covered = text + ' Available coverage from 2008 onward.'
        if 'Available coverage from 2008 onward.' not in text and len(covered) <= DESCRIPTION_MAX:
            text = covered
        return fit(cap_description(text))
    fields = bio_fields(p)
    pos = POSITION_WORDS.get(fields.get('position') or '', '')
    active = profile.get('active_in_provider_feed') is True
    team = profile.get('current_team') if active and isinstance(profile.get('current_team'), dict) else None
    team_name = team_names.public_name(((team or {}).get('full_name') or (team or {}).get('name') or '').strip())
    if name and pos and team_name:
        lead = f'{name} is a {pos} for the {team_name}.'
    elif name and team_name:
        lead = f'{name} plays for the {team_name}.'
    elif name and pos:
        lead = f'{name} is a {pos}.'
    elif name:
        lead = f'{name} is a WNBA player profile.'
    else:
        lead = 'WNBA player profile.'
    return fit(lead + ' No season records are listed on this page yet.')


def _name_from_player_html(text: str) -> str:
    match = re.search(r'<title>(.*?)</title>', text, re.I | re.S)
    if not match:
        return ''
    title = html.unescape(re.sub(r'\s+', ' ', match.group(1))).strip()
    title = re.split(r'\s+WNBA\b', title, maxsplit=1)[0].strip()
    if title.casefold() in {'moved', 'redirect'}:
        return ''
    return title


def orphan_player_target(directory_slug: str, html_text: str, published_names: dict, published_slugs: set) -> str:
    """Where an old /wnba/<slug>/ folder should send people.

    A titled page matches the current profile with the same name. A later rebuild
    only has the redirect stub, so the folder name is also matched to one current
    slug (matilde-villa -> matilde-villa-270867). Anything else goes to the hub.
    """
    name = _name_from_player_html(html_text)
    owners = published_names.get(name.casefold(), []) if name else []
    if len(owners) == 1:
        return f'{BASE}/wnba/{owners[0]}/'
    prefixed = sorted(
        slug for slug in published_slugs
        if slug == directory_slug or slug.startswith(directory_slug + '-')
    )
    if len(prefixed) == 1:
        return f'{BASE}/wnba/{prefixed[0]}/'
    canonical = re.search(r'rel="canonical" href="([^"]+)"', html_text or '')
    if canonical:
        target = canonical.group(1).rstrip('/')
        marker = f'{BASE}/wnba/'
        if target.startswith(marker):
            slug = target[len(marker):]
            if slug in published_slugs and '/' not in slug:
                return target + '/'
    return f'{BASE}/wnba/'


def _ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')
    return f'{number}{suffix}'


def load_standings_by_name(root) -> dict:
    if root is None:
        return {}
    path = Path(root) / 'api' / 'wnba-standings'
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, json.JSONDecodeError):
        return {}
    found = {}
    for team in data.get('teams') or []:
        if not isinstance(team, dict):
            continue
        name = team_names.public_name(str(team.get('name') or '').strip())
        if name and name not in found:
            found[name] = team
    return found


def _season_line_2026(profile: dict, team_id=None):
    rows = [r for r in profile.get('season_stats') or [] if r.get('season') == 2026 and r.get('season_type') == 2]
    if team_id is not None:
        # A traded player has one line per club; a team page shows the line with that club.
        mine = [r for r in rows if (r.get('team') or {}).get('id') == team_id]
        if len(mine) == 1:
            return mine[0]
    if len(rows) == 1:
        return rows[0]
    aggregate = [r for r in rows if not (r.get('team') or {}).get('id')]
    if len(aggregate) == 1:
        return aggregate[0]
    return None


def _roster_stats(root, player: dict, team_id=None) -> dict:
    empty = {'number': '', 'position': '', 'pts': None, 'reb': None, 'ast': None, 'min': None, 'min_raw': None}
    if root is None:
        return empty
    path = Path(root) / 'data' / 'wnba' / 'players' / f'{player["slug"]}.json'
    if not path.is_file():
        return empty
    try:
        profile = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return empty
    fields = bio_fields(profile.get('player') or {})
    line = _season_line_2026(profile, team_id)
    played = line.get('games_played') if line else None
    return {
        'number': fields.get('jersey_number') or '',
        'position': {'G': 'Guard', 'F': 'Forward', 'C': 'Center'}.get(fields.get('position'), fields.get('position') or ''),
        'pts': plain_average(line.get('pts'), played) if line else None,
        'reb': plain_average(line.get('reb'), played) if line else None,
        'ast': plain_average(line.get('ast'), played) if line else None,
        'min': plain_average(line.get('min'), played) if line else None,
        'min_raw': line.get('min') if line and plain_average(line.get('min'), played) else None,
    }


def _stat_cell(text) -> str:
    return esc(text if text else '-')


def team_description(slot: dict, standing: dict | None) -> str:
    count = len(slot.get('players') or [])
    noun = 'player' if count == 1 else 'players'
    conference = str(slot.get('conference') or '').strip()
    if not conference and standing:
        label = str(standing.get('conference') or '').strip()
        conference = f'{label} Conference' if label and 'conference' not in label.casefold() else label
    bits = [slot['full_name']]
    if conference:
        bits.append(conference if conference.endswith('Conference') else conference)
    sentence = ', '.join(bits)
    if standing and isinstance(standing.get('wins'), int) and isinstance(standing.get('losses'), int):
        sentence += f'. 2026 record {standing["wins"]}-{standing["losses"]}'
        rank = standing.get('conferenceRank')
        if isinstance(rank, int) and not isinstance(rank, bool):
            sentence += f', {_ordinal(rank)} in the conference'
        seed = standing.get('playoffSeed')
        if isinstance(seed, int) and not isinstance(seed, bool) and 1 <= seed <= 8:
            sentence += f', No. {seed} playoff seed'
        else:
            sentence += ', outside the top eight playoff seeds'
    sentence += f', {count} {noun} listed.'
    if len(sentence) < 110:
        sentence += ' Season averages are on each player page.'
    return cap_description(sentence)


AI_NOTE = (
    'Built by Full Court Buckets from game data we gather and verify ourselves. '
    'Profile text and FAQs drafted with AI tools and checked against the stats on this page.'
)
PORTRAIT_SENTENCE = 'Portrait is an AI illustration.'


def wnbl_season_html(slug, root) -> str:
    """2026-27 WNBL block for a WNBA profile. Empty when this player is not in that set."""
    if not slug or root is None:
        return ''
    try:
        from wnbl_pages import wnba_season_section
    except ImportError:
        return ''
    try:
        return wnba_season_section(root, slug) or ''
    except Exception as exc:
        print(f'WNBL section skipped for {slug}: {exc}')
        return ''


def ai_disclosure_html(include_portrait=False) -> str:
    """One visible line under the stats. The portrait sentence is only for AI portraits."""
    portrait = f' {PORTRAIT_SENTENCE}' if include_portrait else ''
    link = '<a href="/how-we-make-full-court-buckets/">How we make Full Court Buckets</a>'
    return f'<p class="ai-note">{AI_NOTE}{portrait} {link}</p>'


def archive_record_page(profile, root=None, linking=None, menu=None):
    """Short public record for a player who is not on a current roster.

    Who she is, the teams and years already stored, and the season lines already
    stored. No template FAQ, no repeated disclaimer blocks, and no biography that
    is not on the profile. A related-search block appears only when a real query
    can be answered from stored stats. The data-source line appears once.
    """
    p = profile['player']
    name = (str(p.get('first_name') or '') + ' ' + str(p.get('last_name') or '')).strip()
    slug = profile['slug']
    fields = bio_fields(p)
    budget = links.Budget() if linking else None
    stats = profile.get('season_stats', [])
    years = sorted({row['season'] for row in stats})
    row = headline(profile)
    position = {'G': 'Guard', 'F': 'Forward', 'C': 'Center'}.get(fields.get('position'), fields.get('position', ''))
    number = fields.get('jersey_number', '')
    import career_summary
    use_career = career_summary.released(root, slug)
    summary = answer_summary(profile, career=use_career, root=root)
    summary_html = f'<p class="answer-summary">{esc(summary)}</p>' if summary else ''
    day = stats_day(profile)
    fresh = long_date(day)
    updated_html = (
        f'<p class="stats-updated">Stats updated {esc(fresh)}. {esc(STATS_SOURCE)}</p>'
        if fresh else f'<p class="stats-updated">{esc(STATS_SOURCE)}</p>'
    )
    meta = ' / '.join(esc(bit) for bit in ([('#' + number)] if number else []) + ([position] if position else []))
    meta_html = f'<p class="hero-meta">{meta}</p>' if meta else ''
    metrics = ''
    if row:
        for key, label in (('pts', 'POINTS'), ('ast', 'ASSISTS'), ('reb', 'REBOUNDS')):
            shown = row_average(row, key)
            if shown == '-':
                continue
            metrics += f'<div class="metric"><strong>{shown}</strong><span>{label}<small>PER GAME</small></span></div>'
    if metrics:
        note = f'{row["season"]} · ' + ('regular season' if row['season_type'] == 2 else 'playoffs')
        hero_stats = f'<div class="hero-stats">{metrics}<div class="stat-context"><b>{esc(note)}</b><span>Per-game averages</span></div></div>'
    else:
        hero_stats = ''
    art = (
        f'<div class="hero-art" aria-hidden="true"><span class="ghost-number">{esc(number or "FCB")}</span>'
        f'<div class="number-card"><span>{esc(p.get("last_name") or name)}</span>'
        f'<strong class="gradient">{esc(number or "FCB")}</strong></div>'
        f'<small>FULL COURT BUCKETS · INACTIVE PLAYER</small></div>'
    )
    tablehtml = stats_table(profile, 2) + stats_table(profile, 3)
    if tablehtml:
        kinds = sorted({item['season_type'] for item in stats})
        radios = ''.join(
            f'<button type="button" data-kind="{kind}" aria-pressed="false">{"Regular season" if kind == 2 else "Playoffs"}</button>'
            for kind in kinds
        )
        opts = ''.join(f'<option value="{year}">{year}</option>' for year in sorted(years, reverse=True))
        controls = (
            f'<div class="filters js-only"><div class="segmented" role="group" aria-label="Competition">{radios}'
            f'<button type="button" data-kind="all" aria-pressed="true">Both</button></div>'
            f'<label>Season <select id="season-filter"><option value="all">All seasons</option>{opts}</select></label></div>'
        )
        statshtml = (
            f'<section class="section" id="stats"><p class="eyebrow">The numbers</p><h2>Season-by-season stats</h2>'
            f'{controls}{coverage_note_html(profile, root)}{tablehtml}'
            f'<p id="stats-empty" class="muted" hidden>No records for this selection.</p></section>'
        )
    else:
        statshtml = ''
    games = game_table(profile, include_note=False)
    all_teams = []
    for item in sorted(stats, key=lambda item: -item['season']):
        pair = (item['season'], tname(item.get('team')))
        if pair not in all_teams:
            all_teams.append(pair)
    latest_year = all_teams[0][0] if all_teams else None
    timeline_rows = []
    for year, team_name in all_teams:
        label = links.linked_team_name(team_name, linking, budget) if linking and year == latest_year else esc(team_name)
        timeline_rows.append(f'<li><strong>{year}</strong><span>{label}</span></li>')
    changes = team_change_html(profile, linking, budget)
    if timeline_rows or changes:
        timeline = f'<ul class="timeline">{"".join(timeline_rows)}</ul>' if timeline_rows else ''
        history = (
            f'<section class="section" id="teams"><p class="eyebrow">Team records</p><h2>Teams and years</h2>'
            f'{timeline}{changes}</section>'
        )
    else:
        history = ''
    couple = couple_note(root, slug)
    detail_rows = []
    for key, label in (
        ('position', 'Position'),
        ('height', 'Height'),
        ('jersey_number', 'Jersey number'),
        ('college', 'College'),
        ('weight', 'Weight'),
    ):
        if key not in fields:
            continue
        shown = fields[key]
        if key == 'position':
            shown = {'G': 'Guard', 'F': 'Forward', 'C': 'Center'}.get(shown, shown)
        detail_rows.append((label, shown))
    partial = partial_record_html(profile, root)
    if years:
        span = format_season_years(years)
        detail_rows.append(('Verified seasons' if partial else 'Years on record', span))
    detail_html = ''.join(f'<div><dt>{esc(label)}</dt><dd>{esc(shown)}</dd></div>' for label, shown in detail_rows)
    aside = (
        f'<aside><section class="side-card"><p class="eyebrow">The essentials</p><h2>Player details</h2><dl>{detail_html}</dl></section></aside>'
        if detail_html else ''
    )
    nav_links = []
    if statshtml:
        nav_links.append('<a href="#stats">Stats</a>')
    if games:
        nav_links.append('<a href="#games">Game log</a>')
    if history:
        nav_links.append('<a href="#teams">Teams</a>')
    nav = f'<nav class="section-nav" aria-label="On this page">{"".join(nav_links)}</nav>' if nav_links else ''
    action = '<a class="button" href="#stats">View stats <span>→</span></a>' if statshtml else ''
    hero = (
        f'<div class="breadcrumbs"><a href="/">Home</a><span>/</span><a href="/wnba/">Players</a><span>/</span><span>{esc(name)}</span></div>'
        f'<section class="hero" aria-labelledby="player-name"><div class="hero-main"><div class="hero-copy">'
        f'<div class="hero-kicker"><span class="status">Inactive player</span><span>WNBA PLAYER PROFILE</span></div>'
        f'<h1 id="player-name"><span>{esc(p.get("first_name"))}</span> <b class="gradient">{esc(p.get("last_name") or p.get("first_name"))}</b></h1>'
        f'{summary_html}{updated_html}{meta_html}'
        f'<div class="actions">{action}<button type="button" id="share" class="text-button js-only">Share ↑</button><span id="share-status" role="status"></span></div>'
        f'</div>{art}</div>{hero_stats}</section>{nav}'
    )
    career = career_summary.section_html(profile, root) if use_career else ''
    column = f'{career}{statshtml}{partial}{games}{career_high_note(slug)}{history}{couple}'
    wnbl = wnbl_season_html(slug, root)
    if aside:
        body = hero + wnbl + f'<div class="content-grid"><div>{column}</div>{aside}</div>'
    else:
        body = hero + wnbl + column
    route = f'/wnba/{slug}/'
    title = player_title(name)
    webpage = {'@type': 'WebPage', 'name': title, 'url': BASE + route, 'about': {'@id': BASE + route + '#player'}}
    if day:
        webpage['dateModified'] = day.isoformat()
    structured = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'Person', '@id': BASE + route + '#player', 'name': name, 'url': BASE + route},
            webpage,
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': BASE + '/'},
                {'@type': 'ListItem', 'position': 2, 'name': 'Players', 'item': BASE + '/wnba/'},
                {'@type': 'ListItem', 'position': 3, 'name': name, 'item': BASE + route},
            ]},
        ],
    }
    faq_html, faq_entity = faq_section(profile, root)
    if faq_html:
        body += faq_html
    if faq_entity:
        structured['@graph'].append(faq_entity)
    robots = 'index,follow,max-image-preview:large' if player_indexable(profile, root) else 'noindex'
    return document(title, player_description(profile, root), route, body, structured, has_standings(root), menu, robots)


def profile_page(profile, root=None, linking=None, menu=None):
    if not on_current_roster(profile):
        return archive_record_page(profile, root, linking, menu)
    p=profile['player']; name=(str(p.get('first_name') or '')+' '+str(p.get('last_name') or '')).strip()
    slug=profile['slug']; fields=bio_fields(p); active=profile.get('active_in_provider_feed') is True
    team=profile.get('current_team') if active else None
    budget=links.Budget() if linking else None
    row=headline(profile); stats=profile.get('season_stats',[])
    years=sorted({r['season'] for r in stats})
    span=format_season_years(years) if years else 'No season records yet'
    state='Listed active' if active else 'Inactive player'
    position={'G':'Guard','F':'Forward','C':'Center'}.get(fields.get('position'),fields.get('position',''))
    number=fields.get('jersey_number','')
    metrics = hero_metrics_html(profile)
    meta=' / '.join(esc(x) for x in [('#'+number) if number else '',position,tname(team) if team else ''] if x)
    gap = season_cross_check(profile, root)
    record_label = 'Verified seasons' if gap['missing'] or gap['games'] else 'Records available'
    details=[('Roster','On the current roster' if active else 'Not on a current roster'),(record_label,span)]
    if team: details.append(('Current team',tname(team)))
    for key,label in [('position','Position'),('height','Height'),('jersey_number','Jersey number'),('college','College'),('weight','Weight')]:
        if key in fields: details.append((label,fields[key]))
    detail_html=''.join(f'<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>' for k,v in details)
    regular=[r for r in stats if r['season_type']==2]
    if not stats:
        intro = player_description(profile, root, meta=False)
    else:
        intro=f'{name}: WNBA player statistics and available season records from 2008 onward.'
    if row:
        intro=f'{name} averaged {row_average(row, "pts")} points, {row_average(row, "reb")} rebounds and {row_average(row, "ast")} assists in {row["games_played"]} games in the {row["season"]} '+('regular season.' if row['season_type']==2 else 'playoffs.') if all(isinstance(row.get(k),(int,float)) for k in ('pts','reb','ast','games_played')) else intro
    combined = combined_season_sentence(profile)
    if combined and combined not in intro:
        intro = f'{intro} {combined}'.strip()
    overview=f'<p>{esc(intro)}</p>'
    if team:
        team_label=links.linked_team_name(tname(team), linking, budget)
        overview+=f'<p class="muted">Current team: <strong>{team_label}</strong>.</p>'
    overview+=team_change_html(profile, linking, budget)
    if not active: overview+='<p class="muted">This player is not on a current roster. The page does not call that retirement or free agency.</p>'
    overview += couple_note(root, slug)
    if slug == 'angel-reese' and root is not None and (Path(root) / 'data' / 'reese-cards.json').is_file():
        import build_reese_cards
        overview += build_reese_cards.PLAYER_CALLOUT
    highlight_year = None
    faq_root = root or Path(__file__).resolve().parents[1]
    try:
        raw_faq = curated_faq_pairs(profile, faq_root)
    except BuildError:
        raw_faq = []
    if any(faq_stat_kind(question) == 'rookie' for question, _answer in raw_faq):
        listed_years = regular_season_years(profile)
        highlight_year = listed_years[0] if listed_years else None
    tablehtml=stats_table(profile,2,highlight_year)+stats_table(profile,3)
    controls=''
    if tablehtml:
        kinds=sorted({r['season_type'] for r in stats})
        radios=''.join(f'<button type="button" data-kind="{k}" aria-pressed="false">{"Regular season" if k==2 else "Playoffs"}</button>' for k in kinds)
        opts=''.join(f'<option value="{y}">{y}</option>' for y in sorted(years,reverse=True))
        controls=f'<div class="filters js-only"><div class="segmented" role="group" aria-label="Competition">{radios}<button type="button" data-kind="all" aria-pressed="true">Both</button></div><label>Season <select id="season-filter"><option value="all">All seasons</option>{opts}</select></label></div>'
    partial = partial_record_html(profile, root)
    coverage = coverage_note_html(profile, root)
    statshtml=f'<section class="section" id="stats"><p class="eyebrow">The numbers</p><h2>Season-by-season stats</h2>{controls}{coverage}{tablehtml}<p id="stats-empty" class="muted" hidden>No records for this selection.</p><p class="muted small">Statistics since 2008. Each season stays with the team she played for that year. These figures are season averages, not a full career total.</p>{stat_notes_html(slug, root)}</section>' if tablehtml else ''
    all_teams=[]
    for r in sorted(stats,key=lambda r:-r['season']):
        item=(r['season'],tname(r.get('team')))
        if item not in all_teams: all_teams.append(item)
    latest_year=all_teams[0][0] if all_teams else None
    timeline_rows=[]
    for year, team_name in all_teams:
        label=esc(team_name)
        if linking and not active and year == latest_year:
            label=links.linked_team_name(team_name, linking, budget)
        timeline_rows.append(f'<li><strong>{year}</strong><span>{label}</span></li>')
    timeline=''.join(timeline_rows)
    history=f'<section class="section" id="teams"><p class="eyebrow">Team records</p><h2>Teams by season</h2><p class="muted small">The team she played for in each season. This is not every roster move.</p><ul class="timeline">{timeline}</ul></section>' if timeline else ''
    teammates=teammates_html(profile, linking, budget) if linking else ''
    summary=answer_summary(profile, root=root)
    summary_html=f'<p class="answer-summary">{esc(summary)}</p>' if summary else ''
    day=stats_day(profile)
    fresh=long_date(day)
    updated_html=f'<p class="stats-updated">Stats updated {esc(fresh)}. {esc(STATS_SOURCE)}</p>' if fresh else f'<p class="stats-updated">{esc(STATS_SOURCE)}</p>'
    # Visible dates follow the data-hash stamp, not the last time the file was rebuilt.
    checked=fresh or 'Not listed'
    latest=profile.get('recent_completed_games',[])
    latest_label=timestamp(max(g['date'] for g in latest),True) if latest else None
    last_game=f'<p>Most recent completed game: <b>{esc(latest_label)}</b>.</p>' if latest_label else ''
    # Stats, the game log, and teammates sit above the overview. Sources stay last.
    nav_links=[]
    if stats: nav_links.append('<a href="#stats">Stats</a>')
    if latest: nav_links.append('<a href="#games">Game log</a>')
    if teammates: nav_links.append('<a href="#teammates">Teammates</a>')
    nav_links.append('<a href="#overview">Overview</a>')
    if timeline: nav_links.append('<a href="#teams">Teams</a>')
    nav_links.append('<a href="#sources">Sources</a>')
    nav=''.join(nav_links)
    hero=f'''<div class="breadcrumbs"><a href="/">Home</a><span>/</span><a href="/wnba/">Players</a><span>/</span><span>{esc(name)}</span></div><section class="hero" aria-labelledby="player-name"><div class="hero-main"><div class="hero-copy"><div class="hero-kicker"><span class="status">{state}</span><span>WNBA PLAYER PROFILE</span></div><h1 id="player-name"><span>{esc(p.get('first_name'))}</span> <b class="gradient">{esc(p.get('last_name') or p.get('first_name'))}</b></h1>{summary_html}{updated_html}<p class="hero-meta">{meta}</p><div class="actions">{('<a class="button" href="#stats">View stats <span>→</span></a>' if stats else '<a class="button" href="#overview">Player overview →</a>')}<button type="button" id="share" class="text-button js-only">Share ↑</button><span id="share-status" role="status"></span></div></div><div class="hero-art" aria-hidden="true"><span class="ghost-number">{esc(number or 'FCB')}</span><div class="number-card"><span>{esc(p.get('last_name') or name)}</span><strong class="gradient">{esc(number or 'FCB')}</strong></div><small>FULL COURT BUCKETS · PLAYER ARCHIVE</small></div></div>{metrics}</section><nav class="section-nav" aria-label="On this page">{nav}</nav>'''
    faq_html, faq_entity = faq_section(profile, root)
    numbers_note = 'No season records are listed on this page yet. A missing number is shown as a dash and is not turned into zero.' if not stats else 'Numbers on this page start in 2008. Regular-season and playoff statistics are listed separately. Season averages are not turned into a career total. A missing number is shown as a dash and is not turned into zero.'
    archive_line = 'Season records are not on this page yet.' if not stats else 'Explore the available records from 2008 onward.'
    sources=f'''<details class="sources section" id="sources"><summary>About these numbers</summary><p>Season statistics and recent games are listed on this page. Player ID: {p['id']}.</p><p>Last updated {esc(checked)}. A later game may not be on the page yet.</p>{last_game}<p>{numbers_note}</p><p>Height, college and similar details appear only when they are clear. Not appearing on a current roster is not the same as retirement. A new team listed here is not labeled as a trade or a signing.</p><p>This profile does not include news stories or a list of trades and signings. The number artwork is a design element, not a player photograph.</p><a href="/data/wnba/players/{slug}.json">View player data</a></details>'''
    notes = player_facts_html(root, slug)
    overview_html=f'<section class="section" id="overview"><p class="eyebrow">Player overview</p><h2>{esc(name)}</h2>{overview}{notes}<div class="overview-strip"><div><b>{len(set(r["season"] for r in regular))}</b><span>Regular seasons on record</span></div><div><b>{esc(span)}</b><span>Available statistical years</span></div></div></section>'
    archive=f'<section class="archive-band"><div><p class="eyebrow">Full Court Buckets · Player archive</p><h2>WNBA players. Past and present.</h2><p>{esc(archive_line)}</p></div><a class="button" href="/wnba/">Browse players →</a></section>'
    body=hero+wnbl_season_html(slug, root)+f'<div class="content-grid"><div>{statshtml}{partial}{ai_disclosure_html()}{game_table(profile)}{career_high_note(slug)}{teammates}{overview_html}{history}</div><aside><section class="side-card"><p class="eyebrow">The essentials</p><h2>Player details</h2><dl>{detail_html}</dl></section><section class="freshness"><p class="eyebrow">Page status</p><h3>Last updated</h3><p>{esc(checked)}.</p>{last_game}<p class="small">Refreshed through the season, then less often once the season ends.</p></section><a class="button wide" href="/wnba/">Explore WNBA players →</a></aside></div>'+(faq_html or '')+sources+archive
    route=f'/wnba/{slug}/'
    title = player_title(name)
    webpage={'@type':'WebPage','name':title,'url':BASE+route,'about':{'@id':BASE+route+'#player'}}
    if day:
        webpage['dateModified']=day.isoformat()
    structured={'@context':'https://schema.org','@graph':[{'@type':'Person','@id':BASE+route+'#player','name':name,'url':BASE+route}, webpage, {'@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'Home','item':BASE+'/'},{'@type':'ListItem','position':2,'name':'Players','item':BASE+'/wnba/'},{'@type':'ListItem','position':3,'name':name,'item':BASE+route}]}]}
    if faq_entity:
        structured['@graph'].append(faq_entity)
    robots = 'index,follow,max-image-preview:large' if player_indexable(profile, root) else 'noindex'
    return document(title, player_description(profile, root), route, body, structured, has_standings(root), menu, robots)

def couple_note(root, slug):
    """One sourced relationship line. Empty unless this profile is in the couples data."""
    if root is None or not slug:
        return ''
    try:
        import build_couples
    except ImportError:
        return ''
    return build_couples.note_for_slug(root, slug)

def _directory_profile(root, entry):
    """Load a profile when the data file is on disk. Synthetic tests have no file."""
    if root is None:
        return None
    path = Path(root) / 'data' / 'wnba' / 'players' / f'{entry.get("slug")}.json'
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return None


def directory_entries(index, root):
    """Hub rows that can be indexed. Pages with no season stats stay off this list.

    Those pages remain on disk and on team rosters. The sitemap already omits
    them, so the hub count uses the same rule. A test index with no player
    files is left intact.
    """
    players_dir = None if root is None else Path(root) / 'data' / 'wnba' / 'players'
    have_files = players_dir is not None and players_dir.is_dir()
    rows = []
    for entry in index.get('players') or []:
        if entry.get('id') in DUPLICATE_PLAYER_IDS:
            continue
        profile = _directory_profile(root, entry)
        if have_files:
            if profile is None or not player_has_records(profile):
                continue
        rows.append((entry, profile))
    return rows


def _directory_letter(name: str) -> str:
    cleaned = unicodedata.normalize('NFKD', name or '')
    cleaned = ''.join(ch for ch in cleaned if not unicodedata.combining(ch))
    for ch in cleaned:
        if ch.isalpha():
            return ch.upper()
    return '#'


def _directory_ppg(profile) -> str:
    if not profile:
        return ''
    rows = [
        row for row in profile.get('season_stats') or []
        if isinstance(row, dict) and row.get('season_type') == 2
    ]
    if not rows:
        return ''
    year = max(row.get('season') or 0 for row in rows)
    chosen = [row for row in rows if row.get('season') == year]
    aggregate = [row for row in chosen if not ((row.get('team') or {}).get('id'))]
    pool = aggregate or chosen
    row = max(pool, key=lambda item: item.get('games_played') or 0)
    return plain_average(row.get('pts'), row.get('games_played')) or ''


def _directory_team(entry, profile) -> str:
    if entry.get('active_in_provider_feed') and isinstance(entry.get('current_team'), dict):
        return tname(entry['current_team'])
    team = (profile.get('player') or {}).get('team') if profile else None
    if isinstance(team, dict) and (team.get('full_name') or team.get('name')):
        return tname(team)
    if isinstance(entry.get('current_team'), dict):
        return tname(entry['current_team'])
    return ''


def _player_row(entry, profile) -> str:
    name = entry.get('name') or ''
    team = _directory_team(entry, profile)
    ppg = _directory_ppg(profile)
    bits = [name]
    if team:
        bits.append(team)
    if ppg:
        bits.append(f'{ppg} PPG')
    active = bool(entry.get('active_in_provider_feed'))
    state = 'Listed active' if active else 'Inactive player'
    query = ' '.join([name, team, state]).casefold()
    letter = _directory_letter(name)
    return (
        f'<a class="player-row" href="/wnba/{esc(entry["slug"])}/" '
        f'data-search="{esc(query)}" data-active="{str(active).lower()}" data-letter="{esc(letter)}">'
        f'{esc(" · ".join(bits))}</a>'
    )


def _letter_groups(rows, prefix='players') -> str:
    groups = {}
    for entry, profile in rows:
        groups.setdefault(_directory_letter(entry.get('name') or ''), []).append((entry, profile))
    html_parts = []
    for letter in sorted(groups):
        body = ''.join(_player_row(entry, profile) for entry, profile in groups[letter])
        html_parts.append(
            f'<section class="az-group" id="{esc(prefix)}-{esc(letter.casefold())}">'
            f'<h3 class="az-label">{esc(letter)}</h3>{body}</section>'
        )
    return ''.join(html_parts)


def _az_jump(letters) -> str:
    present = set(letters)
    links_html = []
    for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
        if letter in present:
            links_html.append(f'<a href="#players-{letter.casefold()}">{letter}</a>')
        else:
            links_html.append(f'<span>{letter}</span>')
    return f'<nav class="az-jump" aria-label="Players A to Z">{"".join(links_html)}</nav>'


def _apply_seo_meta(root, files, frozen=()):
    """Unique, in-range titles and descriptions (data/seo-meta.json + seo_meta family rules)."""
    overrides = seo_meta.load_overrides(Path(root))
    for relative, content in list(files.items()):
        rel = str(relative)
        if (rel.endswith('index.html') and rel not in frozen and rel not in REMOVED_ADU_PATHS
                and not seo_meta.REDIRECT_RE.search(content)
                and '/' + rel.removesuffix('index.html') not in seo_meta.FROZEN):
            files[relative] = seo_meta.apply_text(content, '/' + rel.removesuffix('index.html'), overrides)


def directory_page(index, linking=None, include_standings=True, menu=None, root=None):
    rows = directory_entries(index, root)
    featured_slugs = list(site_nav.FEATURED_PLAYERS)
    by_slug = {entry['slug']: (entry, profile) for entry, profile in rows}
    featured = []
    for slug in featured_slugs:
        pair = by_slug.get(slug)
        if pair and pair[0].get('active_in_provider_feed'):
            featured.append(pair)
    featured_ids = {entry['slug'] for entry, _profile in featured}
    active = sorted(
        [(entry, profile) for entry, profile in rows if entry.get('active_in_provider_feed') and entry['slug'] not in featured_ids],
        key=lambda pair: (pair[0].get('name') or '').casefold(),
    )
    inactive = sorted(
        [(entry, profile) for entry, profile in rows if not entry.get('active_in_provider_feed')],
        key=lambda pair: (pair[0].get('name') or '').casefold(),
    )
    featured_html = ''
    if featured:
        featured_html = (
            '<section id="featured-players"><p class="eyebrow">Featured</p>'
            + ''.join(_player_row(entry, profile) for entry, profile in featured)
            + '</section>'
        )
    inactive_html = ''
    if inactive:
        inactive_html = (
            f'<details class="inactive-players" id="inactive-players">'
            f'<summary>Inactive players ({len(inactive)})</summary>'
            f'{_letter_groups(inactive, "inactive")}</details>'
        )
    team_html=''
    if linking and linking['by_id']:
        items=''.join(
            f'<li>{links.inline_link(slot["full_name"], links.team_href(slot))}</li>'
            for slot in sorted(linking['by_id'].values(), key=lambda slot: slot['full_name'].casefold())
        )
        team_html=f'<section class="section hub-links" id="teams"><h2>Teams</h2><ul class="team-index">{items}</ul><p>{links.inline_link("All teams", "/wnba/teams/")}</p></section>'
    updated=f'<p class="muted small directory-updated">Last updated {esc(timestamp(index.get("checked_at")))}. An inactive player is not on a current roster.</p>'
    filters='<div class="directory-filters js-only"><label for="player-search">Find a player<input type="search" id="player-search" placeholder="Search a player or team" autocomplete="off"></label><label for="active-filter">Show<select id="active-filter"><option value="true" selected>Listed active</option><option value="all">All profiles</option><option value="false">Inactive players</option></select></label></div>'
    count = len(rows)
    # Search sits under the title. Featured names lead, then active players A–Z. Inactive stay collapsed.
    body=f'''<div class="breadcrumbs"><a href="/">Home</a><span>/</span><span>Players</span></div><section class="directory-header player-hub"><p class="eyebrow">Full Court Buckets · The player archive</p><h1>WNBA players.<br><span class="gradient">Past and present.</span></h1><p>{count} profiles. Available statistics from 2008 onward.</p></section>{filters}<p class="small muted" id="result-count" role="status">{count} profiles</p>{featured_html}{_az_jump(_directory_letter(entry.get("name") or "") for entry, _profile in active)}<div class="player-grid" id="active-players">{_letter_groups(active)}</div>{inactive_html}<p id="no-players" hidden>No players match your search.</p>{team_html}{updated}'''
    return document('WNBA Player Stats & Profiles, 2008 Onward | Full Court Buckets','Browse WNBA player profiles, season statistics, team information and recent game logs. Available coverage begins in 2008.','/wnba/',body,include_standings=include_standings,menu=menu)

def redirect_stub(old_route: str, new_route: str, menu) -> str:
    """HTML redirect. GitHub Pages cannot send a server redirect."""
    if not old_route.startswith('/wnba/teams/') or not old_route.endswith('/'):
        raise BuildError('Legacy team address must stay under /wnba/teams/.')
    if not new_route.startswith('/wnba/teams/') or not new_route.endswith('/') or old_route == new_route:
        raise BuildError('Team redirect target is not a different team page.')
    new_url = BASE + new_route
    page = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Moved</title>'
        '<meta name="robots" content="noindex">'
        f'<link rel="canonical" href="{new_url}">'
        f'<meta http-equiv="refresh" content="0;url={new_url}">'
        '<link rel="icon" href="/favicon.svg">'
        f'<script>location.replace({json.dumps(new_url)});</script>'
        '</head><body><main>'
        f'<p>Moved from {esc(old_route)}.</p>'
        f'<p><a href="{esc(new_url)}">Continue</a></p>'
        '</main></body></html>'
    )
    return site_nav.install(page, old_route, menu)


TEAM_CSV: dict = {}
TEAM_EXTRA_CSV: dict = {}

def team_page(slot, include_standings=True, menu=None, stories='', root=None):
    name=slot['full_name']
    route=links.team_href(slot)
    table = load_standings_by_name(root)
    standing = table.get(name) or table.get(slot.get('name') or '')
    conf=f'<p class="muted">{esc(slot["conference"])}.</p>' if slot.get('conference') else ''
    standings_link=f'<p>{links.inline_link("WNBA standings", "/standings/")}</p>' if include_standings else ''
    record = ''
    if standing and isinstance(standing.get('wins'), int) and isinstance(standing.get('losses'), int):
        bits = [f'2026 record: {standing["wins"]}-{standing["losses"]}.']
        rank = standing.get('conferenceRank')
        conference = slot.get('conference') or standing.get('conference') or 'conference'
        if isinstance(rank, int) and not isinstance(rank, bool):
            bits.append(f'Conference rank: {_ordinal(rank)} in the {conference}.')
        seed = standing.get('playoffSeed')
        if isinstance(seed, int) and not isinstance(seed, bool) and 1 <= seed <= 8:
            bits.append(f'Playoff seed: {seed}.')
        else:
            bits.append('Playoff seed: outside the top eight.')
        record = f'<p>{" ".join(bits)}</p>'
    rows = []
    leaders = []
    minute_rows = []
    csv_rows = []
    facts = team_extras.team_facts(root, name)
    dev_tag = ' <abbr class="dev-tag" title="Developmental player">Dev</abbr>'
    for player in slot['players']:
        stats = _roster_stats(root, player, slot.get('id'))
        official = team_extras.roster_facts(facts, player['name'], stats['number'])
        dev = bool(official.get('developmental'))
        draft = team_extras.player_draft(root, name, player['name'])
        csv_rows.append({'name': player['name'], 'slug': player['slug'], 'developmental': dev, 'draft': draft, **stats})
        if isinstance(stats.get('min_raw'), (int, float)) and not isinstance(stats.get('min_raw'), bool):
            minute_rows.append({'name': player['name'], 'slug': player['slug'], **stats})
        rows.append(
            '<tr>'
            f'<td>{_stat_cell(stats["number"])}</td>'
            f'<td class="roster-name">{team_extras.headshot_html(root, player["slug"], player["name"])}'
            f'{links.inline_link(player["name"], "/wnba/"+player["slug"]+"/")}'
            f'{dev_tag if dev else ""}</td>'
            f'<td>{_stat_cell(stats["position"])}</td>'
            + ''.join(f'<td>{cell}</td>' for cell in team_extras.bio_cells(official))
            + f'<td>{team_extras.esc(team_extras.draft_text(draft))}</td>'
            + f'<td>{_stat_cell(stats["pts"])}</td>'
            f'<td>{_stat_cell(stats["reb"])}</td>'
            f'<td>{_stat_cell(stats["ast"])}</td>'
            '</tr>'
        )
        if stats['pts'] is not None or stats['reb'] is not None or stats['ast'] is not None:
            leaders.append({'name': player['name'], 'slug': player['slug'], **stats})
    roster = (
        '<div class="table-scroll" role="region" tabindex="0" aria-label="Current roster">'
        '<table><caption>Current roster. 2026 regular-season per-game averages with this team when a season line is on file. Dev marks a developmental player. Height, age, experience, school or country and draft (year, round, overall pick) as listed on each player\'s WNBA.com page. Drafting team (in brackets) from the WNBA.com draft board or draft results page for that year, matched on year, round and pick; it is the team that made the pick, under its name that year.</caption>'
        '<thead><tr><th scope="col">No.</th><th scope="col">Player</th><th scope="col">Pos</th>'
        '<th scope="col">Ht</th><th scope="col">Age</th><th scope="col">Exp</th><th scope="col">School / country</th><th scope="col">Draft</th>'
        '<th scope="col">PPG</th><th scope="col">RPG</th><th scope="col">APG</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )
    lines = []
    for key, label in (('pts', 'Points'), ('reb', 'Rebounds'), ('ast', 'Assists')):
        scored = [row for row in leaders if row.get(key) is not None]
        if not scored:
            continue
        best = max(float(row[key]) for row in scored)
        tied = [row for row in scored if float(row[key]) == best]
        names = ', '.join(links.inline_link(row['name'], '/wnba/'+row['slug']+'/') for row in tied)
        lines.append(f'<li>{label}: {names} ({tied[0][key]} per game).</li>')
    minute_rows.sort(key=lambda row: (-float(row['min_raw']), row['name'].casefold()))
    chosen = []
    for row in minute_rows:
        if len(chosen) >= 5 and float(row['min_raw']) < float(chosen[-1]['min_raw']):
            break
        chosen.append(row)
    minute_html = ''
    if chosen:
        bits = [
            f'{links.inline_link(row["name"], "/wnba/"+row["slug"]+"/")} ({row["min"]} per game)'
            for row in chosen
        ]
        minute_html = f'<p>Most minutes: {_listed(bits)}.</p>'
    leader_html = ''
    if lines or minute_html:
        list_html = f'<ul class="teammate-list">{"".join(lines)}</ul>' if lines else ''
        leader_html = (
            '<section class="section" id="leaders"><p class="eyebrow">2026 regular season</p>'
            f'<h2>Team leaders</h2>{minute_html}{list_html}</section>'
        )
    count=len(slot['players'])
    import team_season
    top = {}
    for key in ('pts', 'reb', 'ast'):
        scored = [row for row in leaders if row.get(key) is not None]
        if scored:
            top[key] = max(scored, key=lambda row: float(row[key]))
    lead = team_extras.lead_html(root, slot, standing, count)
    key_fact = team_extras.key_fact_html(slot)
    ranks = team_extras.ranks_html(root, slot)
    schedule = team_extras.playoff_html(root, slot)
    franchise = team_extras.franchise_html(root, slot)
    pride = team_extras.pride_community_html(root, slot)
    data_day = team_extras.substantive_day(root, name) or team_extras.standings_day(root) or team_extras.facts_checked(root)
    faq = team_extras.faq_items(root, slot, standing, top, count)
    faq_section = team_extras.faq_html(faq, data_day)
    download = team_extras.download_html(slot, route, data_day) if root is not None else ''
    TEAM_CSV[slot['slug']] = team_extras.roster_csv(slot, csv_rows)
    if root is not None:
        TEAM_EXTRA_CSV[slot['slug']] = {
            team_extras.history_csv_name(slot): team_extras.history_csv(root, slot),
            team_extras.schedule_csv_name(slot): team_extras.schedule_csv(root, slot),
        }
    season_schedule = team_extras.schedule_html(root, slot)
    history = team_extras.history_html(root, slot)
    season = team_season.season_section(root, slot, standing) if root is not None else ''
    coverage = ''
    if root is not None:
        stories = team_season.stories_section(root, slot)
        import team_coverage
        coverage = team_coverage.section_html(root, slot)
    body=f'''<div class="breadcrumbs"><a href="/">Home</a><span aria-hidden="true">/</span><a href="/wnba/teams/">Teams</a><span aria-hidden="true">/</span><span>{esc(name)}</span></div><section class="directory-header"><p class="eyebrow">WNBA team</p><h1>{esc(name)}</h1>{lead}{key_fact}</section><section class="section" id="roster"><p class="eyebrow">Current roster</p><h2>Players</h2>{roster}</section>{leader_html}{ranks}{schedule}{season_schedule}{history}{stories}{season}{franchise}{pride}{faq_section}{download}{conf}{standings_link}<p>{links.inline_link('All teams', '/wnba/teams/')}</p><p>{links.inline_link('All players', '/wnba/')}</p>{coverage}'''
    structured={'@context':'https://schema.org','@graph':[
        {'@type':'SportsTeam','name':name,'url':BASE+route,'sport':'Basketball'},
        {'@type':'BreadcrumbList','itemListElement':[
            {'@type':'ListItem','position':1,'name':'Home','item':BASE+'/'},
            {'@type':'ListItem','position':2,'name':'Teams','item':BASE+'/wnba/teams/'},
            {'@type':'ListItem','position':3,'name':name,'item':BASE+route},
        ]},
    ]}
    faq_node = team_extras.faq_schema(faq, BASE+route)
    if faq_node:
        structured['@graph'].append(faq_node)
    import jsonld_schema
    team_desc = seo_meta.team_description(team_description(slot, standing))
    structured['@graph'].append(jsonld_schema.dataset_node(
        name,
        team_desc,
        BASE + route,
        [
            BASE + route + team_extras.csv_name(slot),
            BASE + route + team_extras.history_csv_name(slot),
            BASE + route + team_extras.schedule_csv_name(slot),
        ],
    ))
    return document(seo_meta.team_title(name), team_desc, route, body, structured, include_standings, menu)

def teams_hub_page(root, linking, include_standings=True, menu=None):
    body, structured, title, description = team_hub.hub_parts(root, linking)
    return document(title, description, team_hub.HUB, body, structured, include_standings, menu)

def _iso_date(raw) -> str:
    text = str(raw or '').strip()
    if not text:
        return ''
    try:
        date = dt.datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        return text[:10] if len(text) >= 10 and text[4] == '-' and text[7] == '-' else ''
    if date.tzinfo is not None:
        date = date.astimezone(ZoneInfo('America/Los_Angeles'))
    return date.date().isoformat()


def _player_lastmod(profile) -> str:
    day = stats_day(profile)
    return day.isoformat() if day else ''


_NOINDEX_RE = re.compile(
    r'<meta\b[^>]*name=["\']robots["\'][^>]*content=["\'][^"\']*noindex|'
    r'<meta\b[^>]*content=["\'][^"\']*noindex[^"\']*["\'][^>]*name=["\']robots["\']',
    re.I,
)
_REFRESH_RE = re.compile(r'http-equiv=["\']refresh["\']', re.I)


def page_indexable(text: str) -> bool:
    if not text or _REFRESH_RE.search(text) or _NOINDEX_RE.search(text):
        return False
    return True


_CANONICAL_RE = re.compile(r'rel="canonical" href="([^"]+)"')
_SITEMAP_SKIP_DIRS = frozenset({'.git', 'automation', 'data', 'images', 'assets', 'node_modules'})
# Search and query-filter URLs are not documents. A player alias or noindexed profile fails page_indexable.
_SITEMAP_SKIP_LOCS = frozenset({'/search/'})


def self_canonical(text: str, loc: str) -> bool:
    match = _CANONICAL_RE.search(text or '')
    if not match or '?' in match.group(1):
        return False
    return match.group(1).rstrip('/') == (BASE + loc).rstrip('/')


def _jsonld_day(text: str) -> str:
    match = re.search(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})', text or '')
    return match.group(1) if match else ''


_UPDATED_LABEL_RE = re.compile(r'Updated ([A-Z][a-z]+)\.?\s+(\d{1,2}),\s+(\d{4})')
_UPDATED_MONTHS = {
    'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
    'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12,
}


def _latest_updated_label(text: str) -> str:
    """Newest 'Updated Mon. D, YYYY' on a page, as YYYY-MM-DD."""
    days = []
    for month_name, day, year in _UPDATED_LABEL_RE.findall(text or ''):
        month = _UPDATED_MONTHS.get(month_name[:3])
        if not month:
            continue
        try:
            days.append(dt.date(int(year), month, int(day)))
        except ValueError:
            continue
    return max(days).isoformat() if days else ''


def discover_indexable_pages(root: Path, files: dict, known: set, fallback: str) -> list:
    """Indexable pages whose canonical is themselves and that the static list has not named yet."""
    found = []
    for path in sorted(root.rglob('index.html')):
        relative = path.relative_to(root).as_posix()
        # Skip the repo data/ tree, not a page that lives at /wnba/data/.
        if Path(relative).parts[:1] and Path(relative).parts[0] in _SITEMAP_SKIP_DIRS:
            continue
        if not relative.endswith('/index.html') and relative != 'index.html':
            continue
        loc = '/' if relative == 'index.html' else '/' + relative[: -len('index.html')]
        if loc in known or loc in _SITEMAP_SKIP_LOCS or '?' in loc:
            continue
        text = _stored_html(root, files, relative)
        if not page_indexable(text) or not self_canonical(text, loc):
            continue
        day = _jsonld_day(text)
        if loc == '/wnba/data/':
            # The hub has no dateModified. Its real last change is the newest
            # "Updated" date printed on the cards.
            day = day or _latest_updated_label(text)
        found.append((loc, day or fallback))
    return found


def _stored_html(root: Path, files: dict, relative: str) -> str:
    if relative in files:
        return files[relative]
    path = root / relative
    if path.is_file():
        return path.read_text(encoding='utf-8')
    return ''


def _sitemap_document(entries: list) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    seen = set()
    for path, lastmod in entries:
        if path in seen:
            continue
        seen.add(path)
        lines.append('  <url>')
        lines.append(f'    <loc>{BASE}{path}</loc>')
        if lastmod:
            lines.append(f'    <lastmod>{lastmod}</lastmod>')
        lines.append('  </url>')
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'


def _sitemap_index() -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path in SITEMAP_INDEX_LOCS:
        lines.append('  <sitemap>')
        lines.append(f'    <loc>{BASE}{path}</loc>')
        lines.append('  </sitemap>')
    lines.append('</sitemapindex>')
    return '\n'.join(lines) + '\n'


INTERNATIONAL_PREFIXES = ('/overseas/', '/national-teams/')


def international_section_html(paths) -> str:
    """The International block of the HTML site map, from the same XML sitemap paths.

    fcb-intl.yml writes this block through intl_sync.ensure_html. The data refresh rebuilds
    sitemap/index.html from scratch, so it has to write the block too; otherwise every refresh
    dropped it and left the 25 links under "Also listed" (2026-12-14, commit d8e2be6e5).
    Overseas pages come first, then national teams, each hub before its children.
    """
    wanted = sorted(
        {path for path in paths if path.startswith(INTERNATIONAL_PREFIXES)},
        key=lambda path: (
            0 if path.startswith('/overseas/') else 1,
            path.count('/') > 2,
            path,
        ),
    )
    if not wanted:
        return ''
    items = ''.join(
        f'<li><a href="{esc(path)}">{esc(path.strip("/").replace("/", " / "))}</a></li>' for path in wanted
    )
    return (
        '<section class="section" id="sitemap-international"><h2>International</h2>'
        f'<ul class="sitemap-list">{items}</ul></section>'
    )


def _sitemap_sections(root: Path, linking: dict, articles: list, player_rows: list, page_rows: list, player_index: dict) -> str:
    """HTML sections in the approved order. Every XML loc is linked, with leftovers appended."""
    page_set = {path for path, _last in page_rows}
    labels = {}

    def link_list(pairs: list[tuple[str, str]]) -> str:
        items = []
        for href, label in pairs:
            if href not in page_set:
                continue
            labels[href] = label
            items.append(f'<li><a href="{esc(href)}">{esc(label)}</a></li>')
        return f'<ul class="sitemap-list">{"".join(items)}</ul>' if items else ''

    main = link_list([
        ('/', 'Home'),
        ('/standings/', 'Standings'),
        ('/news/', 'News'),
        ('/wnba/', 'Players A-Z'),
        ('/wnba/teams/', 'Teams'),
        ('/wnbl/', '2026-27 WNBL'),
        ('/wnbl/players/', 'WNBL players'),
        ('/unrivaled/', 'Unrivaled 2027'),
        ('/unrivaled/schedule/', 'Unrivaled 2027 schedule, TV and streaming'),
        ('/unrivaled/who-is-not-playing/', 'Who is not playing in Unrivaled 2027'),
        ('/wnba/where-to-watch/', 'Where to watch WNBA games'),
        ('/wnba/viewership-attendance/', 'WNBA viewership and attendance'),
        ('/wnba/team-revenue/', 'WNBA team revenue, ranked'),
        ('/wnba/draft-lottery-2027/', '2027 WNBA Draft Lottery'),
        ('/wnba/schedule/', '2027 WNBA schedule: back-to-backs by team'),
        ('/wnba/data/', 'Data and research'),
    ])
    sections = []
    if main:
        sections.append(f'<section class="section" id="sitemap-main"><h2>Main</h2>{main}</section>')

    ranks = {}
    standings_path = root / 'api' / 'wnba-standings'
    if standings_path.is_file():
        try:
            table = json.loads(standings_path.read_text(encoding='utf-8-sig'))
        except (OSError, json.JSONDecodeError):
            table = {}
        for team in table.get('teams') or []:
            if isinstance(team, dict) and team.get('name'):
                ranks[(str(team.get('conference') or ''), team['name'])] = team.get('conferenceRank') or 99
    grouped = {'Eastern Conference': [], 'Western Conference': [], 'Other': []}
    conferences = team_hub.standings_conferences(root)
    for slot in linking['by_id'].values():
        href = links.team_href(slot)
        if href not in page_set:
            continue
        group = team_hub.conference_group(team_hub.conference_label(slot, {}, conferences)) or 'Other'
        grouped.setdefault(group, []).append(slot)
    team_html = []
    for group in ('Eastern Conference', 'Western Conference', 'Other'):
        slots = grouped.get(group) or []
        if not slots:
            continue
        conference_key = 'Eastern' if group.startswith('Eastern') else 'Western' if group.startswith('Western') else ''

        def sort_key(slot, conference_key=conference_key):
            return (ranks.get((conference_key, slot['full_name']), 99), slot['full_name'].casefold())

        slots.sort(key=sort_key)
        pairs = [(links.team_href(slot), slot['full_name']) for slot in slots]
        team_html.append(f'<h3>{esc(group)}</h3>{link_list(pairs)}')
    if team_html:
        sections.append(f'<section class="section" id="sitemap-teams"><h2>Teams</h2>{"".join(team_html)}</section>')

    news_pairs = []
    ordered = sorted(articles, key=lambda article: str(article.get('date') or ''), reverse=True)
    for article in ordered:
        try:
            slug = links.article_slug(article)
        except ValueError:
            continue
        href = f'/news/{slug}/'
        if href not in page_set:
            continue
        news_pairs.append((href, str(article.get('title') or slug)))
    if '/wnba/couples/' in page_set:
        news_pairs.append(('/wnba/couples/', 'WNBA Couples'))
    news = link_list(news_pairs)
    if news:
        sections.append(f'<section class="section" id="sitemap-news"><h2>News</h2>{news}</section>')

    pbp_paths = [path for path in page_set if re.fullmatch(r'/wnba/finals/\d{4}/game-\d+/play-by-play/', path)]
    pbp_paths.sort(key=lambda path: (path.split('/')[3], int(path.split('/')[4].removeprefix('game-'))))
    if pbp_paths:
        pairs = [
            (path, f"{path.split('/')[3]} Finals Game {path.split('/')[4].removeprefix('game-')} play-by-play")
            for path in pbp_paths
        ]
        block = link_list(pairs)
        if block:
            sections.append(f'<section class="section" id="sitemap-pbp"><h2>Finals play-by-play</h2>{block}</section>')

    owner_paths = sorted(path for path in page_set if path.startswith('/wnba/owners/') and path.count('/') == 4)
    if owner_paths:
        pairs = []
        for path in owner_paths:
            text = _stored_html(root, {}, path.strip('/') + '/index.html')
            match = re.search(r'<h1\b[^>]*>(.*?)</h1>', text, re.S)
            label = re.sub(r'<[^>]+>', '', match.group(1) if match else '').strip() or path.strip('/').split('/')[-1]
            pairs.append((path, label))
        block = link_list(pairs)
        if block:
            sections.append(f'<section class="section" id="sitemap-owners"><h2>Owners</h2>{block}</section>')

    names = {}
    for entry in player_index.get('players') or []:
        slug = entry.get('slug')
        if slug:
            names[f'/wnba/{slug}/'] = str(entry.get('name') or slug)
    players = []
    for path, _last in player_rows:
        label = names.get(path) or path.strip('/').split('/')[-1]
        labels[path] = label
        players.append((label, path))
    players.sort(key=lambda item: item[0].casefold())
    by_letter = {}
    for label, path in players:
        letter = next((char.upper() for char in label if char.isalpha()), '#')
        by_letter.setdefault(letter, []).append((path, label))
    if by_letter:
        jump = ''.join(
            f'<a href="#players-{esc(letter.casefold())}">{esc(letter)}</a>'
            for letter in by_letter
        )
        blocks = []
        for letter, rows in by_letter.items():
            items = ''.join(f'<li><a href="{esc(path)}">{esc(label)}</a></li>' for path, label in rows)
            blocks.append(f'<h3 id="players-{esc(letter.casefold())}">{esc(letter)}</h3><ul class="sitemap-list">{items}</ul>')
        sections.append(
            f'<section class="section" id="sitemap-players"><h2>Players A-Z</h2>'
            f'<p class="sitemap-jump">{jump}</p>{"".join(blocks)}</section>'
        )

    about = (
        link_list([
            ('/about/', 'About'),
            ('/how-we-make-full-court-buckets/', 'How we make Full Court Buckets'),
            ('/methods/', 'How we calculate'),
        ])
        + '<h3>Authors</h3>'
        + link_list([
            ('/authors/ryan-moalemi/', 'Ryan Moalemi'),
            ('/authors/ryan-moalemi/ryans-angel-reese-cards/', "Ryan's Angel Reese cards"),
        ])
        + link_list([
            ('/contact/', 'Contact'),
            ('/privacy/', 'Privacy'),
            ('/terms/', 'Terms'),
        ])
    )
    if '<a ' in about:
        sections.append(f'<section class="section" id="sitemap-about"><h2>About FCB</h2>{about}</section>')

    wnbl_names = {}
    wnbl_stats = root / 'data' / 'wnbl' / 'players.json'
    if wnbl_stats.is_file():
        try:
            for item in json.loads(wnbl_stats.read_text(encoding='utf-8')).get('players') or []:
                if item.get('slug') and item.get('name'):
                    wnbl_names[item['slug']] = item['name']
        except (OSError, json.JSONDecodeError):
            wnbl_names = {}
    wnbl_pairs = []
    curated_path = root / 'data' / 'wnbl' / 'players-curated.json'
    if curated_path.is_file():
        try:
            curated_doc = json.loads(curated_path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            curated_doc = {}
        for slug in (curated_doc.get('players') or {}):
            href = f'/wnbl/players/{slug}/'
            if href in page_set:
                wnbl_pairs.append((href, wnbl_names.get(slug) or slug.replace('-', ' ').title()))
    if wnbl_pairs:
        block = link_list(wnbl_pairs)
        if block:
            sections.append(f'<section class="section" id="sitemap-wnbl"><h2>WNBL players</h2>{block}</section>')

    international = international_section_html([path for path, _last in page_rows])
    if international:
        sections.append(international)

    body = ''.join(sections)
    linked = set(re.findall(r'href="([^"]+)"', body))
    missing = []
    for path, _last in list(player_rows) + list(page_rows):
        if path not in linked:
            missing.append(path)
            labels.setdefault(path, 'Site map' if path == '/sitemap/' else path)
    if missing:
        extras = ''.join(f'<li><a href="{esc(path)}">{esc(labels.get(path, path))}</a></li>' for path in missing)
        body += f'<section class="section" id="also-listed"><h2>Also listed</h2><ul class="sitemap-list">{extras}</ul></section>'
    return body


def html_sitemap_page(root: Path, menu, linking: dict, articles: list, player_rows: list, page_rows: list, player_index: dict) -> str:
    sections = _sitemap_sections(root, linking, articles, player_rows, page_rows, player_index)
    body = (
        '<div class="breadcrumbs"><a href="/">Home</a><span>/</span><span>Site map</span></div>'
        '<section class="directory-header"><p class="eyebrow">Full Court Buckets</p>'
        '<h1>Site map</h1>'
        '<p>Every indexable page, taken from the same list as the XML sitemaps.</p></section>'
        + sections
    )
    page = document(
        'Site map | Full Court Buckets',
        'HTML site map of Full Court Buckets: home, standings, news, teams, WNBA players, and about pages.',
        '/sitemap/',
        body,
        {
            '@context': 'https://schema.org',
            '@graph': [
                {
                    '@type': 'WebPage',
                    'name': 'Site map',
                    'url': BASE + '/sitemap/',
                    'description': 'HTML site map of Full Court Buckets: home, standings, news, teams, WNBA players, and about pages.',
                    'isPartOf': {'@type': 'WebSite', 'name': 'Full Court Buckets', 'url': BASE + '/'},
                },
                {
                    '@type': 'BreadcrumbList',
                    'itemListElement': [
                        {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': BASE + '/'},
                        {'@type': 'ListItem', 'position': 2, 'name': 'Site map', 'item': BASE + '/sitemap/'},
                    ],
                },
            ],
        },
        has_standings(root),
        menu,
        robots='index,follow',
    )
    return site_nav.install(page, '/sitemap/', menu)


def missing_data_markdown(root: Path) -> str:
    """Facts the approved Q&As did not use because they are not in the files."""
    lines = [
        '# Missing data',
        '',
        'Approved questions that were skipped, or answered only as far as the files go.',
        'Nothing here was guessed from memory.',
        '',
    ]

    def profile(slug: str) -> dict:
        path = root / 'data' / 'wnba' / 'players' / f'{slug}.json'
        if not path.is_file():
            return {}
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            return {}

    aja = profile('aja-wilson')
    lines.append("## A'ja Wilson")
    lines.append('')
    if aja.get('career_totals_complete') is not True:
        lines.append(
            '- Career points total: `career_totals_complete` is false and the season rows are per-game averages. '
            'Averages were not turned into a career total.'
        )
    plum_faq = root / 'data' / 'wnba' / 'faq' / 'kelsey-plum.json'
    clark_faq = root / 'data' / 'wnba' / 'faq' / 'caitlin-clark.json'
    injury_sources = False
    for path in (plum_faq, clark_faq):
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            continue
        for item in data.get('items') or []:
            if 'injured' in str(item.get('question') or '').casefold() and item.get('sources'):
                injury_sources = True
    if not injury_sources and 'injury' not in json.dumps(aja).casefold():
        lines.append(
            "- Is A'ja Wilson injured?: no injury status is stored on the player file, and the curated FAQ does not ask it."
        )
    lines.append('')
    lines.append('## Kelsey Plum')
    lines.append('')
    plum = profile('kelsey-plum')
    lines.append(
        '- Championships: her player file has no championship field, and the FAQ file has no official citation for a title count. '
        'The question was skipped.'
    )
    games = [game for game in plum.get('recent_completed_games') or [] if isinstance(game, dict)]
    latest = max(games, key=lambda game: str(game.get('date') or '')) if games else None
    if not latest or not isinstance(latest.get('pts'), (int, float)) or isinstance(latest.get('pts'), bool):
        when = (latest or {}).get('date') or 'none on file'
        lines.append(
            f'- Last game points: the newest completed game ({when}) does not have a points total. '
            'The A\'ja Wilson and Caitlin Clark last-game answers are used only when the game table has points. This one was skipped.'
        )
    season_teams = []
    for row in plum.get('season_stats') or []:
        if isinstance(row, dict) and row.get('season_type') == 2:
            team = tname(row.get('team'))
            if team not in season_teams:
                season_teams.append(team)
    current = tname(plum.get('current_team') if isinstance(plum.get('current_team'), dict) else None)
    if season_teams and current and current not in season_teams:
        listed = ', '.join(season_teams)
        lines.append(
            f'- Teams played for: the regular-season rows name only {listed}, while the current team field is {current}. '
            'The FAQ repeats those names and does not add clubs that are not in the file.'
        )
    lines.append('')
    lines.append('## Caitlin Clark')
    lines.append('')
    card_hits = list((root / 'data').glob('*clark*card*')) + list((root / 'content').glob('*clark*card*'))
    if not card_hits:
        lines.append(
            '- Card content: the only card collection on file is `data/reese-cards.json` (Ryan\'s Angel Reese cards). '
            'No Caitlin Clark card page or card count is stored, so no card link was added.'
        )
    lines.append('')
    lines.append('## Team pages')
    lines.append('')
    teams_path = root / 'data' / 'wnba' / 'teams.json'
    coach = False
    if teams_path.is_file():
        try:
            blob = teams_path.read_text(encoding='utf-8').casefold()
        except OSError:
            blob = ''
        coach = 'head coach' in blob or '"owner"' in blob
    if not coach:
        lines.append(
            '- Head coach and owner: `data/wnba/teams.json` has no coach or owner fields, and no official source file is in the repo. '
            'Those fields were not added. Most minutes is a separate line, taken from 2026 regular-season minutes on the roster.'
        )
    lines.append('')
    lines.append('## Standings')
    lines.append('')
    try:
        import build_standings
        _clock, note = build_standings.standings_refresh_clock()
        _length, length_note = ('', '')
        data_path = root / 'api' / 'wnba-standings'
        if data_path.is_file():
            table = json.loads(data_path.read_text(encoding='utf-8-sig'))
            _length, length_note = build_standings.season_length_answer(table)
        if note:
            lines.append(f'- {note}')
        if length_note:
            lines.append(f'- {length_note}')
        if not note and not length_note:
            lines.append('- No standings question was skipped.')
    except Exception as exc:
        lines.append(f'- Standings notes could not be read: {exc}')
    lines.append('')
    return '\n'.join(lines).rstrip() + '\n'


def sitemap_rows(root: Path, files: dict, linking: dict, indexable_players: list, articles: list):
    """One list of indexable players and one list of every other indexable page."""
    newest = ''
    article_dates = {}
    for article in articles:
        try:
            slug = links.article_slug(article)
        except ValueError:
            continue
        day = _iso_date(article.get('date'))
        article_dates[slug] = day
        if day > newest:
            newest = day
    standings_day = ''
    data_path = root / 'api' / 'wnba-standings'
    if data_path.is_file():
        try:
            payload = json.loads(data_path.read_text(encoding='utf-8-sig'))
        except (OSError, json.JSONDecodeError):
            payload = {}
        standings_day = links.standings_page_day(payload) if payload else ''
    players = []
    pages = []

    def add_page(relative, loc, lastmod):
        # The HTML sitemap is written from these rows, so it cannot be read yet.
        if loc == '/sitemap/':
            pages.append((loc, lastmod or newest))
            return
        if not page_indexable(_stored_html(root, files, relative)):
            return
        pages.append((loc, lastmod or newest))

    for slug, lastmod in indexable_players:
        relative = f'wnba/{slug}/index.html'
        if page_indexable(_stored_html(root, files, relative)):
            players.append((f'/wnba/{slug}/', lastmod or newest))
    static = [
        ('index.html', '/'),
        ('about/index.html', '/about/'),
        ('how-we-make-full-court-buckets/index.html', '/how-we-make-full-court-buckets/'),
        ('methods/index.html', '/methods/'),
        ('contact/index.html', '/contact/'),
        ('privacy/index.html', '/privacy/'),
        ('terms/index.html', '/terms/'),
        ('wnba/index.html', '/wnba/'),
        ('news/index.html', '/news/'),
        ('authors/ryan-moalemi/index.html', '/authors/ryan-moalemi/'),
        ('authors/ryan-moalemi/ryans-angel-reese-cards/index.html', '/authors/ryan-moalemi/ryans-angel-reese-cards/'),
        ('standings/index.html', '/standings/'),
        ('wnba/teams/index.html', '/wnba/teams/'),
        ('wnba/couples/index.html', '/wnba/couples/'),
        ('wnba/owners/index.html', '/wnba/owners/'),
        ('wnba/where-to-watch/index.html', '/wnba/where-to-watch/'),
        ('wnba/viewership-attendance/index.html', '/wnba/viewership-attendance/'),
        ('wnba/team-revenue/index.html', '/wnba/team-revenue/'),
        ('wnba/draft-lottery-2027/index.html', '/wnba/draft-lottery-2027/'),
        ('sitemap/index.html', '/sitemap/'),
        ('wnba/finals/2026/game-1/play-by-play/index.html', '/wnba/finals/2026/game-1/play-by-play/'),
        ('wnba/finals/2026/game-2/play-by-play/index.html', '/wnba/finals/2026/game-2/play-by-play/'),
    ]
    collection_route = '/authors/ryan-moalemi/ryans-angel-reese-cards/'
    collection_day = ''
    collection_file = root / 'data' / 'reese-cards.json'
    if collection_file.is_file():
        import build_reese_cards
        collection_day = build_reese_cards.value_as_of(root)
    for relative, loc in static:
        if loc == '/standings/':
            lastmod = standings_day
        elif loc == collection_route and collection_day:
            lastmod = collection_day
        else:
            lastmod = newest
        add_page(relative, loc, lastmod)
    for slot in linking['by_id'].values():
        add_page('wnba/teams/' + slot['slug'] + '/index.html', links.team_href(slot), newest)
    for slug, day in article_dates.items():
        add_page(f'news/{slug}/index.html', f'/news/{slug}/', day or newest)
    known = {loc for loc, _last in pages} | {loc for loc, _last in players}
    pages.extend(discover_indexable_pages(root, files, known, newest))
    players.sort()
    pages.sort()
    return players, pages


def contextual_link_count(page: str) -> int:
    """Auto player links. The collection callout is one fixed link, not part of that budget."""
    return page.count('class="inline-link"') - page.count('class="reese-cards-link"')


def build(root: Path):
    publish_adu_redirects(root)
    data=root/'data/wnba'
    index=json.loads((data/'players-index.json').read_text())
    status=json.loads((data/'status.json').read_text())
    if status.get('status')!='ok' or not index.get('players'):
        raise BuildError('No successful nonempty import is available.')
    import playoff_boxes
    try:
        playoff_boxes.require_counts(root)
    except RuntimeError as exc:
        raise BuildError(str(exc)) from None
    published_players=[p for p in index['players'] if p.get('id') not in DUPLICATE_PLAYER_IDS]
    published_index={**index, 'players': published_players}
    linking=links.catalog_from_index(published_index)
    menu=site_nav.build_menu(root, site_nav.planned_paths(root, published_index, linking))
    import heal_stat_text
    files={}; ids=set(); slugs=set(); indexable_players=[]; held=[]
    for entry in index['players']:
        slug=entry.get('slug','')
        if not SLUG.fullmatch(slug) or slug in slugs or entry.get('id') in ids:
            raise BuildError('Unsafe, missing, or duplicate identity in directory.')
        slugs.add(slug); ids.add(entry['id'])
        profile=json.loads((data/'players'/f'{slug}.json').read_text())
        validate(profile,slug)
        if profile['player']['id']!=entry['id']:
            raise BuildError('Profile does not match its directory identity.')
        if entry.get('id') in DUPLICATE_PLAYER_IDS:
            target=DUPLICATE_PLAYER_IDS[entry['id']]
            if target == slug or not SLUG.fullmatch(str(target)):
                raise BuildError('Duplicate player map does not point at a different slug.')
            files[f'wnba/{slug}/index.html']=links.permanent_redirect(f'{BASE}/wnba/{target}/')
            continue
        relative=f'wnba/{slug}/index.html'
        previous_path=root/relative
        previous=previous_path.read_text(encoding='utf-8') if previous_path.is_file() else ''
        try:
            page=profile_page(profile, root, linking, menu)
        except BuildError as exc:
            # A bad FAQ, meta description, or schema on one player must not stop every other page.
            if not heal_stat_text.is_stat_text_failure(exc):
                raise
            held.append(heal_stat_text.needs_fix_issue(slug, [str(exc)]))
            if not previous:
                continue
            page=previous
        else:
            if contextual_link_count(page) > links.MAX_PLAYER_LINKS:
                raise BuildError(f'Too many contextual links on {slug}.')
            outcome=heal_stat_text.heal_page(profile, page, root, previous=previous or None)
            if outcome.action=='kept':
                held.append(heal_stat_text.needs_fix_issue(slug, outcome.mismatches))
                if not previous:
                    continue
                page=previous
            else:
                page=outcome.html
        require_flagged_season_gap(profile, page, root)
        files[relative]=page
        if player_indexable(profile, root):
            indexable_players.append((slug, _player_lastmod(profile)))
    published_names={}
    for entry in published_players:
        published_names.setdefault(str(entry.get('name') or '').casefold(), []).append(entry['slug'])
    published_slugs={entry['slug'] for entry in published_players}
    wnba_dir=root/'wnba'
    if wnba_dir.is_dir():
        for child in sorted(wnba_dir.iterdir(), key=lambda path: path.name):
            if not child.is_dir() or child.name in SKIP_PLAYER_DIRS or child.name in slugs:
                continue
            if not (child/'index.html').is_file():
                continue
            html_text=(child/'index.html').read_text(encoding='utf-8')
            target=orphan_player_target(child.name, html_text, published_names, published_slugs)
            files[f'wnba/{child.name}/index.html']=links.permanent_redirect(target)
    include_standings=(root/'standings'/'index.html').is_file()
    import team_season
    for slot in linking['by_id'].values():
        relative = f'wnba/teams/{slot["slug"]}/index.html'
        page = team_page(slot, include_standings, menu, links.team_news_html(root, slot['slug']), root)
        previous_path = root / relative
        if previous_path.is_file():
            page = team_season.keep_published_photo(
                previous_path.read_text(encoding='utf-8'), page,
            )
        files[relative] = page
        if slot['slug'] in TEAM_CSV:
            files[f'wnba/teams/{slot["slug"]}/{team_extras.csv_name(slot)}'] = TEAM_CSV[slot['slug']]
        for extra_name, extra_text in (TEAM_EXTRA_CSV.get(slot['slug']) or {}).items():
            files[f'wnba/teams/{slot["slug"]}/{extra_name}'] = extra_text
    for team_id, old_slug in team_names.LEGACY_SLUGS.items():
        slot = linking['by_id'].get(team_id)
        if not slot or slot['slug'] == old_slug:
            continue
        old_route = f'/wnba/teams/{old_slug}/'
        files[f'wnba/teams/{old_slug}/index.html'] = redirect_stub(old_route, links.team_href(slot), menu)
    files['wnba/index.html']=directory_page(index, linking, include_standings, menu, root)
    if linking['by_id']:
        files['wnba/teams/index.html']=teams_hub_page(root, linking, include_standings, menu)
    for name in ('players.css','players.js'):
        files['wnba/assets/'+name]=(root/'automation'/name).read_text()
    files['assets/site-nav.css']=site_nav.CSS_TEXT
    files['assets/site-nav.js']=site_nav.JS_TEXT
    homepage=root/'index.html'
    if homepage.exists():
        original=homepage.read_text()
        if 'Full Court Buckets' not in original:
            raise BuildError('Homepage safety check failed; not changing navigation.')
        text=site_nav.install(
            links.apply_homepage(original, links.load_articles(root), homepage_rail.load_rail(root, original), pin=links.load_new_bar_pin(root)),
            '/',
            menu,
        )
        if text != original:
            files['index.html']=text
    phrases=links.article_phrases(published_index, linking)
    frozen_pages={f'news/{slug}/index.html' for slug in links.FROZEN_ARTICLE_SLUGS}
    for relative, content in links.assemble_news_pages(root).items():
        if links.is_redirect_html(content):
            files[relative]=content
            continue
        if relative in frozen_pages:
            files[relative]=content
            continue
        current=page_url(Path(relative))
        if relative not in links.GENERATED_LISTING_PAGES:
            content=links.ensure_footer_hubs(links.link_copy(content, phrases))
        files[relative]=site_nav.install(content, current, menu)
    standings_path=root/'standings'/'index.html'
    standings_data=root/'api'/'wnba-standings'
    if standings_path.is_file() and standings_data.is_file():
        import build_standings
        table=json.loads(standings_data.read_text(encoding='utf-8-sig'))
        rendered=build_standings.render_page(root, table)
        files['standings/index.html']=site_nav.install(
            links.apply_standings(rendered, linking, table),
            '/standings/',
            menu,
        )
    elif standings_path.is_file():
        original=standings_path.read_text(encoding='utf-8')
        updated=site_nav.install(original, '/standings/', menu)
        if updated != original:
            files['standings/index.html']=updated
    for relative in ('about/index.html','contact/index.html','privacy/index.html','terms/index.html','how-we-make-full-court-buckets/index.html'):
        path=root/relative
        if not path.is_file():
            continue
        original=path.read_text(encoding='utf-8')
        updated=site_nav.install(links.apply_known_page_links(original, relative), page_url(Path(relative)), menu)
        if updated != original:
            files[relative]=updated
    import build_reese_cards
    collection_page = build_reese_cards.render_page(root, menu)
    if collection_page:
        files[build_reese_cards.RELATIVE] = collection_page
    files.update(links.legacy_player_redirect_files(links.wnba_player_slugs(root, files)))
    for relative in REMOVED_ADU_PATHS:
        files[relative] = adu_redirect_html(relative)
    files.update(site_nav.install_tree(root, menu, set(files)))
    owners_page = root / 'wnba' / 'owners' / 'index.html'
    if owners_page.is_file():
        # The owners table is generated from its dataset (test_owners_page compares
        # byte for byte); re-render it instead of patching the committed copy.
        import build_owners
        owners_data = build_owners.load()
        files['wnba/owners/index.html'] = build_owners.render(owners_data, build_owners.stats(owners_data))
    report={'status':'ok','profile_count':len(slugs),'team_page_count':len(linking['by_id']),'data_checked_at':index.get('checked_at'), 'source':STATS_SOURCE,'coverage_start':2008,'complete_career_totals':False,'news_connected':False,'transactions_connected':False,'directory':'/wnba/'}
    files['data/wnba/site-build.json']=json.dumps(report,indent=2)+'\n'
    articles=links.load_articles(root)
    frozen_pages={f'news/{slug}/index.html' for slug in links.FROZEN_ARTICLE_SLUGS}
    for relative, content in list(files.items()):
        if relative.endswith('.html') and relative not in REMOVED_ADU_PATHS and relative not in frozen_pages:
            files[relative]=links.rewrite_legacy_article_urls(content, articles)
    for relative, content in list(files.items()):
        # Every generated page advertises the feed; redirect stubs are left untouched.
        if relative.endswith('.html') and relative not in REMOVED_ADU_PATHS:
            files[relative] = rss_feed.ensure_link(content)
    for relative, content in list(files.items()):
        # Profiles, team pages and the directory are rendered from templates that
        # never pass through site_nav.install(); give them the same shared head
        # assets (favicons, Barlow/Inter, Now bar, search thumbnails) so a data
        # refresh cannot publish pages that drift from the rest of the site.
        if (relative.endswith('.html') and relative not in REMOVED_ADU_PATHS
                and relative not in frozen_pages and '<header class="site-header"' in content
                and not links.is_redirect_html(content)):
            files[relative] = site_nav.ensure_assets(content)
    _apply_seo_meta(root, files, frozen_pages)
    for relative in REMOVED_ADU_PATHS:
        files[relative] = adu_redirect_html(relative)
    player_rows, page_rows = sitemap_rows(root, files, linking, indexable_players, articles)
    files['player-sitemap.xml'] = _sitemap_document(player_rows)
    files['pages-sitemap.xml'] = _sitemap_document(page_rows)
    files['sitemap.xml'] = _sitemap_index()
    files['feed.xml'] = rss_feed.feed_document(root, articles)
    files['sitemap/index.html'] = html_sitemap_page(root, menu, linking, articles, player_rows, page_rows, published_index)
    files['docs/missing-data.md'] = missing_data_markdown(root)
    files['robots.txt'] = ROBOTS_TXT
    files['search-index.json'] = site_nav.search_index_document(root, files)
    links.verify_hrefs(root, files)
    # All profiles are validated and rendered before any existing page is replaced.
    changes=0
    for relative,content in files.items():
        reject_removed_adu(relative, content)
        if 'balldontlie' in content.casefold():
            raise BuildError('Refusing to publish a file that names the data vendor: '+relative)
        path=root/relative
        if path.exists() and path.read_text()==content:
            continue
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary=path.with_suffix(path.suffix+'.tmp')
        temporary.write_text(content)
        temporary.replace(path)
        changes+=1
    if held:
        print(f'Held {len(held)} player page(s) on the last published copy.')
        heal_stat_text.file_needs_fix_issues(held)
    print(f'Built {len(slugs)} static player profiles and directory; {changes} files changed.')
    return len(slugs)

def refresh_published_news(root: Path | None = None) -> int:
    """Move posts to /news/<slug>/ and retarget links without rebuilding player profiles."""
    root = root or Path(__file__).resolve().parents[1]
    publish_adu_redirects(root)
    index = json.loads((root / 'data/wnba/players-index.json').read_text(encoding='utf-8'))
    linking = links.catalog_from_index(index)
    menu = site_nav.build_menu(root, site_nav.planned_paths(root, index, linking))
    phrases = links.article_phrases(index, linking)
    files: dict[str, str] = {}
    frozen_pages = {f'news/{slug}/index.html' for slug in links.FROZEN_ARTICLE_SLUGS}
    for relative, content in links.assemble_news_pages(root).items():
        if links.is_redirect_html(content):
            files[relative] = content
            continue
        if relative in frozen_pages:
            files[relative] = content
            continue
        current = page_url(Path(relative))
        if relative not in links.GENERATED_LISTING_PAGES:
            content = links.ensure_footer_hubs(links.link_copy(content, phrases))
        files[relative] = site_nav.install(content, current, menu)
    homepage = root / 'index.html'
    if homepage.is_file():
        homepage_text = homepage.read_text(encoding='utf-8')
        files['index.html'] = site_nav.install(
            links.apply_homepage(
                homepage_text,
                links.load_articles(root),
                homepage_rail.load_rail(root, homepage_text),
                pin=links.load_new_bar_pin(root),
            ),
            '/',
            menu,
        )
    articles = links.load_articles(root)
    for name in ('sitemap.xml', 'pages-sitemap.xml'):
        path = root / name
        if path.is_file():
            files[name] = links.sync_news_sitemap(path.read_text(encoding='utf-8'), articles)
    from link_graph import iter_html
    for path in iter_html(root):
        rel = path.relative_to(root).as_posix()
        if rel in files:
            continue
        original = path.read_text(encoding='utf-8')
        if links.is_redirect_html(original) and 'site-footer' not in original:
            continue
        updated = site_nav.install(
            links.rewrite_legacy_article_urls(original, articles),
            page_url(path.relative_to(root)),
            menu,
        )
        if updated != original:
            files[rel] = updated
    for relative, content in list(files.items()):
        if str(relative).endswith('.html'):
            files[relative] = links.rewrite_legacy_article_urls(content, articles)
    _apply_seo_meta(root, files, {f'news/{slug}/index.html' for slug in links.FROZEN_ARTICLE_SLUGS})
    files['search-index.json'] = site_nav.search_index_document(root, files)
    changes = 0
    for relative, content in files.items():
        reject_removed_adu(relative, content)
        path = root / relative
        if path.exists() and path.read_text(encoding='utf-8') == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        changes += 1
    import team_coverage
    changes += team_coverage.refresh(root)
    print(f'Published news paths; {changes} files changed.')
    return changes


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args()
    build(args.root)
