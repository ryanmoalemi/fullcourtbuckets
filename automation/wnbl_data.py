#!/usr/bin/env python3
"""Official 2026-27 WNBL feed, normalized for the site.

Stats come from the public WNBL Rosetta feed. Curated sentences live in
data/wnbl/players-curated.json and are not written by this module.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'wnbl'
SEASON_URL = 'https://prod.rosetta.nbl.com.au/get/wnbl/season/current'
LEADERS_URL = 'https://prod.rosetta.nbl.com.au/get/wnbl/stats/leaders/for/season/id/{season_id}'
PLAYER_URL = 'https://prod.rosetta.nbl.com.au/get/wnbl/player/{player_id}'
HEADERS = {
    'Origin': 'https://www.wnbl.com.au',
    'Referer': 'https://www.wnbl.com.au/',
    'Accept': 'application/json',
    'User-Agent': 'FullCourtBuckets WNBL updater (fullcourtbuckets.com)',
}

# Existing /wnba/<slug>/ pages. These 15 get a WNBL section and no second profile.
FIFTEEN = (
    'georgia-amoore',
    'gianna-kneepkens',
    'madina-okot',
    'maddy-westbeld',
    'isobel-borlase',
    'jade-melbourne',
    'miela-sowah',
    'stephanie-talbot',
    'anneli-maley',
    'shay-ciezki',
    'teonni-key',
    'nyadiew-puoch',
    'kate-martin',
    'han-xu',
    'alex-wilson',
)
# The feed uses a longer form than the WNBA page slug.
NAME_ALIASES = {
    'madeline westbeld': 'maddy-westbeld',
}
TEAMS = (
    'Adelaide Lightning',
    'Bendigo Spirit',
    'UC Capitals',
    'Geelong Venom',
    'Perth Lynx',
    'Southside Melbourne Flyers',
    'Sydney Flames',
    'Tasmania Jewels',
    'Townsville Fire',
)
COUNTRIES = {
    'AUS': 'Australia',
    'USA': 'United States',
    'DEU': 'Germany',
    'CHN': 'China',
    'CAN': 'Canada',
    'NZL': 'New Zealand',
    'FRA': 'France',
    'ESP': 'Spain',
    'SRB': 'Serbia',
    'JPN': 'Japan',
    'KOR': 'South Korea',
    'GBR': 'United Kingdom',
    'ITA': 'Italy',
    'BRA': 'Brazil',
    'NGA': 'Nigeria',
    'SSD': 'South Sudan',
    'HUN': 'Hungary',
    'CZE': 'Czechia',
    'SWE': 'Sweden',
    'BEL': 'Belgium',
    'CRO': 'Croatia',
    'TUR': 'Turkey',
    'POL': 'Poland',
    'UKR': 'Ukraine',
}
POSITIONS = {
    'PG': ('point guard', 'Point guard'),
    'SG': ('shooting guard', 'Shooting guard'),
    'SF': ('small forward', 'Small forward'),
    'PF': ('power forward', 'Power forward'),
    'G': ('guard', 'Guard'),
    'F': ('forward', 'Forward'),
    'C': ('center', 'Center'),
    'GF': ('guard-forward', 'Guard-forward'),
    'FG': ('forward-guard', 'Forward-guard'),
    'FC': ('forward-center', 'Forward-center'),
    'CF': ('center-forward', 'Center-forward'),
}
MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)
FG_MIN = 20
FG3_MIN = 10
FT_MIN = 10
EM_DASH = '\u2014'


def norm_name(value: str) -> str:
    text = unicodedata.normalize('NFKD', value or '')
    text = text.encode('ascii', 'ignore').decode().casefold()
    return re.sub(r'[^a-z ]+', '', text).strip()


def slugify(first: str, last: str) -> str:
    text = unicodedata.normalize('NFKD', f'{first} {last}')
    text = text.encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-')


def one(value) -> float | None:
    """One decimal, half up. Python round() uses half-to-even, so 6.25 became 6.2."""
    if value is None or value == '':
        return None
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(str(value)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))


def average_from_total(total, games) -> float | None:
    """Per-game average from the counting total, rounded half up to one decimal."""
    if total is None or total == '' or not games:
        return None
    from decimal import Decimal, ROUND_HALF_UP
    shown = (Decimal(int(total)) / Decimal(int(games))).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
    return float(shown)


def whole(value) -> int | None:
    if value is None or value == '':
        return None
    return int(round(float(value)))


def rate_pct(value) -> float | None:
    """Feed shooting rates are 0-1. Store a percentage to one decimal, half up."""
    if value is None or value == '':
        return None
    from decimal import Decimal, ROUND_HALF_UP
    shown = (Decimal(str(value)) * Decimal(100)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
    return float(shown)


def pct_from_counts(made, attempts) -> float | None:
    if made is None or not attempts:
        return None
    from decimal import Decimal, ROUND_HALF_UP
    shown = (Decimal(100) * Decimal(int(made)) / Decimal(int(attempts))).quantize(
        Decimal('0.1'), rounding=ROUND_HALF_UP
    )
    return float(shown)


def signed(value) -> str:
    """Season plus-minus. Negatives use a minus sign so mobile tables do not tag them as a shortfall."""
    if value is None:
        return 'not listed'
    number = int(value)
    if number > 0:
        return f'+{number}'
    if number < 0:
        return f'\u2212{abs(number)}'
    return '0'


def num(value, digits: int = 1) -> str:
    if value is None:
        return 'not listed'
    return f'{float(value):.{digits}f}'


def pct_text(value) -> str:
    if value is None:
        return 'not listed'
    return f'{float(value):.1f}%'


def height_label(cm) -> str | None:
    if cm is None or cm == '':
        return None
    cm_i = int(round(float(cm)))
    inches = int(round(cm_i / 2.54))
    feet, rem = divmod(inches, 12)
    return f'{cm_i} cm ({feet} ft {rem} in)'


def long_date(iso: str | None) -> str | None:
    if not iso or len(iso) < 10:
        return None
    year, month, day = (int(part) for part in iso[:10].split('-'))
    return f'{MONTHS[month - 1]} {day}, {year}'


def country_name(code: str | None) -> str | None:
    if not code:
        return None
    return COUNTRIES.get(code.upper())


def position_phrase(code: str | None) -> str | None:
    if not code:
        return None
    found = POSITIONS.get(code.upper())
    return found[0] if found else None


def position_label(code: str | None) -> str | None:
    if not code:
        return None
    found = POSITIONS.get(code.upper())
    return found[1] if found else code


def ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')
    return f'{number}{suffix}'


def fetch_json(url: str) -> dict:
    request = Request(url, headers=HEADERS)
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode('utf-8'))


def fetch_ladder() -> dict:
    """Win-loss ladder from complete games on the official season feed.

    The standings endpoint does not list the current season. The match list
    on season/current does, and it is the same Rosetta host.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    payload = fetch_json(SEASON_URL)
    rows = payload.get('data') or []
    if not rows:
        raise RuntimeError('WNBL season/current returned no season.')
    season = rows[0]
    table: dict[str, dict] = {}
    for match in season.get('matches') or []:
        if match.get('match_status') != 'complete':
            continue
        home = (match.get('home_team') or {}).get('name') or ''
        away = (match.get('away_team') or {}).get('name') or ''
        if not home or not away:
            continue
        home_score, away_score = int(match['home_score']), int(match['away_score'])
        for name in (home, away):
            table.setdefault(name, {'wins': 0, 'losses': 0, 'diff': 0})
        if home_score == away_score:
            continue
        winner, loser, margin = (home, away, home_score - away_score) if home_score > away_score else (away, home, away_score - home_score)
        table[winner]['wins'] += 1
        table[winner]['diff'] += margin
        table[loser]['losses'] += 1
        table[loser]['diff'] -= margin
    order = sorted(table, key=lambda name: (-table[name]['wins'], table[name]['losses'], -table[name]['diff'], name))
    teams = []
    for rank, name in enumerate(order, 1):
        slug = slugify(name, '')
        teams.append({
            'rank': rank,
            'name': name,
            'wins': table[name]['wins'],
            'losses': table[name]['losses'],
            'point_diff': table[name]['diff'],
            'slug': slug,
            'href': f'/wnbl/#{slug}',
        })
    return {
        'updated': datetime.now(ZoneInfo('Australia/Sydney')).isoformat(timespec='seconds'),
        'source': SEASON_URL,
        'season': season.get('name') or '',
        'teams': teams,
    }


