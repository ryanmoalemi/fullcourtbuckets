#!/usr/bin/env python3
"""Rebuild the weekly WNBA-in-the-WNBL roundup from official box scores.

The layout (evergreen H1, one table, cards, per-40 comparison, scatter, mobile
sort) is produced here. voice.md and beats.json are the only hand-written
facts. A weekly run must not invent a beat or replace the opinion.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from per_game import counting_total  # noqa: E402
import wnbl_data as data  # noqa: E402

SLUG = 'wnba-players-in-wnbl-weekly-stats'
ARTICLE = ROOT / 'content' / 'articles' / SLUG
NEWS_DATA = ROOT / 'news' / SLUG / 'data'
MATCHES_URL = 'https://prod.rosetta.nbl.com.au/get/wnbl/matches/in/season/{year}/all'
MATCH_URL = 'https://prod.rosetta.nbl.com.au/get/match/{external_id}'
GAME_URL = 'https://www.wnbl.com.au/game?id={external_id}'
SYDNEY = ZoneInfo('Australia/Sydney')
LAYOUT_VERSION = 2
PROSPECTS = (
    'saffron-shiels',
    'shyla-heal',
    'jazmin-shelley',
    'isabelle-bourne',
    'madison-ryan',
    'maddison-rocci',
    'unique-thompson',
    'charlise-dunn',
)
SHORT = {
    'Adelaide Lightning': 'Adelaide',
    'Bendigo Spirit': 'Bendigo',
    'Geelong Venom': 'Geelong',
    'Perth Lynx': 'Perth',
    'Southside Melbourne Flyers': 'Southside',
    'Sydney Flames': 'Sydney',
    'Tasmania Jewels': 'Tasmania',
    'Townsville Fire': 'Townsville',
    'UC Capitals': 'UC Capitals',
}
# Rotation is a 2026 regular-season player with both bars. Documented in the notes.
ROTATION_GAMES = 20
ROTATION_MPG = Decimal('15.0')
TEAMS = [
    'atlanta-dream', 'toronto-tempo', 'new-york-liberty', 'washington-mystics',
    'phoenix-mercury', 'golden-state-valkyries', 'seattle-storm', 'portland-fire',
    'connecticut-sun', 'las-vegas-aces', 'los-angeles-sparks', 'chicago-sky',
]


def half(value: Decimal) -> float:
    return float(value.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))


def average(total: int, games: int):
    if not games:
        return None
    return half(Decimal(total) / Decimal(games))


def rate(made: int, attempts: int):
    if not attempts:
        return None
    return half(Decimal(100) * Decimal(made) / Decimal(attempts))


def per40(total, minutes: Decimal):
    if total is None or minutes <= 0:
        return None
    return half(Decimal(total) / minutes * Decimal(40))


def true_shooting(points, fga, fta):
    """Points divided by two times (FGA + 0.44 FTA), as a percent."""
    if points is None or fga is None or fta is None:
        return None
    denom = Decimal(2) * (Decimal(fga) + Decimal('0.44') * Decimal(fta))
    if denom == 0:
        return None
    return half(Decimal(100) * Decimal(points) / denom)


def minutes_seconds(value) -> int:
    text = str(value or '').strip()
    if not text:
        return 0
    if text.startswith('PT'):
        hours = re.search(r'(\d+)H', text)
        mins = re.search(r'(\d+)M', text)
        secs = re.search(r'(\d+(?:\.\d+)?)S', text)
        total = 0
        if hours:
            total += int(hours.group(1)) * 3600
        if mins:
            total += int(mins.group(1)) * 60
        if secs:
            total += int(Decimal(secs.group(1)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
        return total
    if ':' in text:
        parts = text.split(':')
        return int(parts[0]) * 60 + int(parts[1])
    return int(Decimal(text).quantize(Decimal('1'), rounding=ROUND_HALF_UP)) * 60


def short_team(name: str) -> str:
    if name in SHORT:
        return SHORT[name]
    if name.startswith('UC '):
        return name
    return name.split(' ')[0]


def pretty_date(day) -> str:
    return f'{data.MONTHS[day.month - 1][:3]}. {day.day}, {day.year}'


def pretty_day(day) -> str:
    return f'{data.MONTHS[day.month - 1][:3]}. {day.day}'


def tag_for(line: dict | None) -> str:
    """Rotation, Roster bubble, or Draft stash. The notes state the bars."""
    if not line or not line.get('g'):
        return 'Draft stash'
    mpg = Decimal(str(line['mpg'])) if line.get('mpg') is not None else Decimal(0)
    if int(line['g']) >= ROTATION_GAMES and mpg >= ROTATION_MPG:
        return 'Rotation'
    return 'Roster bubble'


def role_line(tag: str, line: dict | None) -> str:
    if tag == 'Draft stash' or not line or not line.get('g'):
        return 'Draft stash. No 2026 regular-season games.'
    return f"{tag}. {line['g']} games, {line['mpg']:.1f} minutes a game in 2026."


def wnba_totals(root: Path, slug: str) -> dict | None:
    path = root / 'data' / 'wnba' / 'players' / f'{slug}.json'
    if not path.is_file():
        return None
    profile = json.loads(path.read_text(encoding='utf-8'))
    rows = [
        row for row in profile.get('season_stats') or []
        if row.get('season') == 2026 and row.get('season_type') == 2 and (row.get('games_played') or 0)
    ]
    if not rows:
        return None
    line = data.wnba_line(root, slug)
    if not line:
        return None

    def total(key: str):
        summed = 0
        for row in rows:
            part = counting_total(row.get(key), row.get('games_played') or 0)
            if part is None:
                return None
            summed += part
        return summed

    minutes = total('min')
    points = total('pts')
    fga = total('fga')
    fta = total('fta')
    if slug == 'teonni-key' and points != 84:
        raise RuntimeError(f'Teonni Key 2026 points recovered as {points}, expected 84')
    return {
        'g': line['g'],
        'mpg': line['mpg'],
        'ppg': line['ppg'],
        'team': data.team_abbrs(line),
        'minutes': minutes,
        'pts': points,
        'fga': fga,
        'fta': fta,
        'pts40': per40(points, Decimal(minutes)) if minutes else None,
        'ts': true_shooting(points, fga, fta),
    }


def site_name(root: Path, slug: str, feed_name: str) -> str:
    path = root / 'data' / 'wnba' / 'players' / f'{slug}.json'
    if not path.is_file():
        return feed_name
    player = json.loads(path.read_text(encoding='utf-8')).get('player') or {}
    name = f"{player.get('first_name') or ''} {player.get('last_name') or ''}".strip()
    return name or feed_name


def _blank():
    return {
        'seconds': 0, 'g': 0, 'pts': 0, 'reb': 0, 'ast': 0, 'plus_minus': 0,
        'fgm': 0, 'fga': 0, 'fg3m': 0, 'fg3a': 0, 'ftm': 0, 'fta': 0,
        'team': '', 'games': [],
    }


def _cached_match(external_id: str) -> dict:
    """Reuse a box score already fetched in this VM. CI starts with an empty cache."""
    folder = Path('/tmp/wnbl-box-cache')
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{external_id}.json'
    if path.is_file():
        return json.loads(path.read_text(encoding='utf-8'))
    payload = data.fetch_json(MATCH_URL.format(external_id=external_id))
    path.write_text(json.dumps(payload), encoding='utf-8')
    return payload


def fetch_bundle(root: Path) -> dict:
    """Season totals and the latest completed round, from official whole-game rows."""
    season = data.fetch_season()
    payload = data.fetch_json(MATCHES_URL.format(year=season['year'] or 2026))
    matches = list(payload.get('data') or [])
    now = datetime.now(timezone.utc)
    played = []
    upcoming = []
    for match in matches:
        rnd = str(match.get('round') or '')
        if not rnd.isdigit():
            continue
        start = datetime.fromisoformat(match['start_time']).replace(tzinfo=timezone.utc)
        item = {
            'round': int(rnd),
            'start': start.astimezone(SYDNEY),
            'external_id': match.get('external_id'),
            'status': match.get('match_status'),
            'home_score': match.get('home_score'),
            'away_score': match.get('away_score'),
            'home': (match.get('home_team') or {}).get('name') or '',
            'away': (match.get('away_team') or {}).get('name') or '',
        }
        complete = item['status'] == 'complete' and item['home_score'] not in (None, '') and start <= now
        if complete:
            played.append(item)
        elif start > now:
            upcoming.append(item)
    if not played:
        raise RuntimeError('No completed WNBL regular-season games on the feed.')
    played.sort(key=lambda item: item['start'])
    latest = max(item['round'] for item in played)
    last_game = played[-1]['start'].date()
    window_start = last_game - timedelta(days=6)
    round_matches = [match for match in matches if str(match.get('round') or '') == str(latest)]
    round_complete = bool(round_matches) and all(
        match.get('match_status') == 'complete' and match.get('home_score') not in (None, '')
        for match in round_matches
    )
    names = data.index_names(root)
    published = set(data.published_slugs(root))
    totals: dict[str, dict] = {}
    for index, match in enumerate(played, start=1):
        if index == 1 or index % 10 == 0 or index == len(played):
            print(f'Box score {index}/{len(played)} round {match["round"]}', flush=True)
        box = _cached_match(match['external_id'])
        rows = (box.get('data') or [{}])[0].get('player_match_statistics') or []
        for row in rows:
            if str(row.get('period')) != '0':
                continue
            # A did-not-play row can still say participated. Zero minutes is not a game.
            if minutes_seconds(row.get('minutes')) == 0:
                continue
            person = row.get('player') or {}
            first = str(person.get('first_name') or '').strip()
            last = str(person.get('last_name') or '').strip()
            feed_name = f'{first} {last}'.strip()
            key = data.norm_name(feed_name)
            wnba_slug = data.NAME_ALIASES.get(key) or names.get(key)
            if wnba_slug not in data.FIFTEEN:
                wnba_slug = None
            slug = wnba_slug or data.slugify(first, last)
            if slug not in data.FIFTEEN and slug not in PROSPECTS:
                continue
            bucket = totals.setdefault(slug, _blank())
            team = (row.get('team') or {}).get('name') or ''
            bucket['team'] = team or bucket['team']
            bucket['name'] = site_name(root, slug, feed_name) if wnba_slug else feed_name
            bucket['wnba_slug'] = wnba_slug
            bucket['slug'] = slug
            seconds = minutes_seconds(row.get('minutes_string') or row.get('minutes'))
            bucket['seconds'] += seconds
            bucket['g'] += 1
            bucket['pts'] += int(row.get('points') or 0)
            bucket['reb'] += int(row.get('rebounds') or 0)
            bucket['ast'] += int(row.get('assists') or 0)
            bucket['plus_minus'] += int(row.get('plus_minus') or 0)
            bucket['fgm'] += int(row.get('field_goals_made') or 0)
            bucket['fga'] += int(row.get('field_goals_attempted') or 0)
            bucket['fg3m'] += int(row.get('three_points_made') or 0)
            bucket['fg3a'] += int(row.get('three_points_attempted') or 0)
            bucket['ftm'] += int(row.get('free_throws_made') or 0)
            bucket['fta'] += int(row.get('free_throws_attempted') or 0)
            in_week = match['start'].date() >= window_start
            if round_complete:
                if match['round'] != latest:
                    continue
            elif not in_week:
                continue
            her_home = team == match['home']
            her_score = int(match['home_score'] if her_home else match['away_score'])
            opp_score = int(match['away_score'] if her_home else match['home_score'])
            opponent = short_team(match['away'] if her_home else match['home'])
            bucket['games'].append({
                'date': match['start'].date(),
                'opponent': opponent,
                'away': not her_home,
                'won': her_score > opp_score,
                'her_score': her_score,
                'opp_score': opp_score,
                'pts': int(row.get('points') or 0),
                'reb': int(row.get('rebounds') or 0),
                'ast': int(row.get('assists') or 0),
                'fgm': int(row.get('field_goals_made') or 0),
                'fga': int(row.get('field_goals_attempted') or 0),
                'fg3m': int(row.get('three_points_made') or 0),
                'fg3a': int(row.get('three_points_attempted') or 0),
                'ftm': int(row.get('free_throws_made') or 0),
                'fta': int(row.get('free_throws_attempted') or 0),
                'seconds': seconds,
                'url': GAME_URL.format(external_id=match['external_id']),
            })
    missing = [slug for slug in data.FIFTEEN if slug not in totals]
    if missing:
        raise RuntimeError('Box scores are missing WNBA crossovers: ' + ', '.join(missing))
    quiet = [slug for slug in PROSPECTS if slug not in totals]
    if quiet:
        print('Prospects with no box-score minutes: ' + ', '.join(quiet))
    players = [_finish(root, totals[slug]) for slug in data.FIFTEEN]
    prospects = [_finish(root, totals[slug]) for slug in PROSPECTS if slug in totals]
    upcoming.sort(key=lambda item: item['start'])
    next_game = upcoming[0] if upcoming else None
    next_round = next_game['round'] if next_game else None
    next_start = next_game['start'].date() if next_game else None
    return {
        'round': latest,
        'round_complete': round_complete,
        'window_start': window_start,
        'games': len(played),
        'last_game': last_game,
        'next_round': next_round,
        'next_start': next_start,
        'players': players,
        'prospects': prospects,
        'published': published,
    }


def _finish(root: Path, bucket: dict) -> dict:
    minutes = (Decimal(bucket['seconds']) / Decimal(60))
    shown_minutes = half(minutes) if bucket['seconds'] else 0.0
    games = bucket['g']
    wnba = wnba_totals(root, bucket['slug']) if bucket.get('wnba_slug') else None
    tag = tag_for(wnba)
    row = {
        'slug': bucket['slug'],
        'wnba_slug': bucket.get('wnba_slug'),
        'name': bucket.get('name') or bucket['slug'],
        'team': short_team(bucket['team']),
        'group': 'wnba' if bucket.get('wnba_slug') else 'prospect',
        'g': games,
        'minutes': shown_minutes,
        'pts': bucket['pts'],
        'reb': bucket['reb'],
        'ast': bucket['ast'],
        'plus_minus': bucket['plus_minus'],
        'mpg': per_game_minutes(bucket['seconds'], games),
        'ppg': average(bucket['pts'], games),
        'rpg': average(bucket['reb'], games),
        'apg': average(bucket['ast'], games),
        'fgm': bucket['fgm'],
        'fga': bucket['fga'],
        'fg_pct': rate(bucket['fgm'], bucket['fga']),
        'fg3m': bucket['fg3m'],
        'fg3a': bucket['fg3a'],
        'fg3_pct': rate(bucket['fg3m'], bucket['fg3a']),
        'ftm': bucket['ftm'],
        'fta': bucket['fta'],
        'ft_pct': rate(bucket['ftm'], bucket['fta']),
        'pts40': per40(bucket['pts'], minutes) if bucket['seconds'] else None,
        'fga40': per40(bucket['fga'], minutes) if bucket['seconds'] else None,
        'ts': true_shooting(bucket['pts'], bucket['fga'], bucket['fta']),
        'tag': tag,
        'wnba': wnba,
        'role': role_line(tag, wnba),
        'round_games': sorted(bucket['games'], key=lambda game: (-game['pts'], -game['seconds'])),
        'href': f"/wnba/{bucket['slug']}/" if bucket.get('wnba_slug') else (
            f"/wnbl/players/{bucket['slug']}/" if bucket['slug'] in data.published_slugs(root) else ''
        ),
    }
    return row


def per_game_minutes(seconds: int, games: int):
    if not games or not seconds:
        return None
    # Minutes per game from total seconds, half up to one decimal.
    return half(Decimal(seconds) / Decimal(games) / Decimal(60))


def _num(value, digits=1) -> str:
    if value is None:
        return ''
    return f'{float(value):.{digits}f}'


def _link(player: dict) -> str:
    if player['href']:
        return f"[{player['name']}]({player['href']})"
    return player['name']


def _round_cell(player: dict) -> str:
    games = player['round_games']
    if not games:
        return 'Did not play'
    game = games[0]
    mark = 'W' if game['won'] else 'L'
    place = 'at' if game.get('away') else 'vs'
    return (
        f"[{game['pts']} pts, {game['reb']} reb, {game['ast']} ast {place} {game['opponent']}]({game['url']}), "
        f"{pretty_day(game['date'])} ({mark} {game['her_score']}-{game['opp_score']})"
    )


def _other_note(player: dict) -> str:
    games = player['round_games']
    if len(games) < 2:
        if not games:
            return 'Did not play. The reason is not reported.'
        return ''
    bits = []
    for game in games[1:]:
        bits.append(
            f"{pretty_day(game['date'])}: {game['pts']} pts, {game['reb']} reb, {game['ast']} ast "
            f"({game['fgm']}-{game['fga']} FG)"
        )
    return '; '.join(bits)


def _sort_key(player: dict):
    return (-(player['ppg'] or 0), -(player['pts40'] or 0), player['name'])


def _cards(players: list[dict], prospects: list[dict], beats: dict, round_complete: bool = True) -> str:
    ranked = sorted(players, key=_sort_key)
    by_round = sorted(players, key=lambda player: (-(player['round_games'][0]['pts'] if player['round_games'] else -1), player['name']))
    lead = by_round[0]
    game = lead['round_games'][0]
    verb = 'win over' if game['won'] else 'loss to'
    cards = [(
        lead['name'], f"{lead['team']}, {pretty_day(game['date'])}",
        [(str(game['pts']), 'PTS'), (str(game['reb']), 'REB'), (str(game['ast']), 'AST')],
        f"{game['fgm']}-of-{game['fga']} in the {verb} {game['opponent']}.",
        lead['slug'] if lead.get('wnba_slug') else '',
    )]
    shooters = [player for player in ranked if (player['fg3a'] or 0) >= 20 and player['fg3_pct'] is not None]
    shooter = max(shooters, key=lambda player: player['fg3_pct']) if shooters else ranked[1]
    cards.append((
        shooter['name'], f"{shooter['team']}, {shooter['g']} games",
        [(f"{shooter['fg3_pct']:.1f}%", '3P'), (str(shooter['pts']), 'PTS'), (str(shooter['g']), 'G')],
        f"{shooter['fg3m']}-of-{shooter['fg3a']} from three. {shooter['pts']} points in {shooter['g']} games.",
        shooter['slug'] if shooter.get('wnba_slug') else '',
    ))
    beat_slug = next((
        slug for slug in beats
        if beat_kind(beats, slug) != 'injury' and any(player['slug'] == slug for player in players)
    ), '')
    beat_player = next(player for player in players if player['slug'] == beat_slug) if beat_slug else ranked[2]
    note = beat_text(beats, beat_player['slug']) or 'not reported'
    beat_game = None
    for candidate in beat_player['round_games']:
        if pretty_day(candidate['date']) in note:
            beat_game = candidate
            break
    if beat_game is None and beat_player['round_games']:
        beat_game = beat_player['round_games'][0]
    if beat_game:
        cards.append((
            beat_player['name'], f"{beat_player['team']}, {pretty_day(beat_game['date'])}",
            [(str(beat_game['pts']), 'PTS'), (f"{beat_game['fgm']}-{beat_game['fga']}", 'FG'), (f"{beat_game['seconds'] // 60}:{beat_game['seconds'] % 60:02d}", 'MIN')],
            note,
            beat_player['slug'] if beat_player.get('wnba_slug') else '',
        ))
    prospect_pool = [player for player in prospects if player['round_games']] or prospects
    if prospect_pool:
        prospect = max(prospect_pool, key=lambda player: (player['round_games'][0]['pts'] if player['round_games'] else -1, player['ppg'] or 0))
        prospect_games = prospect['round_games']
        span = 'this week' if not round_complete else 'this round'
        if len(prospect_games) >= 2:
            cards.append((
                prospect['name'], f"{prospect['team']}, {span}",
                [(str(prospect_games[0]['pts']), 'High'), (str(prospect_games[1]['pts']), 'Other'), (str(prospect['g']), 'G')],
                f"Not one of the 15. {prospect_games[0]['pts']} and {prospect_games[1]['pts']} {span}.",
                '',
            ))
        elif prospect_games:
            cards.append((
                prospect['name'], f"{prospect['team']}, {span}",
                [(str(prospect_games[0]['pts']), 'PTS'), (str(prospect['g']), 'G'), (prospect['tag'], 'Tag')],
                f"Not one of the 15. {prospect['pts']} points in {prospect['g']} games.",
                '',
            ))
    lines = ['!open: wnbl-card-grid']
    for name, identity, tiles, takeaway, slug in cards[:4]:
        tile_text = ' | '.join(f'{value}={label}' for value, label in tiles)
        lines.append(f'!card: {name} | {identity} | {tile_text} | {takeaway} |  | {slug}')
    lines.append('!close:')
    return '\n'.join(lines)


def _table(players: list[dict], rnd: int, game_column: str | None = None) -> str:
    header = f'| Player | WNBL team | 2026 WNBA team | G | MPG | PPG | Tag | {game_column or f"Round {rnd} game"} |'
    align = '| --- | --- | --- | ---: | ---: | ---: | --- | --- |'
    rows = [header, align]
    for player in sorted(players, key=_sort_key):
        wnba_team = (player['wnba'] or {}).get('team') or 'not reported'
        rows.append(
            '| {name} | {team} | {wnba} | {g} | {mpg} | {ppg} | {tag} | {game} |'.format(
                name=_link(player),
                team=player['team'],
                wnba=wnba_team,
                g=player['g'],
                mpg=_num(player['mpg']),
                ppg=_num(player['ppg']),
                tag=player['tag'],
                game=_round_cell(player),
            )
        )
    return '\n'.join(rows)


def _compare(players: list[dict], beats: dict, round_complete: bool = True) -> str:
    header = '| Player | WNBL per 40 | WNBA per 40 | Role | This round |' if round_complete else '| Player | WNBL per 40 | WNBA per 40 | Role | This week |'
    align = '| --- | --- | --- | --- | --- |'
    rows = [header, align]
    for player in sorted(players, key=_sort_key):
        wnba = player['wnba'] or {}
        wnbl_text = _rate_text(player.get('pts40'), player.get('ts'))
        wnba_text = _rate_text(wnba.get('pts40'), wnba.get('ts')) if wnba else 'not reported'
        beat = beat_text(beats, player['slug']) or 'not reported'
        rows.append(f"| {_link(player)} | {wnbl_text} | {wnba_text} | {player['role']} | {beat} |")
    return '\n'.join(rows)


def _rate_text(pts40, ts) -> str:
    if pts40 is None and ts is None:
        return 'not reported'
    pts = f'{pts40:.1f} pts' if pts40 is not None else 'points not reported'
    shooting = f'{ts:.1f}% TS' if ts is not None else 'TS not reported'
    return f'{pts}, {shooting}'


def beat_text(beats: dict, slug: str) -> str:
    raw = beats.get(slug)
    if isinstance(raw, dict):
        return str(raw.get('text') or '')
    return str(raw or '')


def beat_kind(beats: dict, slug: str) -> str:
    """Injury and slump notes never compete for the lead. Streaks and records do."""
    raw = beats.get(slug)
    if isinstance(raw, dict) and raw.get('kind'):
        return str(raw['kind'])
    text = beat_text(beats, slug).lower()
    if re.search(r'injur|did not return|out for the', text):
        return 'injury'
    if re.search(r'straight|record', text):
        return 'streak'
    return 'note'


def _best_game(player: dict, beats: dict):
    """Highest-scoring round line. A low box (under 10 points) is not a standout."""
    games = [game for game in player.get('round_games') or [] if game['pts'] >= 10]
    if not games:
        return None
    text = beat_text(beats, player['slug'])
    for game in games:
        if text and pretty_day(game['date']) in text and beat_kind(beats, player['slug']) == 'streak':
            return game
    return max(games, key=lambda game: (game['pts'], game.get('reb', 0) + game.get('ast', 0)))


def standout_rank(player: dict, beats: dict) -> tuple:
    """Positive standouts only. Records and streaks, then a big game, then a jump.

    The jump is this round's points minus her season average, the week-over-week
    change one round of box scores can show. Slumps, low scores and injuries score 0.
    """
    if beat_kind(beats, player['slug']) == 'injury':
        return (0, 0, 0)
    game = _best_game(player, beats)
    if beat_kind(beats, player['slug']) == 'streak' and game:
        raw = beats.get(player['slug'])
        length = raw.get('length') if isinstance(raw, dict) else 1
        return (3, int(length or 1), game['pts'])
    if not game:
        return (0, 0, 0)
    if game['pts'] >= 20:
        return (2, game['pts'], game.get('reb', 0) + game.get('ast', 0))
    jump = game['pts'] - (player.get('ppg') or 0)
    if jump > 0:
        return (1, jump, game['pts'])
    return (0, 0, 0)


def choose_standout(players: list[dict], beats: dict, heroes: dict) -> dict:
    """Best positive standout who has a licensed hero. Otherwise the best who does."""
    ranked = sorted(players, key=lambda player: standout_rank(player, beats), reverse=True)
    ranked = [player for player in ranked if standout_rank(player, beats)[0] > 0]
    if not ranked:
        raise RuntimeError('No positive standout to lead the weekly roundup')
    with_photo = [player for player in ranked if player['slug'] in heroes]
    player = with_photo[0] if with_photo else ranked[0]
    return {
        'player': player,
        'game': _best_game(player, beats),
        'hero': heroes.get(player['slug']),
        'candidates': [item['name'] for item in ranked[:3]],
    }


def _lead_sentence(player: dict, game: dict, beats: dict) -> str:
    place = 'at' if game.get('away') else 'against'
    mark = 'won' if game['won'] else 'lost'
    score = f"{game['her_score']}-{game['opp_score']}"
    name = _link(player)
    if beat_kind(beats, player['slug']) == 'streak':
        raw = beats.get(player['slug'])
        length = raw.get('length') if isinstance(raw, dict) else ''
        streak = f"{length} straight double-doubles" if length else 'a double-double streak'
        return (
            f"{name} ran {streak}, with {game['pts']} points and {game['reb']} rebounds "
            f"{place} {game['opponent']}, and {player['team']} {mark} {score}."
        )
    made = f"{game['fgm']}-of-{game['fga']}" if game.get('fga') else ''
    shot = f", {made}" if made else ''
    return (
        f"{name} put up {game['pts']} {place} {game['opponent']}{shot} "
        f"with {game['reb']} rebounds and {game['ast']} assists, "
        f"and {player['team']} {mark} {score}."
    )


def _lead(players: list[dict], beats: dict, heroes: dict) -> str:
    choice = choose_standout(players, beats, heroes)
    text = _lead_sentence(choice['player'], choice['game'], beats)
    if len(text) > 400:
        raise RuntimeError('Lead is over 400 characters')
    if re.search(r'injur|did not return|scored [0-2]\b', text, re.I):
        raise RuntimeError(f'Lead is a slump or injury: {text}')
    return text


def _description(state: dict) -> str:
    if state.get('round_complete', True):
        through = f"Round {state['round']}"
    else:
        through = pretty_day(state['last_game'])
    text = (
        f"Season lines through {through} for all 15 WNBA players in the WNBL: "
        f"team, roster tag, minutes, points and each player's latest game."
    )
    if not 130 <= len(text) <= 160:
        raise RuntimeError(f'Description length {len(text)} is outside 130-160: {text}')
    return text


def _csv_name(state: dict) -> str:
    if state.get('round_complete', True):
        return f"wnba-players-in-wnbl-through-round-{state['round']}.csv"
    return f"wnba-players-in-wnbl-through-{state['last_game'].isoformat()}.csv"


def _coverage_phrase(state: dict) -> str:
    if state.get('round_complete', True):
        return f"Round {state['round']}"
    return pretty_day(state['last_game'])


def _game_column(state: dict) -> str:
    if state.get('round_complete', True):
        return f"Round {state['round']} game"
    start = state.get('window_start') or state['last_game']
    return f"{pretty_day(start)} to {pretty_day(state['last_game'])} game"


def _methods(state: dict, csv_name: str) -> str:
    nxt = ''
    if state.get('next_round') and state.get('next_start'):
        if state.get('round_complete', True):
            nxt = f" Round {state['next_round']} starts {pretty_date(state['next_start'])}."
        else:
            nxt = f" Round {state['round']} continues {pretty_date(state['next_start'])}."
    column = 'round' if state.get('round_complete', True) else 'week'
    download_label = (
        f"WNBA players and prospects through Round {state['round']} (CSV)"
        if state.get('round_complete', True)
        else f"WNBA players and prospects through {pretty_day(state['last_game'])} (CSV)"
    )
    return f"""## Where these numbers came from

