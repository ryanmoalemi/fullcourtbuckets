#!/usr/bin/env python3
"""Unrivaled Season 3 (2027) section: /unrivaled/, /unrivaled/schedule/, /unrivaled/who-is-not-playing/.

Data lives in data/unrivaled/ (schedule.json, absences.json) and the Season 3
roster CSV from /news/unrivaled-season-3-rosters/data/. Update the data, then
run `python automation/unrivaled_pages.py`. The script rewrites the three pages,
the CC0 downloads in /unrivaled/data/, the main menu on every page, both
sitemaps and the search index.

House rules this file enforces:
- Every game line reads "TV: X. Streaming: Y." TV is "not yet announced" on the
  March 5 flex games until each game is assigned to a session. Other games use
  the night channel on the official schedule.
- No em dashes anywhere in the output.
- No ticket affiliate links and no betting content.
- Every player is linked to her /wnba/<slug>/ page on first mention.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

BASE = 'https://fullcourtbuckets.com'
SUFFIX = ' | Full Court Buckets'
EM_DASHES = ('\u2014', '&mdash;', '&#8212;', '&#x2014;')
DATA_DIR = ROOT / 'data' / 'unrivaled'
ROSTER_CSV = ROOT / 'news' / 'unrivaled-season-3-rosters' / 'data' / 'unrivaled-season-3-players.csv'
ROSTER_ARTICLE = '/news/unrivaled-season-3-rosters/'
HUB = '/unrivaled/'
SCHEDULE = '/unrivaled/schedule/'
ABSENCES = '/unrivaled/who-is-not-playing/'
DOWNLOADS = '/unrivaled/data/'
SCHEDULE_CSV = 'unrivaled-2027-schedule.csv'
SCHEDULE_ICS = 'unrivaled-2027-schedule.ics'
ABSENCES_CSV = 'unrivaled-2027-who-is-not-playing.csv'
DICTIONARY = 'data-dictionary.txt'
CSS_HREF = '/unrivaled/assets/unrivaled.css'
CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'
CORRECTIONS = 'hello@fullcourtbuckets.com'
ET = ZoneInfo('America/New_York')
CLUB_ORDER = ('Breeze', 'Hive', 'Laces', 'Lunar Owls', 'Mist', 'Phantom', 'Rose', 'Vinyl')
TV_UNANNOUNCED = 'not announced yet'
TV_FLEX = 'not yet announced'
NUMBER_WORDS = {
    1: 'One', 2: 'Two', 3: 'Three', 4: 'Four', 5: 'Five', 6: 'Six', 7: 'Seven', 8: 'Eight', 9: 'Nine', 10: 'Ten',
    22: 'Twenty-two', 30: 'Thirty', 52: 'Fifty-two', 56: 'Fifty-six',
}


def count_word(n: int) -> str:
    return NUMBER_WORDS.get(n, str(n))
ROSTER_RELEASE = 'https://www.unrivaled.basketball/news/unrivaled-announces-2027-club-rosters-j51bz0hxvcux'
MATCHUPS_RELEASE = 'https://www.unrivaled.basketball/news/unrivaled-reveals-season-three-matchups-and-clubs-competing-in-tour-stops-ftugcxnvnpa7'
OFFICIAL_SITE = 'https://www.unrivaled.basketball/'
TICKETS_OFFICIAL = 'https://www.unrivaled.basketball/schedule'
LAUNCH_RELEASE = 'https://www.unrivaled.basketball/news/unrivaled-announces-rosters-and-coaches-for-all-six-clubs-and-releases-schedule-for-inaugural-2025-season-5a17djrnlu12'
CBS_RULES = 'https://www.cbssports.com/wnba/news/what-are-the-rules-of-the-new-unrivaled-basketball-league-how-the-3-on-3-games-will-work/'
ARENA_PAGE = 'https://www.unrivaled.basketball/arena'
PLAYOFFS_2026 = 'https://www.unrivaled.basketball/playoffs/2026'
PLAYOFF_PREVIEW_2026 = 'https://www.unrivaled.basketball/news/win-or-go-home-breaking-down-the-2026-unrivaled-playoffs-36j35xxr0q51'
TNT_2026 = 'https://www.unrivaled.basketball/news/unrivaled-tnt-sports-announce-schedule-for-2026-season-fourth-night-expansion-on-tnt-sports-networks-bpn6m5geqrzf'
BR_DEC8 = 'https://bleacherreport.com/articles/25541053-unrivaled-and-tnt-sports-announce-2027-regular-season-schedule'
CC_BY_SA = 'https://creativecommons.org/licenses/by-sa/4.0/'
COACHES = {
    'Breeze': 'Jarell Christian',
    'Hive': 'Barb Turner',
    'Laces': 'Andrew Wade',
    'Lunar Owls': 'Pokey Chatman',
    'Mist': "Zach O'Brien",
    'Phantom': 'Roneeka Hodges',
    'Rose': 'Nola Henry',
    'Vinyl': 'Teresa Weatherspoon',
}

# Hero images: the hub uses a photographed player. The other two pages stay line art
# from automation/unrivaled_heroes.py.
HERO_DIR = 'images/unrivaled'
HEROES = {
    HUB: ('hub', 'Chelsea Gray in a USA jersey. She plays for Rose in Unrivaled 2027.'),
    SCHEDULE: ('schedule', 'The Unrivaled Basketball shield logo beside a grid of 56 squares, one for each Season 3 game, with the fifty-two games that have a confirmed TV channel filled in'),
    ABSENCES: ('who-is-not-playing', 'The Unrivaled Basketball shield logo lit by a spotlight above a row of 12 empty circles, one for each notable WNBA player who is not playing in Season 3'),
}
HERO_CREDIT = 'Graphic by Full Court Buckets. The Unrivaled name and shield are trademarks of Unrivaled Basketball.'


def esc(value) -> str:
    return html.escape('' if value is None else str(value), quote=True)


def assert_no_em_dash(text: str, where: str) -> None:
    for dash in EM_DASHES:
        if dash in text:
            raise RuntimeError(f'Em dash in {where}')


def page_title(base: str) -> str:
    import seo_meta
    title = base + SUFFIX if seo_meta.title_ok(base + SUFFIX) else base
    if not seo_meta.title_ok(title):
        raise RuntimeError(f'Title length {len(title)}: {title}')
    assert_no_em_dash(title, 'title')
    return title


def page_desc(text: str) -> str:
    import seo_meta
    text = ' '.join(text.split())
    if not seo_meta.desc_ok(text):
        raise RuntimeError(f'Description is {len(text)} characters: {text}')
    assert_no_em_dash(text, 'description')
    return text


def ext(href: str, label: str) -> str:
    return f'<a href="{esc(href)}" target="_blank" rel="noopener">{esc(label)}</a>'


def day_label(iso: str, weekday: bool = True) -> str:
    d = datetime.strptime(iso, '%Y-%m-%d')
    month = d.strftime('%b')
    month = month if month == 'May' else month + '.'
    if d.month == 6:
        month = 'June'
    if d.month == 7:
        month = 'July'
    if d.month == 3:
        month = 'March'
    if d.month == 4:
        month = 'April'
    text = f'{month} {d.day}, {d.year}'
    if weekday:
        text = d.strftime('%a') + '., ' + text
    return text


def short_day(iso: str) -> str:
    d = datetime.strptime(iso, '%Y-%m-%d')
    month = {1: 'Jan.', 2: 'Feb.', 3: 'March'}.get(d.month, d.strftime('%b'))
    return f'{d.strftime("%a")}., {month} {d.day}'


def crumbs(items: list[tuple[str, str]]) -> str:
    bits = [f'<a href="{esc(href)}">{esc(name)}</a>' for name, href in items[:-1]]
    bits.append(f'<span aria-current="page">{esc(items[-1][0])}</span>')
    return '<nav class="breadcrumbs" aria-label="Breadcrumb">' + '<span aria-hidden="true">/</span>'.join(bits) + '</nav>'


def breadcrumb_ld(items: list[tuple[str, str]]) -> dict:
    return {
        '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': i, 'name': name, 'item': BASE + href}
            for i, (name, href) in enumerate(items, start=1)
        ],
    }


# ----------------------------------------------------------------- data

def load_schedule(root: Path = ROOT) -> dict:
    return json.loads((root / 'data' / 'unrivaled' / 'schedule.json').read_text(encoding='utf-8'))


def load_absences(root: Path = ROOT) -> dict:
    return json.loads((root / 'data' / 'unrivaled' / 'absences.json').read_text(encoding='utf-8'))


def load_roster(root: Path = ROOT) -> list[dict]:
    path = root / 'news' / 'unrivaled-season-3-rosters' / 'data' / 'unrivaled-season-3-players.csv'
    with path.open(encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


def player_slugs(root: Path = ROOT) -> dict[str, str]:
    """Display name to FCB slug, from the players index. Only real /wnba/ pages."""
    path = root / 'data' / 'wnba' / 'players-index.json'
    names = {}
    if path.is_file():
        for entry in json.loads(path.read_text(encoding='utf-8')).get('players') or []:
            if entry.get('slug') and entry.get('name'):
                names.setdefault(entry['name'], entry['slug'])
    return names


class Linker:
    """Links a player to /wnba/<slug>/ the first time a page names her."""

    def __init__(self, root: Path, extra: dict[str, str] | None = None):
        self.root = root
        self.slugs = player_slugs(root)
        self.slugs.update(extra or {})
        self.seen: set[str] = set()

    def href(self, name: str) -> str | None:
        slug = self.slugs.get(name)
        if not slug:
            return None
        if not (self.root / 'wnba' / slug / 'index.html').is_file():
            return None
        return f'/wnba/{slug}/'

    def __call__(self, name: str) -> str:
        href = self.href(name)
        if href and name not in self.seen:
            self.seen.add(name)
            return f'<a href="{href}">{esc(name)}</a>'
        return esc(name)


def roster_slugs(rows: list[dict]) -> dict[str, str]:
    out = {}
    for row in rows:
        page = (row.get('fcb_player_page') or '').strip('/')
        if page.startswith('wnba/'):
            out[row['player']] = page.split('/', 1)[1]
    return out


def tv_label(game: dict) -> str:
    if game.get('tv'):
        return game['tv']
    if game.get('flex'):
        return TV_FLEX
    return TV_UNANNOUNCED


def watch_line(game: dict) -> str:
    """House format. Never a network alone, never an unverified channel."""
    tv = tv_label(game)
    stream = game.get('stream') or TV_UNANNOUNCED
    if game.get('tv') and not game.get('tv_source'):
        raise RuntimeError(f'TV channel without an official source: {game}')
    return f'TV: {tv}. Streaming: {stream}.'


def one_on_one_watch(night: dict) -> str:
    tv = night.get('tv') or TV_UNANNOUNCED
    stream = night.get('stream') or 'HBO Max'
    if night.get('tv') and not night.get('tv_source'):
        raise RuntimeError(f'1-on-1 TV channel without an official source: {night}')
    return f'TV: {tv}. Streaming: {stream}.'


def tip_text(game: dict) -> str:
    if not game.get('tip_et'):
        return 'Time set closer to the night'
    return f'{game["tip_et"]} ET'


def game_start_utc(game: dict) -> datetime | None:
    if not game.get('tip_et'):
        return None
    local = datetime.strptime(f'{game["date"]} {game["tip_et"]}', '%Y-%m-%d %I:%M %p').replace(tzinfo=ET)
    return local.astimezone(timezone.utc)


def club_players(roster: list[dict]) -> dict[str, list[dict]]:
    clubs = {club: [] for club in CLUB_ORDER}
    for row in roster:
        clubs.setdefault(row['unrivaled_club'], []).append(row)
    return clubs


def wnba_teams_by_club(roster: list[dict]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for row in roster:
        out.setdefault(row['unrivaled_club'], set()).add(row['wnba_team_2026'])
    return out


# ----------------------------------------------------------------- shared blocks

def byline(updated: str) -> str:
    import internal_links as links
    return (
        '<div class="byline-row article">'
        f'{links.BYLINE_HTML}'
        '<span class="byline-sep" aria-hidden="true">|</span>'
        f'<time class="article-date" datetime="{esc(updated)}">Updated {esc(day_label(updated, weekday=False))}</time>'
        '</div>'
    )


def how_made() -> str:
    import internal_links as links
    return f'<p class="unr-note how-made">{links.HOW_MADE_OTHER} <a href="/how-we-make-full-court-buckets/">How we make Full Court Buckets</a></p>'


def downloads_block() -> str:
    return (
        '<section class="section" id="downloads"><h2>Data and downloads</h2>'
        '<p>Free to use and republish under '
        f'{ext(CC0, "CC0")}. Please link back to the page you used.</p>'
        '<ul class="unr-downloads">'
        f'<li><a href="{DOWNLOADS}{SCHEDULE_CSV}" download>Season 3 schedule (CSV)</a>: 56 games, tip times, venue, TV and streaming, with a source per row.</li>'
        f'<li><a href="{DOWNLOADS}{SCHEDULE_ICS}" download>Season 3 schedule (calendar, .ics)</a>: add every game to Google Calendar, Apple Calendar or Outlook.</li>'
        f'<li><a href="{DOWNLOADS}{ABSENCES_CSV}" download>Who is not playing (CSV)</a>: status, reason as stated by the source, source link and date.</li>'
        f'<li><a href="{DOWNLOADS}{DICTIONARY}" download>Data dictionary (TXT)</a>: what each column means.</li>'
        f'<li><a href="{ROSTER_ARTICLE}data/unrivaled-season-3-players.csv" download>All 48 rostered players (CSV)</a>: from our roster story.</li>'
        '</ul>'
        f'<p class="unr-note">Corrections: <a href="mailto:{CORRECTIONS}">{CORRECTIONS}</a>.</p>'
        '</section>'
    )


def dataset_ld(name: str, description: str, route: str, files: list[str], updated: str) -> dict:
    return {
        '@type': 'Dataset',
        'name': name,
        'description': description,
        'url': BASE + route,
        'license': CC0,
        'isAccessibleForFree': True,
        'dateModified': updated,
        'creator': {'@type': 'Organization', 'name': 'Full Court Buckets', 'url': BASE + '/'},
        'distribution': [
            {
                '@type': 'DataDownload',
                'encodingFormat': 'text/calendar' if f.endswith('.ics') else 'text/csv',
                'contentUrl': BASE + DOWNLOADS + f,
            }
            for f in files
        ],
    }


def schedule_table(games: list[dict], roster: list[dict]) -> str:
    """Filterable 56-game table. Same markup on the hub and the schedule page."""
    teams_by_club = wnba_teams_by_club(roster)
    all_teams = sorted({row['wnba_team_2026'] for row in roster})
    rows = []
    for g in games:
        teams = sorted(teams_by_club.get(g['club_a'], set()) | teams_by_club.get(g['club_b'], set()))
        tags = []
        if g['tour_stop']:
            tags.append('<span class="tag">Tour stop</span>')
        if g.get('night'):
            tags.append(f'<span class="tag">{esc(g["night"])}</span>')
        tip = esc(tip_text(g))
        pt = esc(g['tip_pt'] + ' PT') if g.get('tip_pt') else ''
        local = f'<br>{esc(g["tip_local"])} local' if g.get('tip_local') else ''
        source_links = [ext(g['source'], 'Schedule')]
        if g.get('tv_source') and g.get('tv_source') != g.get('source'):
            source_links.append(ext(g['tv_source'], 'TV release'))
        elif g.get('tv_source'):
            source_links.append(ext(g['tv_source'], 'Official schedule'))
        rows.append(
            f'<tr data-clubs="{esc(g["club_a"])}|{esc(g["club_b"])}" data-teams="{esc("|".join(teams))}">'
            f'<th scope="row">{esc(short_day(g["date"]))}</th>'
            f'<td>{tip}{"<br>" + pt if pt else ""}{local}</td>'
            f'<td><b>{esc(g["club_a"])} vs. {esc(g["club_b"])}</b>{"<br>" + " ".join(tags) if tags else ""}</td>'
            f'<td>{esc(g["arena"])}, {esc(g["city"])}</td>'
            f'<td>{esc(watch_line(g))}</td>'
            f'<td>{" · ".join(source_links)}</td></tr>'
        )
    club_opts = ''.join(f'<option value="{esc(c)}">{esc(c)}</option>' for c in CLUB_ORDER)
    team_opts = ''.join(f'<option value="{esc(t)}">{esc(t)}</option>' for t in all_teams)
    return (
        '<form class="unr-filters" id="unr-filters" aria-label="Filter the schedule">'
        f'<label>Club<select id="unr-club"><option value="">All eight clubs</option>{club_opts}</select></label>'
        f'<label>WNBA team<select id="unr-team"><option value="">All WNBA teams</option>{team_opts}</select></label>'
        '</form><p class="unr-note" id="unr-count" role="status">Showing all 56 games.</p>'
        '<div class="table-scroll" role="region" aria-label="Unrivaled Season 3 schedule" tabindex="0"><table class="unr-table" id="unr-schedule">'
        '<caption>Unrivaled Season 3 regular season. Clubs are listed in the order the official schedule names them; the league does not label a home club. '
        'March 5 matchups may change.</caption>'
        '<thead><tr><th scope="col">Date</th><th scope="col">Tip</th><th scope="col">Game</th><th scope="col">Arena</th>'
        '<th scope="col">TV and streaming</th><th scope="col">Source</th></tr></thead><tbody>'
        + ''.join(rows) + '</tbody></table></div>'
        '<script>(function(){var c=document.getElementById("unr-club"),t=document.getElementById("unr-team"),'
        'n=document.getElementById("unr-count"),rows=document.querySelectorAll("#unr-schedule tbody tr");'
        'function f(){var cv=c.value,tv=t.value,shown=0;rows.forEach(function(r){'
        'var ok=(!cv||r.getAttribute("data-clubs").split("|").indexOf(cv)>-1)&&(!tv||r.getAttribute("data-teams").split("|").indexOf(tv)>-1);'
        'r.hidden=!ok;if(ok)shown++;});n.textContent=shown===rows.length?"Showing all "+shown+" games.":"Showing "+shown+" of "+rows.length+" games.";}'
        'c.addEventListener("change",f);t.addEventListener("change",f);})();</script>'
    )


# ----------------------------------------------------------------- hub

def hub_part(root: Path, schedule: dict, absences: dict, roster: list[dict]) -> dict:
    updated = schedule['checked']
    link = Linker(root, roster_slugs(roster))
    games = schedule['games']
    opening = [g for g in games if g['date'] == '2027-01-08']
    title = page_title('Unrivaled 2027 TV schedule, start date, rosters')
    description = page_desc(
        'When does Unrivaled start in 2027? Jan. 8. The regular season ends March 5, and playoff dates are '
        'not announced yet. TV times in ET and PT, plus every roster.'
    )
    trail = [('Home', '/'), ('Unrivaled', HUB)]
    opening_rows = ''.join(
        f'<li><b>{esc(g["club_a"])} vs. {esc(g["club_b"])}</b>, {esc(tip_text(g))} ({esc(g["tip_pt"])} PT), '
        f'{esc(g["arena"])}, {esc(g["city"])}. <span class="unr-watch">{esc(watch_line(g))}</span></li>'
        for g in opening
    )
    countdown = (
        '<p class="unr-countdown" id="unr-countdown" data-start="2027-01-09T00:00:00Z" hidden></p>'
        '<script>(function(){var el=document.getElementById("unr-countdown");if(!el)return;'
        'var start=new Date(el.getAttribute("data-start"));var now=new Date();var ms=start-now;'
        'if(ms<=0)return;var days=Math.ceil(ms/86400000);'
        'el.textContent=days===1?"Tips off in 1 day":"Tips off in "+days+" days";el.hidden=false;})();</script>'
    )
    # Sabrina is linked here, before the roster cards, so the cards keep the one link for each rostered player.
    sabrina = link('Sabrina Ionescu')
    watch = (
        '<section class="section" id="watch"><div class="unr-answer">'
        '<h2>How to watch, and when it starts</h2>'
        + countdown
        + '<p>The regular season starts Friday, Jan. 8, 2027, and ends Friday, March 5 at Sephora Arena in Miami. '
        + 'Playoff dates, the playoff venue and the championship date are not announced yet.</p>'
        + '<p>Every date on the official schedule has an HBO Max mark. A Standard or Premium subscription is required. '
        + 'The official schedule now shows channel logos on each night, and both games that night share them. '
        + '52 of 56 regular-season games have a night channel: 30 are TV: TNT and truTV. Streaming: HBO Max. '
        + '22 are TV: truTV. Streaming: HBO Max. The four March 5 flex games stay TV: not yet announced. Streaming: HBO Max. '
        + 'Session channels are posted for that night, and the league has not assigned each game to a session.</p>'
        + f'<p>The 1-on-1 tournament is Feb. 18 to 20 at Sephora Arena. Feb. 18 is TV: TNT. Streaming: HBO Max. '
        + 'Feb. 19 and Feb. 20 are TV: TNT and truTV. Streaming: HBO Max. The bracket is not announced yet. '
        + f'Source: {ext(schedule["schedule_source"], "Unrivaled schedule")}, checked {esc(day_label(updated, weekday=False))}.</p>'
        + f'<p>{sabrina} is not on a 2027 club roster or in the player pool. Sonia Citron is. She plays for the Hive.</p>'
        + f'<ul>{opening_rows}</ul>'
        + '<p><a href="#schedule">Full 56-game schedule, with ET and PT</a></p>'
        + '</div></section>'
    )
    photos = {
        'Hive': (
            '/images/unrivaled/players/sonia-citron.webp',
            'Sonia Citron of the Washington Mystics, on the Hive for Unrivaled 2027',
            'John McClellan',
            'https://commons.wikimedia.org/wiki/File:Sonia_Citron.jpg',
        ),
        'Mist': (
            '/images/unrivaled/players/breanna-stewart.webp',
            'Breanna Stewart shooting for the United States. She plays for Mist in Unrivaled 2027',
            'Zafer',
            'https://commons.wikimedia.org/wiki/File:Breanna_Stewart_10_United_States_20260913_(1).JPG',
        ),
    }
    clubs = club_players(roster)
    club_html = []
    for club in CLUB_ORDER:
        items = ''.join(
            f'<li>{link(row["player"])}<span>{esc(row["wnba_team_2026"])}</span></li>'
            for row in clubs.get(club, [])
        )
        photo = ''
        if club in photos:
            src, alt, author, page = photos[club]
            photo = (
                '<figure class="unr-club-photo">'
                f'<img src="{src}" alt="{esc(alt)}" width="800" height="1000" loading="lazy" decoding="async">'
                f'<figcaption>{photo_credit(author, page)}</figcaption></figure>'
            )
        club_html.append(
            f'<section class="unr-club" id="club-{esc(club.lower().replace(" ", "-"))}">'
            f'<h3>{esc(club)}</h3>'
            f'<p class="unr-coach">Coach: {esc(COACHES[club])}</p>'
            f'{photo}<ul>{items}</ul></section>'
        )
    pool = ', '.join(link(name) for name in absences['pool'])
    tour = []
    seen = set()
    for g in games:
        if g['tour_stop'] and (g['date'], g['arena']) not in seen:
            seen.add((g['date'], g['arena']))
            clubs_here = sorted({x for h in games if h['date'] == g['date'] and h['arena'] == g['arena'] for x in (h['club_a'], h['club_b'])})
            tour.append(
                f'<tr><th scope="row">{esc(short_day(g["date"]))}</th><td>{esc(g["city_label"])}</td>'
                f'<td>{esc(g["arena"])}, {esc(g["city"])}</td><td>{esc(", ".join(clubs_here))}</td>'
                f'<td>{esc(watch_line(g))}</td>'
                f'<td>{ext(g["tv_source"] or schedule["schedule_source"], "Unrivaled schedule")}</td></tr>'
            )
    tour_table = (
        '<div class="table-scroll" role="region" aria-label="Season 3 tour stops" tabindex="0"><table class="unr-table">'
        '<caption>Season 3 tour stops. Every other regular-season game is at Sephora Arena in Miami.</caption>'
        '<thead><tr><th scope="col">Date</th><th scope="col">Stop</th><th scope="col">Arena</th><th scope="col">Clubs</th>'
        '<th scope="col">Where to watch</th><th scope="col">Source</th></tr></thead><tbody>' + ''.join(tour) + '</tbody></table></div>'
    )
    out_names = [r['player'] for r in absences['rows'] if r['slug'] != 'brittney-griner'][:4]
    miles_credit = photo_credit('John McClellan', 'https://commons.wikimedia.org/wiki/File:Olivia_Miles_Lynx.jpg')
    body = (
        crumbs(trail)
        + '<div class="unr-hero">'
        + '<h1>Unrivaled 2027: TV schedule, start date and rosters</h1>'
        + byline(updated)
        + '<p class="lede">Unrivaled tips off Friday, Jan. 8, 2027, in Boston and Los Angeles. The regular season ends Friday, March 5 '
        + 'at Sephora Arena in Miami. Playoff dates are not announced yet. Eight clubs of six players play 14 games each, 56 in all.</p>'
        + '<p class="unr-jump"><a href="#watch">How to watch</a> · <a href="#clubs">Rosters</a> · '
        + '<a href="#schedule">Full schedule</a> · <a href="#format">Format and venue</a></p>'
        + '</div>'
        + hero_figure(HUB)
        + watch
        + '<section class="section" id="clubs"><h2>The eight clubs and their 48 players</h2>'
        + '<p>Unrivaled named these 48 players on Nov. 4, 2026. Each name sits next to her 2026 WNBA team. '
        + f'The longer cut, grouped by WNBA team, is in <a href="{ROSTER_ARTICLE}">our roster story</a>.</p>'
        + '<div class="unr-clubs">' + ''.join(club_html) + '</div>'
        + f'<p>Player pool, assigned to a club only as needed: {pool}.</p></section>'
        + '<section class="section" id="schedule"><h2>Full Unrivaled 2027 schedule</h2>'
        + '<p>Tip times are the ones on the official schedule, in ET and PT. Minneapolis and Houston also show local Central time. '
        + f'A filterable copy, plus a calendar file, is on the <a href="{SCHEDULE}">schedule page</a>.</p>'
        + schedule_table(games, roster)
        + '</section>'
        + '<section class="section" id="format"><h2>Format, the venue, and what changed</h2>'
        + '<div class="unr-signings"><figure class="unr-club-photo">'
        + '<img src="/images/unrivaled/players/olivia-miles.webp" alt="Olivia Miles of the Minnesota Lynx, who headlines the Hive in Unrivaled 2027" '
        + 'width="800" height="1000" loading="lazy" decoding="async">'
        + f'<figcaption>{miles_credit}</figcaption></figure><div>'
        + '<h3>How a game works</h3>'
        + '<p>Unrivaled is 3-on-3 on a compressed full court, with a basket at each end. The league\'s 2025 launch release described that floor as 70 feet by 50 feet. '
        + f'{ext(CBS_RULES, "CBS Sports")}, writing up the rules at the launch, said the first three quarters run seven minutes. '
        + 'The fourth quarter has no game clock. The target is the leading score plus 11, and the first club to reach it wins, so there is no overtime. '
        + 'The shot clock is 18 seconds. A shooting foul is one free throw, worth two points on a two-point shot and three on a three. '
        + 'A player fouls out on the sixth foul. Unrivaled has not announced a different rule set for 2027.</p>'
        + '<h3>Where the games are</h3>'
        + f'<p>Home nights are at Sephora Arena, 7321 NW 75th St, Medley, Florida. {ext(ARENA_PAGE, "The arena page")} says one ticket covers both games that night. '
        + 'The other games are tour stops at TD Garden, Intuit Dome, Little Caesars Arena, Chase Center, Barclays Center, Target Center, Toyota Center and Xfinity Mobile Arena.</p>'
        + '<h3>New and moved for 2027</h3>'
        + f'<p>The Nov. 4 roster release put Unrivaled newcomer {link("Gabby Williams")}, the 2026 WNBA Finals MVP, at the front of the Laces, '
        + f'and unanimous Rookie of the Year {link("Olivia Miles")} at the front of the Hive. {link("Sonia Citron")} is on the Hive, the same club as in 2026. '
        + f'{link("Allisha Gray")}, who was on Mist in 2026, is on Vinyl. All eight clubs from 2026 are back. '
        + 'The league said half the players are returning to a club they have already played for, and more than 75 percent are on multiyear deals. '
        + 'The new apparel partner is adidas. The championship prize pool is $600,000. Head coaches are on the roster cards above.</p>'
        + '</div></div></section>'
        + '<section class="section" id="tour-stops"><h2>Eight tour stops</h2>' + tour_table + '</section>'
        + '<section class="section" id="key-dates"><h2>Key dates</h2><div class="table-scroll" role="region" aria-label="Key dates" tabindex="0"><table class="unr-table">'
        + '<caption>Season 3 calendar from Unrivaled releases and the official schedule page.</caption>'
        + '<thead><tr><th scope="col">Date</th><th scope="col">What happens</th><th scope="col">Source</th></tr></thead><tbody>'
        + f'<tr><th scope="row">Fri., Jan. 8</th><td>Opening night: Boston (TD Garden) and Los Angeles (Intuit Dome), four games</td><td>{ext(schedule["schedule_source"], "Unrivaled schedule")}</td></tr>'
        + f'<tr><th scope="row">Tue., Jan. 19</th><td>First game in Miami; Mist Season 2 championship banner raised</td><td>{ext(schedule["schedule_source"], "Unrivaled schedule")}</td></tr>'
        + f'<tr><th scope="row">Feb. 16 to 22</th><td>Regular-season games pause for the 1-on-1 tournament</td><td>{ext(schedule["schedule_source"], "Unrivaled schedule")}</td></tr>'
        + f'<tr><th scope="row">Feb. 18 to 20</th><td>1-on-1 tournament, Sephora Arena (Round 1 Feb. 18, 7:00 PM ET; Round 2 and quarterfinals Feb. 19, 7:30 PM ET; semifinals and final Feb. 20, 6:00 PM ET). The bracket is not announced yet.</td><td>{ext(schedule["schedule_source"], "Unrivaled schedule")}</td></tr>'
        + f'<tr><th scope="row">Fri., March 5</th><td>Regular-season finale in Miami ("305 Day"): four games in two sessions, matchup times set closer to the night</td><td>{ext(schedule["schedule_source"], "Unrivaled schedule")}</td></tr>'
        + '<tr><th scope="row">Not announced yet</th><td>Playoff dates, venue and championship date. The championship prize pool is $600,000.</td>'
        + f'<td>{ext(ROSTER_RELEASE, "Unrivaled, Nov. 4")}</td></tr>'
        + '</tbody></table></div></section>'
        + '<section class="section" id="not-playing"><h2>Notable players not in Season 3</h2>'
        + f'<p>{", ".join(link(n) for n in out_names[:3])} and {link(out_names[3])} are not on a 2027 club roster or in the player pool. '
        + f'<a href="{ABSENCES}">See all 12 players we track, with sources</a>.</p></section>'
        + '<section class="section" id="earlier"><h2>Earlier seasons</h2>'
        + f'<p>Season 1 opened Jan. 17, 2025, with six clubs. Rose beat Vinyl 62-54 for the title. Season 2 expanded to eight clubs. '
        + f'Mist beat Phantom 80-74 in the final. The 2026 playoffs took six of the eight clubs, and the top two seeds had a first-round bye. '
        + 'Unrivaled has not said whether 2027 will use that bracket. Playoff dates are not announced yet.</p></section>'
        + '<section class="section" id="pages"><h2>Season 3 pages</h2><ul class="unr-cards">'
        + f'<li><a href="{SCHEDULE}">Schedule, TV and streaming</a><p>The same 56 games, with a club filter, a WNBA-team filter, and a calendar file.</p></li>'
        + f'<li><a href="{ABSENCES}">Who is not playing</a><p>Caitlin Clark, A\'ja Wilson, Angel Reese and nine more, with each status sourced and dated.</p></li>'
        + f'<li><a href="{ROSTER_ARTICLE}">Rosters by WNBA team</a><p>Wings and Tempo each send six players. All 48 players, with the previous-club column and three CSV files.</p></li>'
        + '</ul></section>'
        + '<section class="section" id="related"><h2>More offseason coverage</h2><ul class="unr-cards">'
        + '<li><a href="/news/wnba-2027-offseason-fiba-exposure/">2027 offseason and FIBA exposure</a><p>Where WNBA players are this winter and who has national-team duty in June and July.</p></li>'
        + '<li><a href="/wnbl/">2026-27 WNBL</a><p>Stats for the WNBA players in Australia this season.</p></li>'
        + '<li><a href="/overseas/">WNBA players overseas</a><p>Verified winter clubs outside Unrivaled, plus who is on a 2027 club instead.</p></li>'
        + '<li><a href="/wnba/viewership-attendance/">WNBA viewership and attendance</a><p>Our tracker of WNBA audiences and crowds.</p></li>'
        + '</ul></section>'
        + downloads_block()
        + '<section class="section" id="sources"><h2>Sources and notes</h2><ul class="unr-sources">'
        + f'<li>Rosters, coaches, prize pool, Adidas and the newcomer notes: {ext(ROSTER_RELEASE, "Unrivaled 2027 club rosters release, Nov. 4, 2026")}.</li>'
        + f'<li>Who was on which club in 2026: <a href="{ROSTER_ARTICLE}">our roster story</a>, from that same release.</li>'
        + f'<li>Player pool: {ext(absences["pool_source"], "Unrivaled player pool release, Nov. 4, 2026")}.</li>'
        + f'<li>Matchups and tour-stop clubs: {ext(MATCHUPS_RELEASE, "Unrivaled release, Nov. 6, 2026")}.</li>'
        + f'<li>Dates, tip times, HBO Max marks and night channel logos: {ext(schedule["schedule_source"], "unrivaled.basketball/schedule")}, checked {esc(day_label(updated, weekday=False))}.</li>'
        + '<li>March 5 session channels are on that schedule page. Game-to-session assignments are not posted, so those four games stay TV: not yet announced. Streaming: HBO Max.</li>'
        + f'<li>Court size and the 3-on-3 setup: {ext(LAUNCH_RELEASE, "Unrivaled launch release, Nov. 20, 2024")}. '
        + f'Quarters, the winning score, the shot clock and free throws: {ext(CBS_RULES, "CBS Sports, Jan. 17, 2025")}. No 2027 rule change has been posted.</li>'
        + f'<li>Arena address: {ext(ARENA_PAGE, "Sephora Arena page")}.</li>'
        + f'<li>2025 champion and the 2026 playoff bracket: {ext(PLAYOFF_PREVIEW_2026, "Unrivaled, Feb. 28, 2026")}. '
        + f'2026 final score: {ext(PLAYOFFS_2026, "Unrivaled 2026 playoffs page")}.</li>'
        + f'<li>2026 TV partnership, which we do not copy onto unassigned 2027 games: {ext(TNT_2026, "Unrivaled and TNT Sports, Nov. 12, 2025")}.</li>'
        + f'<li>Dec. 8 programming report: {ext(BR_DEC8, "Bleacher Report")}. Night channels on this page follow the official schedule logos checked Dec. 28, 2026.</li>'
        + '<li>Tickets: use the official links on the Unrivaled schedule page. Full Court Buckets does not use ticket affiliate links.</li>'
        + f'<li>Data through {esc(day_label(updated, weekday=False))}. FCB gathers and verifies its own data.</li>'
        + '</ul></section>'
        + how_made()
    )
    graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'Article',
                'headline': title,
                'name': title,
                'url': BASE + HUB,
                'description': description,
                'dateModified': updated,
                'datePublished': '2026-12-03',
                'author': {'@type': 'Person', 'name': 'Ryan Moalemi', 'url': BASE + '/authors/ryan-moalemi/'},
                'publisher': {'@type': 'Organization', 'name': 'Full Court Buckets', 'url': BASE + '/'},
                'mainEntityOfPage': BASE + HUB,
                'about': {'@type': 'SportsOrganization', 'name': 'Unrivaled', 'url': OFFICIAL_SITE},
            },
            {
                '@type': 'SportsEvent',
                'name': 'Unrivaled Season 3 regular season',
                'sport': 'Basketball',
                'startDate': '2027-01-08T19:00:00-05:00',
                'endDate': '2027-03-05',
                'eventStatus': 'https://schema.org/EventScheduled',
                'eventAttendanceMode': 'https://schema.org/MixedEventAttendanceMode',
                'description': 'Regular season from Jan. 8 to March 5, 2027, at Sephora Arena and eight tour stops. Playoff dates are not announced yet.',
                'location': {
                    '@type': 'Place',
                    'name': 'Sephora Arena',
                    'address': {
                        '@type': 'PostalAddress',
                        'streetAddress': '7321 NW 75th St',
                        'addressLocality': 'Medley',
                        'addressRegion': 'FL',
                        'postalCode': '33166',
                        'addressCountry': 'US',
                    },
                },
                'organizer': {'@type': 'SportsOrganization', 'name': 'Unrivaled', 'url': OFFICIAL_SITE},
                'url': BASE + HUB,
            },
            breadcrumb_ld(trail),
            dataset_ld('Unrivaled Season 3 (2027) schedule and player status', description, HUB,
                       [SCHEDULE_CSV, SCHEDULE_ICS, ABSENCES_CSV], updated),
        ],
    }
    return {'title': title, 'description': description, 'route': HUB, 'body': body, 'graph': graph}



# ----------------------------------------------------------------- schedule

def schedule_part(root: Path, schedule: dict, roster: list[dict]) -> dict:
    updated = schedule['checked']
    link = Linker(root, roster_slugs(roster))
    games = schedule['games']
    title = page_title('Unrivaled TV schedule 2027: every game')
    description = page_desc(
        'All 56 Unrivaled Season 3 games with tip times in ET and PT, arenas, and TV and streaming per game. '
        'Filter by club or WNBA team, or add it to your calendar.'
    )
    trail = [('Home', '/'), ('Unrivaled', HUB), ('Schedule', SCHEDULE)]
    table = schedule_table(games, roster)
    one = ''.join(
        f'<tr><th scope="row">{esc(short_day(s["date"]))}</th><td>{esc(label)}</td><td>{esc(s["arena"])}, {esc(s["city"])}</td>'
        f'<td>{esc(one_on_one_watch(s))}</td><td>{ext(s.get("tv_source") or schedule["schedule_source"], "Schedule")}</td></tr>'
        for s, label in zip(schedule['one_on_one'], (
            'Round 1, 7:00 PM ET', 'Round 2 and quarterfinals, 7:30 PM ET', 'Semifinals and final, 6:00 PM ET'))
    )
    # Find your team: which players each WNBA team sends, linked on first mention.
    by_team: dict[str, list[dict]] = {}
    for row in roster:
        by_team.setdefault(row['wnba_team_2026'], []).append(row)
    team_rows = []
    for team in sorted(by_team, key=lambda t: (-len(by_team[t]), t)):
        names = '; '.join(f'{link(r["player"])} ({esc(r["unrivaled_club"])})' for r in by_team[team])
        team_rows.append(f'<tr><th scope="row">{esc(team)}</th><td>{len(by_team[team])}</td><td>{names}</td></tr>')
    tv_games = [g for g in games if g.get('tv')]
    body = (
        crumbs(trail)
        + '<div class="unr-hero">'
        + '<h1>Unrivaled 2027 schedule with TV and streaming for every game</h1>'
        + byline(updated)
        + f'<p class="lede">Season 3 has 56 regular-season games from Jan. 8 to March 5, 2027, 14 for each club. '
        + f'{count_word(len(tv_games))} games have a night channel on the official schedule: 30 on TNT and truTV, and 22 on truTV, all streaming on HBO Max. '
        + 'The four March 5 flex games stay TV: not yet announced. Streaming: HBO Max.</p>'
        + '</div>'
        + hero_figure(SCHEDULE)
        + '<section class="section" id="games"><h2>All 56 games</h2>' + table + '</section>'
        + '<section class="section" id="watch"><h2>How to watch Unrivaled</h2>'
        + '<p><b>Nights with TNT, truTV and HBO Max:</b> TV: TNT and truTV. Streaming: HBO Max. '
        + 'That covers 30 games, including opening night in Boston and Los Angeles.</p>'
        + '<p><b>Nights with truTV and HBO Max:</b> TV: truTV. Streaming: HBO Max. That covers 22 games.</p>'
        + '<p><b>March 5 flex night:</b> TV: not yet announced. Streaming: HBO Max. '
        + 'Session 1 is truTV and HBO Max. Session 2 is TNT, truTV and HBO Max. Who plays in which session is set closer to the night.</p>'
        + f'<p>The official schedule page shows HBO Max on every date and notes that a Standard or Premium subscription is required. '
        + f'Source: {ext(schedule["schedule_source"], "Unrivaled schedule")}, checked {esc(day_label(updated, weekday=False))}.</p>'
        + '<p class="unr-note">This table, the CSV and the calendar file use the same watch line for every game.</p>'
        + '</section>'
        + '<section class="section" id="one-on-one"><h2>1-on-1 tournament nights</h2>'
        + '<p>Regular-season games pause from Feb. 16 to 22. The third 1-on-1 tournament is at Sephora Arena; the bracket has not been announced.</p>'
        + '<div class="table-scroll" role="region" aria-label="1-on-1 tournament nights" tabindex="0"><table class="unr-table">'
        + '<caption>1-on-1 tournament schedule from the official schedule page.</caption>'
        + '<thead><tr><th scope="col">Date</th><th scope="col">Round and tip</th><th scope="col">Arena</th><th scope="col">TV and streaming</th><th scope="col">Source</th></tr></thead>'
        + f'<tbody>{one}</tbody></table></div></section>'
        + '<section class="section" id="by-wnba-team"><h2>Find your WNBA team\'s players</h2>'
        + '<p>Pick a WNBA team in the filter above to see only the games its players are in. Here is who each team sends, and to which club.</p>'
        + '<div class="table-scroll" role="region" aria-label="Unrivaled players by WNBA team" tabindex="0"><table class="unr-table">'
        + '<caption>The 48 rostered players by 2026 WNBA team (Unrivaled roster release, Nov. 4, 2026).</caption>'
        + '<thead><tr><th scope="col">WNBA team</th><th scope="col">Players</th><th scope="col">Players (Unrivaled club)</th></tr></thead>'
        + '<tbody>' + ''.join(team_rows) + '</tbody></table></div></section>'
        + '<section class="section" id="flex-night"><h2>March 5: the flex night</h2>'
        + '<p>The regular season ends with four games at Sephora Arena on Fri., March 5: Breeze vs. Vinyl, Hive vs. Lunar Owls, Laces vs. Phantom and Mist vs. Rose. '
        + 'Session 1 tips at 1:00 PM and 2:30 PM ET, Session 2 at 7:30 PM and 9:00 PM ET. The official page says who plays when "is set closer to the night, based on playoff implications," so the time for each matchup is not set and the matchups may change. '
        + 'Session 1 is truTV and HBO Max. Session 2 is TNT, truTV and HBO Max. Each game stays TV: not yet announced. Streaming: HBO Max until the league assigns it to a session.</p>'
        + '</section>'
        + '<section class="section" id="tickets"><h2>Tickets</h2>'
        + f'<p>Buy through the official ticket links on the {ext(TICKETS_OFFICIAL, "Unrivaled schedule page")}. Full Court Buckets does not use ticket affiliate links.</p></section>'
        + downloads_block()
        + '<section class="section" id="method"><h2>How we built this schedule</h2><ul class="unr-sources">'
        + f'<li>Every game, date, tip time, venue and streaming mark comes from {ext(schedule["schedule_source"], "unrivaled.basketball/schedule")}, checked {esc(day_label(updated, weekday=False))}. Our count matches the 56 games in our Dec. 2 roster story.</li>'
        + '<li>PT times are the official page\'s. Minneapolis and Houston games also show the local Central time.</li>'
        + f'<li>Matchups and tour-stop clubs: {ext(MATCHUPS_RELEASE, "Unrivaled release, Nov. 6, 2026")}.</li>'
        + f'<li>Data through {esc(day_label(updated, weekday=False))}. Back to the <a href="{HUB}">Unrivaled hub</a>.</li>'
        + '</ul></section>'
        + how_made()
    )
    graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'WebPage', 'name': title, 'url': BASE + SCHEDULE, 'description': description, 'dateModified': updated},
            breadcrumb_ld(trail),
            dataset_ld('Unrivaled Season 3 (2027) schedule', description, SCHEDULE, [SCHEDULE_CSV, SCHEDULE_ICS], updated),
        ],
    }
    return {'title': title, 'description': description, 'route': SCHEDULE, 'body': body, 'graph': graph}


# ----------------------------------------------------------------- who is not playing

def absences_part(root: Path, absences: dict, roster: list[dict]) -> dict:
    updated = absences['checked']
    extra = {r['player']: r['slug'] for r in absences['rows']}
    extra.update(roster_slugs(roster))
    link = Linker(root, extra)
    rows = absences['rows']
    clark = rows[0]
    if clark['player'] != 'Caitlin Clark':
        raise RuntimeError('Caitlin Clark must be the first row')
    title = page_title('Caitlin Clark and Unrivaled 2027: who is not playing')
    description = page_desc(
        'Caitlin Clark is not on an Unrivaled 2027 roster or in the player pool. See 12 notable players not in '
        'Season 3, each with a status and a dated source.'
    )
    trail = [('Home', '/'), ('Unrivaled', HUB), ('Who is not playing', ABSENCES)]
    checked = day_label(updated, weekday=False)
    clark_link = link('Caitlin Clark')
    short_team = {
        'Indiana Fever': 'Fever',
        'Las Vegas Aces': 'Aces',
        'Atlanta Dream': 'Dream',
        'New York Liberty': 'Liberty',
        'Chicago Sky': 'Sky',
        'Seattle Storm': 'Storm',
        'Los Angeles Sparks': 'Sparks',
        'Connecticut Sun': 'Sun',
        'Los Angeles Sparks / Chicago Sky': 'Bendigo Spirit',
    }
    status_groups = (
        ('No offseason league announced', ('Caitlin Clark', "A'ja Wilson", 'Angel Reese', 'Sabrina Ionescu')),
        ('Out for the 2027 season, injury', ('Aliyah Boston', 'Rickea Jackson', 'Ezi Magbegor')),
        ('Signed with Project B (Front Office Sports, report)', ('Kelsey Mitchell', 'Jewell Loyd', 'Nneka Ogwumike')),
        ('Contract ended by mutual agreement, playing in the WNBL', ('Kate Martin',)),
        ('Player pool, plays only if assigned to a club', ('Brittney Griner',)),
    )
    by_name = {r['player']: r for r in rows}
    quick_rows = []
    for status, names in status_groups:
        bits = []
        for name in names:
            row = by_name[name]
            if name == 'Brittney Griner':
                bits.append(link(name))
            else:
                label = 'Bendigo Spirit' if name == 'Kate Martin' else short_team.get(row['wnba_team_2026'], row['wnba_team_2026'])
                bits.append(f'{link(name)} ({esc(label)})')
        quick_rows.append(
            f'<tr><th scope="row">{esc(status)}</th><td>{", ".join(bits)}</td><td>{len(names)}</td></tr>'
        )
    table_rows = []
    martin_stats = '/news/kate-martin-wnbl-bendigo-stats/'
    martin_page = root / 'news' / 'kate-martin-wnbl-bendigo-stats' / 'index.html'
    for r in rows:
        detail = esc(r['detail'])
        if r['slug'] == 'kate-martin' and martin_page.is_file():
            detail += f' See <a href="{martin_stats}">Kate Martin\'s WNBL stats with Bendigo</a>.'
        table_rows.append(
            f'<tr><th scope="row">{link(r["player"])}</th><td>{esc(r["wnba_team_2026"])}</td>'
            f'<td>{esc(r["unrivaled_2027"])}</td><td><b>{esc(r["status"])}</b> {detail}</td>'
            f'<td>{ext(r["source_url"], r["source_label"])}<br><span class="unr-note">{esc(day_label(r["source_date"], weekday=False))}</span></td></tr>'
        )
    pool = ', '.join(link(n) for n in absences['pool'])
    reported = [r for r in rows if r['source_type'] == 'report']
    body = (
        crumbs(trail)
        + '<div class="unr-hero">'
        + '<h1>Who is not playing in Unrivaled 2027, starting with Caitlin Clark</h1>'
        + byline(updated)
        + '<p class="lede">Caitlin Clark is not playing in Unrivaled 2027, and neither are A\'ja Wilson, Angel Reese or Sabrina Ionescu. '
        + 'Twelve notable WNBA players are off the Season 3 club rosters ahead of the Jan. 8 opener: four have no offseason league announced, '
        + 'three are out injured, three signed with Project B, one is playing in the WNBL and one is in the player pool.</p>'
        + f'<p class="unr-open">Unrivaled\'s third season tips off Friday, Jan. 8, 2027, with games in Boston and Los Angeles on TNT and truTV, streaming on HBO Max. '
        + f'{clark_link} will not be on the floor: she is not on any of the eight club rosters Unrivaled announced Nov. 4, 2026, and she is not one of the six player-pool athletes. '
        + f'We checked the {ext(absences["players_page"], "official players page")} again on {esc(checked)}, and her status has not changed. '
        + 'Fever On SI, republished by Yahoo Sports on Oct. 20, 2026, reported that she will not compete anywhere this offseason, &quot;as far as we know.&quot; '
        + 'Neither Clark nor the Fever has given a reason, so we do not state one.</p>'
        + '</div>'
        + '<section class="unr-answer" id="caitlin-clark"><h2>Is Caitlin Clark playing in Unrivaled 2027?</h2>'
        + '<p class="unr-verdict">No.</p>'
        + f'<p>{esc(clark["player"])} is not on any of the eight club rosters Unrivaled announced on Nov. 4, 2026, and she is not one of the six player-pool athletes. '
        + f'We checked the {ext(absences["players_page"], "official players page")} again on {esc(checked)}.</p>'
        + f'<p>{esc(clark["detail"])} {ext(clark["source_url"], "Read the report")}.</p>'
        + '<p>Neither Clark nor the Fever has given a reason, so we do not state one.</p>'
        + '</section>'
        + hero_figure(ABSENCES)
        + '<section class="section" id="quick-answer"><h2>Quick answer, the 12 by status</h2>'
        + '<div class="table-scroll" role="region" aria-label="The 12 players by status" tabindex="0"><table class="unr-table">'
        + '<thead><tr><th scope="col">Status</th><th scope="col">Players</th><th scope="col">Count</th></tr></thead>'
        + '<tbody>' + ''.join(quick_rows) + '</tbody></table></div>'
        + f'<p class="unr-note">Status as of {esc(checked)}. Unrivaled\'s rosters and player pool are unchanged since Nov. 4.</p></section>'
        + '<section class="section" id="tracker"><h2>All 12 players, with sources</h2>'
        + '<div class="table-scroll" role="region" aria-label="Notable players not in Unrivaled Season 3" tabindex="0"><table class="unr-table">'
        + f'<caption>Status as of {esc(checked)}. Reasons are the source\'s words; we do not add motivation.</caption>'
        + '<thead><tr><th scope="col">Player</th><th scope="col">2026 WNBA team</th><th scope="col">Unrivaled 2027</th><th scope="col">Status and stated reason</th><th scope="col">Source</th></tr></thead>'
        + '<tbody>' + ''.join(table_rows) + '</tbody></table></div></section>'
        + '<section class="section" id="what-changed"><h2>What changed since Dec. 3</h2>'
        + f'<p>Nothing changed for these 12 players. Unrivaled has not posted a roster change since the Nov. 4 releases, and the official players page still lists the same 48 club players and six pool players (checked {esc(checked)}). '
        + 'What is new is the calendar: Season 3 opens Jan. 8, 2027.</p></section>'
        + '<section class="section" id="player-pool"><h2>The player pool</h2>'
        + f'<p>Six players are in the Season 3 pool: {pool}. Pool players practice daily and are assigned to a club only when needed, for example after an injury, then return to the pool '
        + f'({ext(absences["pool_source"], "Unrivaled release, Nov. 4, 2026")}). Still the same six on {esc(checked)}.</p></section>'
        + '<section class="section" id="who-is-playing"><h2>Who is playing</h2>'
        + f'<p>All 48 rostered players, by club and WNBA team, are on the <a href="{HUB}#clubs">Unrivaled hub</a> and in our <a href="{ROSTER_ARTICLE}">roster story</a>. '
        + f'Every game, with TV and streaming, is on the <a href="{SCHEDULE}">Season 3 schedule</a>.</p>'
        + '<p>Opening Night is Friday, Jan. 8, 2027, in Boston and Los Angeles. TV: TNT and truTV. Streaming: HBO Max.</p></section>'
        + downloads_block()
        + '<section class="section" id="method"><h2>How we check each status</h2><ul class="unr-sources">'
        + f'<li>Roster status: {ext(absences["roster_source"], "Unrivaled 2027 roster release")} and the {ext(absences["players_page"], "official players page")}, checked {esc(checked)}.</li>'
        + '<li>Reasons come from the league or team when one exists. Otherwise we cite the outlet and label it a report: '
        + esc(', '.join(sorted({r['source_label'] for r in reported}))) + '.</li>'
        + '<li>"No offseason league announced" means the player is not on the Unrivaled rosters or pool, the Project B list, WNBL match data or EuroLeague Women club lists on the date shown. It is not a claim about why.</li>'
        + '<li>We update this page when a status changes and note the date. Related: <a href="/news/wnba-2027-offseason-fiba-exposure/">where WNBA players are this offseason</a>.</li>'
        + '</ul></section>'
        + how_made()
    )
    graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'WebPage', 'name': title, 'url': BASE + ABSENCES, 'description': description, 'dateModified': updated},
            breadcrumb_ld(trail),
            dataset_ld('Notable players not in Unrivaled Season 3 (2027)', description, ABSENCES, [ABSENCES_CSV], updated),
        ],
    }
    return {'title': title, 'description': description, 'route': ABSENCES, 'body': body, 'graph': graph}


# ----------------------------------------------------------------- downloads

SCHEDULE_FIELDS = (
    'date', 'weekday', 'tip_et', 'tip_pt', 'tip_local', 'club_named_first', 'club_named_second', 'stop', 'arena', 'city',
    'tour_stop', 'night', 'tv', 'streaming', 'watch_line', 'tv_source', 'streaming_source', 'schedule_source', 'checked',
)


def schedule_csv(schedule: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(SCHEDULE_FIELDS)
    for g in schedule['games']:
        writer.writerow([
            g['date'], datetime.strptime(g['date'], '%Y-%m-%d').strftime('%a'),
            g.get('tip_et') or 'set closer to the night', g.get('tip_pt') or '', g.get('tip_local') or '',
            g['club_a'], g['club_b'], g['city_label'], g['arena'], g['city'],
            'yes' if g['tour_stop'] else 'no', g.get('night') or '', tv_label(g), g.get('stream') or '',
            watch_line(g), g.get('tv_source') or '', g.get('stream_source') or '', g['source'], schedule['checked'],
        ])
    return out.getvalue()


ABSENCE_FIELDS = (
    'player', 'fcb_player_page', 'wnba_team_2026', 'unrivaled_2027', 'status', 'stated_reason_or_detail',
    'source', 'source_url', 'source_date', 'source_type', 'checked',
)


def absences_csv(absences: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(ABSENCE_FIELDS)
    for r in absences['rows']:
        writer.writerow([
            r['player'], f'{BASE}/wnba/{r["slug"]}/', r['wnba_team_2026'], r['unrivaled_2027'], r['status'], r['detail'],
            r['source_label'], r['source_url'], r['source_date'], r['source_type'], absences['checked'],
        ])
    return out.getvalue()


def _ics_escape(text: str) -> str:
    return text.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')


def _fold(line: str) -> str:
    raw = line.encode('utf-8')
    if len(raw) <= 75:
        return line
    parts, cur = [], b''
    for ch in line:
        b = ch.encode('utf-8')
        if len(cur) + len(b) > (75 if not parts else 74):
            parts.append(cur.decode('utf-8'))
            cur = b''
        cur += b
    parts.append(cur.decode('utf-8'))
    return '\r\n '.join(parts)


def schedule_ics(schedule: dict) -> str:
    stamp = datetime.strptime(schedule['checked'], '%Y-%m-%d').strftime('%Y%m%dT120000Z')
    lines = [
        'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Full Court Buckets//Unrivaled 2027//EN', 'CALSCALE:GREGORIAN',
        'METHOD:PUBLISH', 'X-WR-CALNAME:Unrivaled 2027 (Full Court Buckets)', 'X-WR-TIMEZONE:America/New_York',
    ]
    for i, g in enumerate(schedule['games'], start=1):
        summary = f'Unrivaled: {g["club_a"]} vs. {g["club_b"]}'
        desc = f'{watch_line(g)} Schedule: {g["source"]}. More: {BASE}{SCHEDULE}'
        if g.get('night'):
            desc = f'{g["night"]}. ' + desc
        uid = f'unrivaled-2027-{g["date"]}-{g["club_a"]}-{g["club_b"]}'.lower().replace(' ', '-') + '@fullcourtbuckets.com'
        lines += ['BEGIN:VEVENT', f'UID:{uid}', f'DTSTAMP:{stamp}']
        start = game_start_utc(g)
        if start:
            lines += [f'DTSTART:{start.strftime("%Y%m%dT%H%M%SZ")}', f'DTEND:{(start + timedelta(minutes=90)).strftime("%Y%m%dT%H%M%SZ")}']
        else:
            day = datetime.strptime(g['date'], '%Y-%m-%d')
            lines += [f'DTSTART;VALUE=DATE:{day.strftime("%Y%m%d")}', f'DTEND;VALUE=DATE:{(day + timedelta(days=1)).strftime("%Y%m%d")}']
            desc = 'Time set closer to the night (sessions at 1:00 PM, 2:30 PM, 7:30 PM and 9:00 PM ET). ' + desc
        lines += [
            f'SUMMARY:{_ics_escape(summary)}',
            f'LOCATION:{_ics_escape(g["arena"] + ", " + g["city"])}',
            f'DESCRIPTION:{_ics_escape(desc)}',
            f'URL:{BASE}{SCHEDULE}',
            'END:VEVENT',
        ]
    for s, (label, tip) in zip(schedule['one_on_one'], (('Round 1', '7:00 PM'), ('Round 2 and quarterfinals', '7:30 PM'), ('Semifinals and final', '6:00 PM'))):
        start = game_start_utc({'date': s['date'], 'tip_et': tip})
        lines += [
            'BEGIN:VEVENT', f'UID:unrivaled-2027-1-on-1-{s["date"]}@fullcourtbuckets.com', f'DTSTAMP:{stamp}',
            f'DTSTART:{start.strftime("%Y%m%dT%H%M%SZ")}', f'DTEND:{(start + timedelta(minutes=150)).strftime("%Y%m%dT%H%M%SZ")}',
            f'SUMMARY:{_ics_escape("Unrivaled 1-on-1 tournament: " + label)}',
            f'LOCATION:{_ics_escape(s["arena"] + ", " + s["city"])}',
            f'DESCRIPTION:{_ics_escape(one_on_one_watch(s) + " Bracket not announced. Schedule: " + schedule["schedule_source"])}',
            f'URL:{BASE}{SCHEDULE}', 'END:VEVENT',
        ]
    lines.append('END:VCALENDAR')
    return '\r\n'.join(_fold(line) for line in lines) + '\r\n'


def dictionary_text(schedule: dict, absences: dict) -> str:
    return f'''Full Court Buckets, Unrivaled Season 3 (2027)
Free to use and republish (CC0): {CC0}
Pages: {BASE}{HUB} , {BASE}{SCHEDULE} , {BASE}{ABSENCES}
Schedule data through {day_label(schedule["checked"], weekday=False)}. Status data through {day_label(absences["checked"], weekday=False)}.
Corrections: {CORRECTIONS}

{SCHEDULE_CSV}
  One row per regular-season game on {schedule["schedule_source"]} (56 games, 14 per club).
  date: YYYY-MM-DD. weekday: three-letter day.
  tip_et: Eastern tip time. For the four March 5 games the page says who plays when "is set closer to the night", so this reads "set closer to the night".
  tip_pt: Pacific tip time as printed on the official page. tip_local: local Central time for Minneapolis and Houston, blank elsewhere.
  club_named_first, club_named_second: the order the official page names the clubs. The page does not label a home club.
  stop: the tour-stop city, or Miami for Sephora Arena. arena, city: venue and city, state.
  tour_stop: yes for the eight tour-stop nights.
  night: promo label on the official page (club night, banner presentation, Ally nights, 305 Day). Blank if none.
  tv: the night channel on the official schedule, or "{TV_FLEX}" for the four March 5 flex games. Session channels are posted for March 5, and game-to-session assignments are not.
  streaming: the streaming service marked for that date on the official schedule page.
  watch_line: the same, written "TV: X. Streaming: Y."
  tv_source: the official schedule page when a night channel is posted. Blank when tv is "{TV_FLEX}".
  streaming_source, schedule_source: the official schedule page. checked: the date we read it.

{SCHEDULE_ICS}
  The same 56 games as calendar events (UTC times, 90-minute blocks), plus the three 1-on-1 tournament nights.
  The four March 5 games are all-day events until the league sets their times.

{ABSENCES_CSV}
  One row per notable WNBA player who is not on an Unrivaled 2027 club roster (Brittney Griner is in the player pool).
  unrivaled_2027: roster status. status: short status. stated_reason_or_detail: what the source says, no added motivation.
  source, source_url, source_date: the cited source. source_type: league (Unrivaled or WNBA release), report (named outlet), or absence check (FCB check of rosters and league lists on that date).

Not in these files
  Results, standings and statistics. Season 3 starts Jan. 8, 2027.
  Playoff dates and venue (not announced as of the checked date).
  Ticket prices. Use the official links on the Unrivaled schedule page.
'''


def hero_files(route: str) -> tuple[str, str, str]:
    slug = HEROES[route][0]
    base = f'/{HERO_DIR}/{slug}'
    return f'{base}/hero-1200.webp', f'{base}/hero-2x.webp', f'{base}/og-1200.jpg'


def photo_credit(author: str, page: str) -> str:
    return (
        f'Photo: {esc(author)} / <a href="{esc(page)}" target="_blank" rel="noopener">Wikimedia Commons</a> '
        f'(<a href="{CC_BY_SA}" target="_blank" rel="noopener">CC BY-SA 4.0</a>)'
    )


HUB_PHOTO_CREDIT = photo_credit(
    'Zafer',
    'https://commons.wikimedia.org/wiki/File:Chelsea_Gray_8_United_States_20260913_(9).JPG',
)


def hero_figure(route: str) -> str:
    one, two, _ = hero_files(route)
    alt = HEROES[route][1]
    credit = HUB_PHOTO_CREDIT if route == HUB else esc(HERO_CREDIT)
    return (
        '<figure class="unr-lead-photo">'
        f'<img src="{one}" srcset="{one} 1200w, {two} 2400w" sizes="(max-width: 900px) calc(94vw - 40px), 842px" '
        f'alt="{esc(alt)}" width="1200" height="675" decoding="async" fetchpriority="high">'
        f'<figcaption>{credit}</figcaption></figure>'
    )


def og_image_url(route: str, root: Path = ROOT) -> str:
    import social_meta
    path = root / hero_files(route)[2].lstrip('/')
    url = BASE + hero_files(route)[2]
    return f'{url}?v={social_meta._vers(path)}' if path.is_file() else url


def with_image(graph: dict, route: str) -> dict:
    import copy
    graph = copy.deepcopy(graph)
    node = graph['@graph'][0]
    node['image'] = {
        '@type': 'ImageObject', 'url': BASE + hero_files(route)[0], 'width': 1200, 'height': 675,
        'caption': HEROES[route][1],
    }
    return graph


# ----------------------------------------------------------------- render and publish

def render_document(part: dict, menu, root: Path = ROOT) -> str:
    import build_players
    import site_nav
    import social_meta
    body = part['body']
    page = build_players.document(part['title'], part['description'], part['route'], body, with_image(part['graph'], part['route']), True, menu)
    page = site_nav.install(page, part['route'], menu)
    page = page.replace('<main id="content" class="wrap">', '<main id="content" class="wrap unr">', 1)
    if CSS_HREF not in page:
        page = page.replace('</head>', f'<link rel="stylesheet" href="{CSS_HREF}"></head>', 1)
    page = social_meta.social_block(page, og_image_url(part['route'], root), HEROES[part['route']][1], social_meta.W, social_meta.H)
    assert_no_em_dash(page, part['route'])
    return page


def parts(root: Path = ROOT) -> list[dict]:
    schedule = load_schedule(root)
    absences = load_absences(root)
    roster = load_roster(root)
    return [
        hub_part(root, schedule, absences, roster),
        schedule_part(root, schedule, roster),
        absences_part(root, absences, roster),
    ]


def downloads(root: Path = ROOT) -> dict[str, str]:
    schedule = load_schedule(root)
    absences = load_absences(root)
    files = {
        SCHEDULE_CSV: schedule_csv(schedule),
        SCHEDULE_ICS: schedule_ics(schedule),
        ABSENCES_CSV: absences_csv(absences),
        DICTIONARY: dictionary_text(schedule, absences),
    }
    for name, text in files.items():
        assert_no_em_dash(text, name)
    return files


SITEMAP_LINKS = (
    (HUB, 'Unrivaled 2027'),
    (SCHEDULE, 'Unrivaled 2027 schedule, TV and streaming'),
    (ABSENCES, 'Who is not playing in Unrivaled 2027'),
)


def ensure_xml_sitemap(root: Path, lastmod: str) -> None:
    path = root / 'pages-sitemap.xml'
    text = path.read_text(encoding='utf-8')
    # Each URL's lastmod matches that page's dateModified.
    dates = {
        HUB: lastmod,
        SCHEDULE: lastmod,
        ABSENCES: load_absences(root).get('checked', lastmod),
    }
    for route, _label in SITEMAP_LINKS:
        lastmod = dates[route]
        loc = BASE + route
        block = f'  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lastmod}</lastmod>\n  </url>\n'
        if f'<loc>{loc}</loc>' in text:
            text = re.sub(rf'(<loc>{re.escape(loc)}</loc>\s*<lastmod>)[^<]*(</lastmod>)', rf'\g<1>{lastmod}\g<2>', text)
            continue
        insert_at = text.rfind('</urlset>')
        for match in re.finditer(r'<loc>([^<]+)</loc>', text):
            if match.group(1) > loc:
                insert_at = text.rfind('  <url>', 0, match.start())
                break
        text = text[:insert_at] + block + text[insert_at:]
    assert_no_em_dash(text, 'pages-sitemap.xml')
    path.write_text(text, encoding='utf-8')


def ensure_html_sitemap(root: Path) -> None:
    """Same place build_players._sitemap_sections lists them: the Main list, after WNBL."""
    path = root / 'sitemap' / 'index.html'
    text = path.read_text(encoding='utf-8')
    for href, _label in SITEMAP_LINKS:
        text = re.sub(r'<li><a href="' + re.escape(href) + r'">[^<]*</a></li>', '', text)
    text = re.sub(r'<section class="section" id="also-listed"><h2>Also listed</h2><ul class="sitemap-list"></ul></section>', '', text)
    items = ''.join(f'<li><a href="{esc(href)}">{esc(label)}</a></li>' for href, label in SITEMAP_LINKS)
    anchor = '<li><a href="/wnbl/players/">WNBL players</a></li>'
    if anchor in text:
        text = text.replace(anchor, anchor + items, 1)
    else:
        main_end = text.index('</ul>', text.index('id="sitemap-main"'))
        text = text[:main_end] + items + text[main_end:]
    path.write_text(text, encoding='utf-8')


def patch_nav(root: Path) -> int:
    import site_nav
    from link_graph import iter_html, page_url
    menu = site_nav.build_menu(root)
    changed = 0
    for path in iter_html(root):
        original = path.read_text(encoding='utf-8')
        if 'http-equiv="refresh"' in original.lower():
            continue
        found = site_nav.extract_main_nav(original)
        if len(found) != 1:
            continue
        new = site_nav.render(menu, page_url(path.relative_to(root)))
        if found[0] == new:
            continue
        path.write_text(original.replace(found[0], new, 1), encoding='utf-8')
        changed += 1
    return changed


def rebuild_search(root: Path) -> None:
    import search_index
    text = search_index.document(root)
    path = root / 'search-index.json'
    if not path.is_file() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8')


def build(root: Path = ROOT, *, nav: bool = True, search: bool = True) -> list[str]:
    import site_nav
    stub = root / 'unrivaled' / 'index.html'
    stub.parent.mkdir(parents=True, exist_ok=True)
    if not stub.is_file():
        stub.write_text('<!doctype html><title>Unrivaled</title>', encoding='utf-8')
    menu = site_nav.build_menu(root)
    written = []
    for part in parts(root):
        rel = part['route'].strip('/') + '/index.html'
        out = root / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_document(part, menu, root), encoding='utf-8')
        written.append(rel)
    data_dir = root / DOWNLOADS.strip('/')
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, text in downloads(root).items():
        (data_dir / name).write_bytes(text.encode('utf-8'))
        written.append(f'{DOWNLOADS.strip("/")}/{name}')
    ensure_xml_sitemap(root, load_schedule(root)['checked'])
    ensure_html_sitemap(root)
    if nav:
        print(f'Menu updated on {patch_nav(root)} pages')
    if search:
        rebuild_search(root)
    return written


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    written = build(ROOT, nav='--no-nav' not in argv, search='--no-search' not in argv)
    for rel in written:
        print('wrote', rel)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