def fetch_season() -> dict:
    payload = fetch_json(SEASON_URL)
    rows = payload.get('data') or []
    if not rows:
        raise RuntimeError('WNBL season/current returned no season.')
    row = rows[0]
    return {
        'id': row['id'],
        'name': row.get('name') or '',
        'year': int(row.get('year') or 0),
        'start_date': (row.get('start_date') or '')[:10],
        'end_date': (row.get('end_date') or '')[:10],
        'label': season_label(row),
    }


def season_label(row: dict) -> str:
    start = (row.get('start_date') or '')[:4]
    end = (row.get('end_date') or '')[:4]
    if start and end and end != start:
        return f'{start}-{end[-2:]}'
    year = str(row.get('year') or start or '')
    return f'{year}-{str(int(year) + 1)[-2:]}' if year.isdigit() else '2026-27'


def fetch_leaders(season_id: str) -> list:
    payload = fetch_json(LEADERS_URL.format(season_id=season_id))
    return list(payload.get('data') or [])


# Team codes used by the official WNBL site's per-team statistics feed.
TEAM_CODES = ('ADL', 'BEN', 'GEE', 'PER', 'SMF', 'SYD', 'TAS', 'TSV', 'UCC')


def fetch_team_leaders(season_id: str) -> list:
    rows = []
    base = LEADERS_URL.format(season_id=season_id)
    for code in TEAM_CODES:
        payload = fetch_json(f'{base}/team/{code}?limit=500&offset=0')
        team_rows = list(payload.get('data') or [])
        if not team_rows:
            raise RuntimeError(f'WNBL team statistics feed returned no players for {code}.')
        rows.extend(team_rows)
    return rows