Every WNBL line on this page is the official game centre box score, the whole-game row, for the {state['games']} regular-season games through {pretty_date(state['last_game'])}. The league's public match feed is the same one wnbl.com.au uses. One preseason game is on the feed and is not in these totals. No later game had a final score when this page was built.{nxt}

Averages are totals divided by games, rounded half up to one decimal. Points per 40, and field-goal attempts per 40, are the counting total divided by minutes, times 40. True shooting is points divided by two times (field-goal attempts plus 0.44 times free-throw attempts). Each {column} column is that player's highest-scoring game in that span. If she played twice, the other game is in the [download](/news/{SLUG}/data/{csv_name}). The feed lists Maddy Westbeld as Madeline Westbeld.

Tag is her 2026 WNBA role, from the counting totals on her player page on this site. Rotation means at least 20 games and 15.0 minutes a game. Roster bubble means she played that season and missed one of those bars. Draft stash means no 2026 regular-season games, so those prospects stay out of the 15. Teonni Key is 84 points in 39 games, 2.2 a game. Those figures are not from a box-score vendor.

A beat line is included only when a primary report is saved for that player. The WNBL injury list updated Dec. 21 still lists Anneli Maley out, illness, return TBC, and Ally Wilson out with a groin injury, expected return Round 13. Perth and Sydney did not play from Dec. 21 to Dec. 27. Anneli Maley's 17 straight double-doubles are the official box scores, written up in [her record story](/news/anneli-maley-lauren-jackson-double-double-record/). Everyone else is not reported.