def jersey_text(value) -> str | None:
    """Official jersey values sometimes arrive as 4.0. Show 4."""
    if value is None or value == '':
        return None
    text = str(value).strip()
    if re.fullmatch(r'\d+\.0', text):
        text = text[:-2]
    return text or None


def fetch_profile(player_id: str) -> dict:
    payload = fetch_json(PLAYER_URL.format(player_id=player_id))
    rows = payload.get('data') or []
    if not rows:
        return {}
    row = rows[0]
    return {
        'id': row.get('id') or player_id,
        'birth_date': (row.get('date_of_birth') or '')[:10] or None,
        'height_cm': whole(row.get('height')),
        'nationality_code': (row.get('nationality_code') or '') or None,
        'position': (row.get('latest_playing_position') or row.get('playing_position') or '') or None,
        'jersey': jersey_text(row.get('latest_jersey_number') or row.get('jersey_number')),
        'gender': row.get('gender') or None,
    }


def in_season(season: dict, today: date | None = None, force: bool = False, grace_days: int = 3) -> bool:
    if force:
        return True
    today = today or date.today()
    start = date.fromisoformat(season['start_date'])
    end = date.fromisoformat(season['end_date']) + timedelta(days=grace_days)
    return start <= today <= end


def index_names(root: Path) -> dict[str, str]:
    path = root / 'data' / 'wnba' / 'players-index.json'
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    names = {}
    for entry in data.get('players') or []:
        slug = entry.get('slug')
        name = str(entry.get('name') or '').strip()
        if slug and name:
            names[norm_name(name)] = slug
    return names


def _unique_slug(base: str, used: set[str]) -> str:
    slug = base or 'player'
    if slug not in used:
        used.add(slug)
        return slug
    number = 2
    while f'{slug}-{number}' in used:
        number += 1
    slug = f'{slug}-{number}'
    used.add(slug)
    return slug


def normalize_leaders(rows: list, root: Path) -> list[dict]:
    names = index_names(root)
    fifteen = set(FIFTEEN)
    used: set[str] = set()
    players = []
    for row in rows:
        person = row.get('player') or {}
        team = row.get('team') or {}
        first = str(person.get('first_name') or '').strip()
        last = str(person.get('last_name') or '').strip()
        name = f'{first} {last}'.strip()
        key = norm_name(name)
        wnba_slug = NAME_ALIASES.get(key) or names.get(key)
        if wnba_slug not in fifteen:
            wnba_slug = None
        base = wnba_slug or slugify(first, last)
        slug = _unique_slug(base, used)
        games = whole(row.get('games')) or 0
        players.append({
            'id': person.get('id'),
            'slug': slug,
            'wnba_slug': wnba_slug,
            'name': name,
            'first_name': first,
            'last_name': last,
            'team': team.get('name') or '',
            'team_id': team.get('id'),
            'team_color': team.get('color_primary') or '',
            'image': person.get('external_player_image') or '',
            'g': games,
            'gs': whole(row.get('games_started')) or 0,
            'minutes': one(row.get('minutes')),
            'mpg': one(row.get('minutes_average')),
            'pts': whole(row.get('points')) or 0,
            'ppg': average_from_total(whole(row.get('points')) or 0, games) if games else one(row.get('points_average')),
            'reb': whole(row.get('rebounds')) or 0,
            'rpg': average_from_total(whole(row.get('rebounds')) or 0, games) if games else one(row.get('rebounds_average')),
            'ast': whole(row.get('assists')) or 0,
            'apg': average_from_total(whole(row.get('assists')) or 0, games) if games else one(row.get('assists_average')),
            'stl': whole(row.get('steals')) or 0,
            'spg': average_from_total(whole(row.get('steals')) or 0, games) if games else one(row.get('steals_average')),
            'blk': whole(row.get('blocks')) or 0,
            'bpg': average_from_total(whole(row.get('blocks')) or 0, games) if games else one(row.get('blocks_average')),
            'fgm': whole(row.get('field_goals_made')) or 0,
            'fga': whole(row.get('field_goals_attempted')) or 0,
            'fg_pct': pct_from_counts(whole(row.get('field_goals_made')) or 0, whole(row.get('field_goals_attempted')) or 0),
            'fg3m': whole(row.get('three_points_made')) or 0,
            'fg3a': whole(row.get('three_points_attempted')) or 0,
            'fg3_pct': pct_from_counts(whole(row.get('three_points_made')) or 0, whole(row.get('three_points_attempted')) or 0),
            'ftm': whole(row.get('free_throws_made')) or 0,
            'fta': whole(row.get('free_throws_attempted')) or 0,
            'ft_pct': pct_from_counts(whole(row.get('free_throws_made')) or 0, whole(row.get('free_throws_attempted')) or 0),
            'plus_minus': whole(row.get('plus_minus')),
            'efficiency': one(row.get('efficiency')),
            'efficiency_average': one(row.get('efficiency_average')),
        })
    players.sort(key=lambda item: (item['team'], item['last_name'], item['first_name']))
    return players


def href_for(player: dict, published: set[str]) -> str:
    if player.get('wnba_slug'):
        return f"/wnba/{player['wnba_slug']}/"
    if player['slug'] in published:
        return f"/wnbl/players/{player['slug']}/"
    return ''


def load_curated(root: Path) -> dict:
    path = root / 'data' / 'wnbl' / 'players-curated.json'
    if not path.is_file():
        return {'version': 1, 'players': {}}
    return json.loads(path.read_text(encoding='utf-8'))


def published_slugs(root: Path) -> list[str]:
    players = load_curated(root).get('players') or {}
    return [slug for slug in players if isinstance(players[slug], dict)]


def require_fifteen(players: list[dict]) -> None:
    found = {player['wnba_slug'] for player in players if player.get('wnba_slug')}
    missing = [slug for slug in FIFTEEN if slug not in found]
    if missing:
        raise RuntimeError('WNBL feed is missing WNBA crossovers: ' + ', '.join(missing))
    counts: dict[str, int] = {}
    for player in players:
        slug = player.get('wnba_slug')
        if slug:
            counts[slug] = counts.get(slug, 0) + 1
    dupes = [slug for slug, count in counts.items() if count != 1]
    if dupes:
        raise RuntimeError('More than one feed row matched: ' + ', '.join(dupes))


def rank_map(pairs: list[tuple[str, float]]) -> dict[str, dict]:
    valid = [(slug, value) for slug, value in pairs if value is not None]
    total = len(valid)
    out = {}
    for slug, value in valid:
        lower = sum(1 for _, other in valid if other < value)
        rank = 1 + sum(1 for _, other in valid if other > value)
        percentile = round(100 * lower / total) if total else 0
        out[slug] = {'rank': rank, 'of': total, 'lower': lower, 'percentile': percentile}
    return out