Free to use and republish (CC0). Download (CC0): [{download_label}](/news/{SLUG}/data/{csv_name}). Corrections: ryan@fullcourtbuckets.com.

More on these players: [Kate Martin](/news/kate-martin-wnbl-bendigo-stats/), [Gianna Kneepkens](/news/gianna-kneepkens-tasmania-jewels-wnbl-stats/), [Madina Okot and Isobel Borlase](/news/madina-okot-isobel-borlase-wnbl-stats/), [Miela Sowah](/news/miela-sowah-townsville-fire-wnbl-stats/), [Han Xu](/news/han-xu-geelong-venom-wnbl-stats/), [Anneli Maley](/news/anneli-maley-lauren-jackson-double-double-record/), [Georgia Amoore](/news/georgia-amoore-opals-point-guard-wnbl-stats/), and [Jaz Shelley and the Brondello names](/news/sandy-brondello-wnbl-wnba-prospects/).
"""


def render(state: dict, root: Path = ROOT) -> str:
    beats = json.loads((ARTICLE / 'beats.json').read_text(encoding='utf-8'))
    heroes = json.loads((ARTICLE / 'heroes.json').read_text(encoding='utf-8'))
    choice = choose_standout(state['players'], beats, heroes)
    hero = choice['hero'] or json.loads((ARTICLE / 'hero.json').read_text(encoding='utf-8'))
    if choice['player']['name'].split()[-1] not in hero.get('hero_alt', ''):
        raise RuntimeError('Hero photo does not show the lead player')
    voice = (ARTICLE / 'voice.md').read_text(encoding='utf-8').strip()
    lead_path = ARTICLE / 'lead.md'
    lead = lead_path.read_text(encoding='utf-8').strip() if lead_path.is_file() else _lead(state['players'], beats, heroes)
    if len(lead) > 400:
        raise RuntimeError('Lead is over 400 characters')
    existing = (ARTICLE / 'article.md').read_text(encoding='utf-8') if (ARTICLE / 'article.md').is_file() else ''
    date_match = re.search(r'^date:\s*(\S+)\s*$', existing, re.M)
    published = date_match.group(1) if date_match else '2026-12-10T00:30:00-08:00'
    rnd = state['round']
    update_line = state['update_line']
    csv_name = _csv_name(state)
    teams = '\n'.join(f'  - {team}' for team in TEAMS)
    body = f"""---