def build_ranks(players: list[dict]) -> dict[str, dict]:
    active = [player for player in players if player.get('g')]
    specs = (
        ('ppg', 'ppg', None, 0),
        ('rpg', 'rpg', None, 0),
        ('apg', 'apg', None, 0),
        ('spg', 'spg', None, 0),
        ('bpg', 'bpg', None, 0),
        ('mpg', 'mpg', None, 0),
        ('plus_minus', 'plus_minus', None, 0),
        ('fg_pct', 'fg_pct', 'fga', FG_MIN),
        ('fg3_pct', 'fg3_pct', 'fg3a', FG3_MIN),
        ('ft_pct', 'ft_pct', 'fta', FT_MIN),
    )
    by_stat = {}
    for key, field, attempt, minimum in specs:
        pool = active
        if attempt:
            pool = [player for player in active if (player.get(attempt) or 0) >= minimum]
        by_stat[key] = rank_map([(player['slug'], player.get(field)) for player in pool])
    ranks = {}
    for player in active:
        ranks[player['slug']] = {
            key: by_stat[key].get(player['slug']) for key, *_rest in specs
        }
    return ranks


def _counting_average(rows: list[dict], key: str):
    """Per game from the recovered counting total, rounded half up.

    Provider rows store a short decimal of total/games. Multiplying that float
    and calling Python round() turns 2.15 into 2.1, so 84 points in 39 games
    printed as 2.1 instead of 2.2. Recover the integer total first.
    """
    from decimal import Decimal, ROUND_HALF_UP
    import per_game
    total = 0
    games = 0
    for row in rows:
        played = row.get('games_played') or 0
        part = per_game.counting_total(row.get(key), played)
        if part is None:
            continue
        total += part
        games += int(played)
    if not games:
        return None
    shown = (Decimal(total) / Decimal(games)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
    return float(shown)


def _pct_from_counts(rows: list[dict], made: str, att: str):
    makes = 0.0
    attempts = 0.0
    for row in rows:
        games = row.get('games_played') or 0
        if not games:
            continue
        if not isinstance(row.get(made), (int, float)) or not isinstance(row.get(att), (int, float)):
            continue
        makes += float(row[made]) * games
        attempts += float(row[att]) * games
    if attempts <= 0:
        return None
    return pct_from_counts(round(makes), round(attempts))


def wnba_line(root: Path, slug: str) -> dict | None:
    path = root / 'data' / 'wnba' / 'players' / f'{slug}.json'
    if not path.is_file():
        return None
    profile = json.loads(path.read_text(encoding='utf-8'))
    rows = [
        row for row in profile.get('season_stats') or []
        if row.get('season') == 2026 and row.get('season_type') == 2
    ]
    if not rows:
        return None
    games = sum(row.get('games_played') or 0 for row in rows)
    teams = []
    for row in rows:
        team = row.get('team') or {}
        label = team.get('full_name') or team.get('abbreviation') or ''
        abbr = team.get('abbreviation') or ''
        if label and label not in [item[0] for item in teams]:
            teams.append((label, abbr, row.get('games_played') or 0))
    return {
        'g': games,
        'mpg': _counting_average(rows, 'min'),
        'ppg': _counting_average(rows, 'pts'),
        'rpg': _counting_average(rows, 'reb'),
        'apg': _counting_average(rows, 'ast'),
        'fg_pct': _pct_from_counts(rows, 'fgm', 'fga'),
        'fg3_pct': _pct_from_counts(rows, 'fg3m', 'fg3a'),
        'ft_pct': _pct_from_counts(rows, 'ftm', 'fta'),
        'teams': [{'name': name, 'abbr': abbr, 'g': games_n} for name, abbr, games_n in teams],
    }


def team_abbrs(line: dict | None) -> str:
    if not line or not line.get('teams'):
        return 'not listed'
    return ' / '.join(team['abbr'] or team['name'] for team in line['teams'])


def read_json(path: Path, default):
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + '\n'
    if EM_DASH in text:
        raise RuntimeError(f'Refusing to write an em dash into {path}')
    path.write_text(text, encoding='utf-8')


def content_hash(payload) -> str:
    import hashlib
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]


def stamp_updated(root: Path, digest: str, today: str) -> str:
    """Keep the visible date until the normalized feed actually changes."""
    path = root / 'data' / 'wnbl' / 'meta.json'
    meta = read_json(path, {})
    if meta.get('hash') != digest:
        meta = {'hash': digest, 'updated': today}
        write_json(path, meta)
    return meta.get('updated') or today


def parse_updated(value: str) -> str:
    try:
        year, month, day = (int(part) for part in value.split('-'))
    except ValueError:
        return value
    return f'{MONTHS[month - 1]} {day}, {year}'


def assert_no_em_dash(text: str, label: str) -> None:
    if EM_DASH in text or '&mdash;' in text.lower():
        raise RuntimeError(f'Em dash in {label}')