title: "WNBA players in the WNBL, 2026-27"
slug: {SLUG}
date: {published}
updated: {state['updated_stamp']}
category: news
description: "{_description(state)}"
update_line: "{update_line}"
stats_hash: "{state['stats_hash']}"
tags:
  - wnbl
  - wnba
  - round {rnd}
  - data
teams:
{teams}
hero_alt: "{hero['hero_alt']}"
photo_credit: "{hero['photo_credit']}"
photo_credit_url: "{hero['photo_credit_url']}"
license_url: "{hero['license_url']}"
focal_y: "{hero['focal_y']}"
data_table_first: true
table_headshots: true
sortable_tables: true
mobile_sort: true
---

{lead}

## The 15 from the 2026 WNBA

All 15 players who logged 2026 WNBA minutes and are playing in the WNBL, through {_coverage_phrase(state)}. Sorted by points per game. A tie goes to points per 40. Tag is her 2026 WNBA role. The last column is her highest-scoring game in that span.

{{#wnba-roundup}}

{_table(state['players'], rnd, _game_column(state))}

{_cards(state['players'], state['prospects'], beats, state.get('round_complete', True))}

The same 15 are on the [WNBL hub](/wnbl/). This page is the one that moves each week.

## WNBA vs WNBL, per 40 minutes

Points per 40 and true shooting, WNBL season against the 2026 WNBA regular season. The role line is the tag rule. A beat line is here only when a primary source is on file. Otherwise it says not reported.

{{#wnba-compare}}

{_compare(state['players'], beats, state.get('round_complete', True))}

X is field-goal attempts per 40 minutes. Y is true shooting. The menu dims the other teams.

!scatter: /news/{SLUG}/data/volume-efficiency.json

{voice}

{_methods(state, csv_name)}"""
    data.assert_no_em_dash(body, 'weekly article')
    if '\u2013' in body:
        raise RuntimeError('En dash in weekly article')
    lowered = body.lower()
    if 'balldontlie' in lowered or 'espn' in lowered:
        raise RuntimeError('Weekly article credits a blocked source')
    return body


def _csv_rows(state: dict) -> list[dict]:
    rows = []
    for player in state['players'] + state['prospects']:
        game = player['round_games'][0] if player['round_games'] else None
        wnba = player['wnba'] or {}
        rows.append({
            'group': player['group'],
            'player': player['name'],
            'fcb_slug': player['slug'],
            'wnbl_team': player['team'],
            'g': player['g'],
            'minutes': _num(player['minutes']),
            'pts': player['pts'],
            'reb': player['reb'],
            'ast': player['ast'],
            'mpg': _num(player['mpg']),
            'ppg': _num(player['ppg']),
            'rpg': _num(player['rpg']),
            'apg': _num(player['apg']),
            'pts_per_40': _num(player['pts40']),
            'fga_per_40': _num(player['fga40']),
            'ts_pct': _num(player['ts']),
            'fgm': player['fgm'],
            'fga': player['fga'],
            'fg_pct': _num(player['fg_pct']),
            'fg3m': player['fg3m'],
            'fg3a': player['fg3a'],
            'fg3_pct': _num(player['fg3_pct']),
            'ftm': player['ftm'],
            'fta': player['fta'],
            'ft_pct': _num(player['ft_pct']),
            'plus_minus': player['plus_minus'],
            'latest_date': game['date'].isoformat() if game else '',
            'latest_opponent': game['opponent'] if game else '',
            'latest_result': (f"{'W' if game['won'] else 'L'} {game['her_score']}-{game['opp_score']}" if game else ''),
            'latest_pts': game['pts'] if game else '',
            'latest_reb': game['reb'] if game else '',
            'latest_ast': game['ast'] if game else '',
            'latest_fg': f"{game['fgm']}-{game['fga']}" if game else '',
            'latest_3p': f"{game['fg3m']}-{game['fg3a']}" if game else '',
            'latest_ft': f"{game['ftm']}-{game['fta']}" if game else '',
            'latest_game_url': game['url'] if game else '',
            'latest_note': _other_note(player),
            'wnba_2026_team': wnba.get('team') or '',
            'wnba_2026_g': wnba.get('g') or '',
            'wnba_2026_mpg': _num(wnba.get('mpg')) if wnba else '',
            'wnba_2026_ppg': _num(wnba.get('ppg')) if wnba else '',
            'tag': player['tag'],
        })
    return rows


def _dictionary(state: dict, csv_name: str) -> str:
    span = (
        f"Round {state['round']}"
        if state.get('round_complete', True)
        else f"{pretty_day(state.get('window_start') or state['last_game'])} to {pretty_day(state['last_game'])}"
    )
    return f"""WNBA players and notable draft prospects in the 2026-27 WNBL
{state['update_line']}
Free to use and republish (CC0): https://creativecommons.org/publicdomain/zero/1.0/
Corrections: ryan@fullcourtbuckets.com

File
- {csv_name}: one row per player. group wnba is the 15 who played in the 2026 WNBA regular season. group prospect is the drafted players and the names Sandy Brondello gave on Nov. 30.

Sources
- Every WNBL counting stat is the official WNBL game centre box score, whole-game rows (period 0) from https://prod.rosetta.nbl.com.au/get/match/<external_id>. The game list is https://prod.rosetta.nbl.com.au/get/wnbl/matches/in/season/2026/all.
- 2026 WNBA columns are the regular-season counting totals on each Full Court Buckets player page. Teonni Key is 84 points in 39 games, 2.2. Blank when she has no 2026 regular-season games.

Columns
- wnba_2026_team: 2026 WNBA team abbreviations. A split season lists both.
- tag: Rotation, Roster bubble, or Draft stash. Rotation is at least 20 games and 15.0 minutes a game in the 2026 WNBA regular season. Roster bubble is a 2026 player who missed one bar. Draft stash is no 2026 regular-season games.
- latest_*: her highest-point game in {span}. latest_note is the other game when she played twice, or a not-reported note when she did not play.
- pts_per_40 and fga_per_40: counting total divided by minutes, times 40, rounded half up to one decimal.
- ts_pct: true shooting percent, points / (2 * (FGA + 0.44 * FTA)), rounded half up to one decimal.

Notes
- {state['games']} regular-season games through {pretty_date(state['last_game'])}. Preseason is excluded.
- Perth and Sydney did not play from Dec. 21 to Dec. 27. The WNBL injury list updated Dec. 21 lists Anneli Maley out, illness, return TBC, and Ally Wilson out, groin, expected return Round 13.
"""


def _chart(players: list[dict]) -> dict:
    points = []
    for player in sorted(players, key=lambda item: (item['team'], item['name'])):
        if player.get('fga40') is None or player.get('ts') is None:
            continue
        points.append({
            'name': player['name'],
            'team': player['team'],
            'fga40': player['fga40'],
            'ts': player['ts'],
        })
    return {'points': points}


def _hash(state: dict) -> str:
    payload = {
        'layout': LAYOUT_VERSION,
        'round': state['round'],
        'players': [
            (player['slug'], player['pts'], player['g'], player['tag'], _round_cell(player))
            for player in state['players']
        ],
        'prospects': [(player['slug'], player['pts'], player['g']) for player in state['prospects']],
        'voice': (ARTICLE / 'voice.md').read_text(encoding='utf-8'),
        'beats': (ARTICLE / 'beats.json').read_text(encoding='utf-8'),
    }
    return data.content_hash(payload)


def write_outputs(state: dict, root: Path = ROOT) -> None:
    csv_name = _csv_name(state)
    rows = _csv_rows(state)
    chart = _chart(state['players'])
    dictionary = _dictionary(state, csv_name)
    data.assert_no_em_dash(dictionary, 'dictionary')
    article = render(state, root)
    (ARTICLE / 'article.md').write_text(article, encoding='utf-8')
    for folder in (ARTICLE / 'data', NEWS_DATA):
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / csv_name).open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (folder / 'data-dictionary.txt').write_text(dictionary, encoding='utf-8')
        (folder / 'volume-efficiency.json').write_text(
            json.dumps(chart, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
        )
    weekly = {'line': state['update_line'], 'round': state['round'], 'hash': state['stats_hash']}
    data.write_json(root / 'data' / 'wnbl' / 'weekly.json', weekly)
    _patch_hub(root, state['update_line'])
    print(f"Wrote Round {state['round']} roundup, {len(state['players'])} players, {csv_name}")


def _patch_hub(root: Path, line: str) -> None:
    """Keep the /wnbl/ sentence in step when the big page rebuild does not run."""
    import html
    path = root / 'wnbl' / 'index.html'
    if not path.is_file():
        return
    text = path.read_text(encoding='utf-8')
    fresh = (
        'The weekly roundup, <a href="/news/wnba-players-in-wnbl-weekly-stats/">every WNBA player in the WNBL</a>, '
        "has the full line and each player's latest game. " + html.escape(line)
    )
    updated, count = re.subn(
        r'The weekly roundup, <a href="/news/wnba-players-in-wnbl-weekly-stats/">every WNBA player in the WNBL</a>, '
        r"has the full line and each player's latest game\.[^<]*",
        fresh,
        text,
        count=1,
    )
    if count and updated != text:
        path.write_text(updated, encoding='utf-8')


def refresh(root: Path = ROOT) -> dict:
    bundle = fetch_bundle(root)
    digest = _hash(bundle)
    existing = ''
    article_path = ARTICLE / 'article.md'
    if article_path.is_file():
        existing = article_path.read_text(encoding='utf-8')
    old_hash = (re.search(r'^stats_hash:\s*"?([0-9a-f]+)"?\s*$', existing, re.M) or type('M', (), {'group': lambda self, n: ''})()).group(1)
    old_stamp = (re.search(r'^updated:\s*(\S+)\s*$', existing, re.M) or type('M', (), {'group': lambda self, n: ''})()).group(1)
    if bundle.get('round_complete', True):
        bundle['update_line'] = f"Through Round {bundle['round']}."
    else:
        bundle['update_line'] = f"Through {pretty_date(bundle['last_game'])}."
    if old_hash == digest and old_stamp:
        bundle['updated_stamp'] = old_stamp
    else:
        bundle['updated_stamp'] = datetime.now(SYDNEY).isoformat(timespec='seconds')
    bundle['stats_hash'] = digest
    write_outputs(bundle, root)
    return bundle


def main() -> int:
    refresh(ROOT)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
