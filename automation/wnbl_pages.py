#!/usr/bin/env python3
"""HTML for /wnbl/, /wnbl/players/<slug>/, and the WNBA-page season section."""
from __future__ import annotations

import html
import json
from pathlib import Path

import wnbl_data as data

BASE = 'https://fullcourtbuckets.com'
SUFFIX = ' | Full Court Buckets'
PHOTO_CREDIT = 'Photo: official WNBL player listing.'
MARK_START = '<!--wnbl-season-->'
MARK_END = '<!--/wnbl-season-->'
RANK_LABELS = (
    ('ppg', 'Points per game'),
    ('rpg', 'Rebounds per game'),
    ('apg', 'Assists per game'),
    ('spg', 'Steals per game'),
    ('bpg', 'Blocks per game'),
    ('mpg', 'Minutes per game'),
    ('fg_pct', 'Field-goal percentage'),
    ('fg3_pct', 'Three-point percentage'),
    ('ft_pct', 'Free-throw percentage'),
    ('plus_minus', 'Season plus-minus'),
)
LEADER_SPECS = (
    ('ppg', 'Points per game', 'ppg', None, 0),
    ('rpg', 'Rebounds per game', 'rpg', None, 0),
    ('apg', 'Assists per game', 'apg', None, 0),
    ('spg', 'Steals per game', 'spg', None, 0),
    ('bpg', 'Blocks per game', 'bpg', None, 0),
    ('fg_pct', 'Field-goal percentage', 'fg_pct', 'fga', data.FG_MIN),
)


def esc(value) -> str:
    return html.escape('' if value is None else str(value), quote=True)


def page_title(base: str) -> str:
    title = base if base.endswith('Full Court Buckets') else base + SUFFIX
    if not (50 <= len(title) <= 60):
        raise RuntimeError(f'Title length {len(title)}: {title}')
    data.assert_no_em_dash(title, 'title')
    return title


def player_meta_title(name: str, label: str) -> str:
    """Sentence-case title in the 50 to 60 character window.

    The season stays in the title when the name is short enough. Longer names
    drop the season so the title still fits, and the page H1 keeps the full name.
    """
    candidates = (
        f'{name} WNBL stats, {label}',
        f'{name} WNBL stats',
        f'{name} {label} WNBL',
        f'{name} WNBL stats and player bio',
    )
    last = ''
    for base in candidates:
        last = base + SUFFIX
        if 50 <= len(last) <= 60:
            return page_title(base)
    raise RuntimeError(f'Title length {len(last)}: {last}')


def page_desc(core: str) -> str:
    text = ' '.join(core.split()).strip()
    if not text.endswith('.'):
        text += '.'
    pads = (
        ' See the table.',
        ' Ranks are included.',
        ' Teammates are linked.',
    )
    if len(text) > 155:
        raise RuntimeError(f'Description is {len(text)} characters: {text}')
    for pad in pads:
        if len(text) >= 140:
            break
        if len(text) + len(pad) <= 155:
            text += pad
    if not (140 <= len(text) <= 155):
        raise RuntimeError(f'Description is {len(text)} characters: {text}')
    data.assert_no_em_dash(text, 'description')
    return text


def crumbs(items: list[tuple[str, str]]) -> str:
    bits = []
    for name, href in items[:-1]:
        bits.append(f'<a href="{esc(href)}">{esc(name)}</a>')
    bits.append(f'<span aria-current="page">{esc(items[-1][0])}</span>')
    inner = '<span aria-hidden="true">/</span>'.join(bits)
    return f'<nav class="breadcrumbs" aria-label="Breadcrumb">{inner}</nav>'


def breadcrumb_ld(items: list[tuple[str, str]], page_url: str) -> dict:
    elements = []
    for index, (name, href) in enumerate(items, start=1):
        item = BASE + href if index < len(items) else page_url
        elements.append({
            '@type': 'ListItem',
            'position': index,
            'name': name,
            'item': item,
        })
    return {'@type': 'BreadcrumbList', 'itemListElement': elements}


def stat_table(player: dict, caption: str) -> str:
    cells = (
        ('G', 'Games played', str(player['g'])),
        ('GS', 'Games started', str(player['gs'])),
        ('MIN', 'Minutes per game', data.num(player.get('mpg'))),
        ('PPG', 'Points per game', data.num(player.get('ppg'))),
        ('RPG', 'Rebounds per game', data.num(player.get('rpg'))),
        ('APG', 'Assists per game', data.num(player.get('apg'))),
        ('SPG', 'Steals per game', data.num(player.get('spg'))),
        ('BPG', 'Blocks per game', data.num(player.get('bpg'))),
        ('FG%', 'Field-goal percentage', data.pct_text(player.get('fg_pct'))),
        ('3P%', 'Three-point percentage', data.pct_text(player.get('fg3_pct'))),
        ('FT%', 'Free-throw percentage', data.pct_text(player.get('ft_pct'))),
        ('+/-', 'Season plus-minus', data.signed(player.get('plus_minus'))),
    )
    heads = ''.join(f'<th scope="col"><abbr title="{esc(title)}">{esc(label)}</abbr></th>' for label, title, _value in cells)
    values = ''.join(f'<td>{esc(value)}</td>' for _label, _title, value in cells)
    return (
        f'<div class="table-scroll" role="region" aria-label="{esc(caption)}" tabindex="0">'
        f'<table><caption>{esc(caption)} Minutes are per game. Plus-minus is the season total.</caption>'
        f'<thead><tr>{heads}</tr></thead>'
        f'<tbody><tr>{values}</tr></tbody></table></div>'
    )


def player_link(player: dict, published: set[str]) -> str:
    href = data.href_for(player, published)
    name = esc(player['name'])
    if not href:
        return name
    return f'<a href="{esc(href)}">{name}</a>'


def rank_sentence(label: str, info: dict | None, cutoff: str = '') -> str:
    if not info:
        extra = f' {cutoff}' if cutoff else ''
        return f'{label}: not ranked.{extra}'
    return (
        f"{label}: {data.ordinal(info['rank'])} of {info['of']}, "
        f"{data.ordinal(info['percentile'])} percentile "
        f"({info['lower']} players lower)."
    )


def rank_block(player: dict, ranks: dict) -> str:
    info = ranks.get(player['slug']) or {}
    items = []
    for key, label in RANK_LABELS:
        cutoff = ''
        if key == 'fg_pct' and (player.get('fga') or 0) < data.FG_MIN:
            cutoff = f"Field-goal percentage needs at least {data.FG_MIN} attempts. This line has {player.get('fga') or 0}."
        elif key == 'fg3_pct' and (player.get('fg3a') or 0) < data.FG3_MIN:
            cutoff = f"Three-point percentage needs at least {data.FG3_MIN} attempts. This line has {player.get('fg3a') or 0}."
        elif key == 'ft_pct' and (player.get('fta') or 0) < data.FT_MIN:
            cutoff = f"Free-throw percentage needs at least {data.FT_MIN} attempts. This line has {player.get('fta') or 0}."
        items.append(f'<li>{esc(rank_sentence(label, info.get(key), cutoff))}</li>')
    note = (
        'Ranks use every player in the current WNBL27 feed with at least one game. '
        'Percentile is the share of that group with a lower value, rounded. '
        'Tied values share the best rank. Shooting percentages are ranked only when '
        f'attempts reach {data.FG_MIN} field goals, {data.FG3_MIN} threes, or {data.FT_MIN} free throws.'
    )
    return (
        '<section class="section" id="ranks"><h2>Where this line ranks</h2>'
        f'<ul class="rank-list">{"".join(items)}</ul>'
        f'<p class="wnbl-note">{esc(note)}</p></section>'
    )


def role_summary(player: dict, ranks: dict, label: str) -> str:
    info = (ranks.get(player['slug']) or {})
    starts = player.get('gs') or 0
    games = player.get('g') or 0
    if games and starts >= games:
        start_bit = f'started all {games} games'
    elif games:
        start_bit = f'started {starts} of {games} games'
    else:
        start_bit = 'has not appeared in a game in this feed'
    scoring = info.get('ppg') or {}
    rank_bit = ''
    if scoring:
        rank_bit = (
            f" Those {data.num(player.get('ppg'))} points per game rank "
            f"{data.ordinal(scoring['rank'])} of {scoring['of']}."
        )
    eff = data.num(player.get('efficiency_average'))
    return (
        f"In the {label} WNBL regular season, {player['name']} has {start_bit} for the {player['team']}, "
        f"averaging {data.num(player.get('mpg'))} minutes, {data.num(player.get('ppg'))} points, "
        f"{data.num(player.get('rpg'))} rebounds and {data.num(player.get('apg'))} assists, "
        f"with a season plus-minus of {data.signed(player.get('plus_minus'))}."
        f"{rank_bit} The official efficiency rating is {eff} per game."
    )


def record_list(profile: dict | None) -> str:
    if not profile:
        return '<p class="wnbl-note">The player-record feed did not return a profile for this id.</p>'
    rows = []
    born = data.long_date(profile.get('birth_date'))
    if born:
        rows.append(('Birth date', born))
    height = data.height_label(profile.get('height_cm'))
    if height:
        rows.append(('Height', height))
    position = data.position_label(profile.get('position'))
    if position:
        rows.append(('Position', position))
    country = data.country_name(profile.get('nationality_code'))
    if country:
        rows.append(('Nationality', country))
    elif profile.get('nationality_code'):
        rows.append(('Nationality code', profile['nationality_code']))
    if profile.get('jersey'):
        rows.append(('Jersey', profile['jersey']))
    if not rows:
        return '<p class="wnbl-note">The official player record did not include these fields.</p>'
    body = ''.join(f'<div><dt>{esc(label)}</dt><dd>{esc(value)}</dd></div>' for label, value in rows)
    return f'<dl class="wnbl-record">{body}</dl>'


def teammates_html(player: dict, players: list[dict], published: set[str]) -> str:
    mates = [
        other for other in players
        if other['team'] == player['team'] and other['slug'] != player['slug'] and other.get('g')
    ]
    mates.sort(key=lambda item: (-(item.get('ppg') or 0), item['last_name']))
    if not mates:
        return ''
    items = ''.join(f'<li>{player_link(other, published)}</li>' for other in mates)
    return (
        f'<section class="section" id="teammates"><h2>Teammates</h2>'
        f'<p>{esc(player["name"])} is listed with the {esc(player["team"])}. '
        f'Names with a page are linked. A repeated name without a link is an extra period row in the feed, not another player.</p>'
        f'<ul class="teammate-list">{items}</ul></section>'
    )


def source_note(label: str, updated: str) -> str:
    return (
        '<p class="wnbl-note">Stats are the official WNBL regular-season feed for '
        f'{esc(label)} (WNBL27), updated {esc(updated)}. '
        '<a href="https://www.wnbl.com.au/stats" target="_blank" rel="noopener">WNBL stats</a>. '
        'Full Court Buckets rounds averages half up to one decimal and does not fill in missing fields.</p>'
    )


def career_section(entry: dict) -> str:
    """Optional background. Batch 1 and 2 entries have no bio, so their pages stay as they were."""
    bio = (entry.get('bio') or '').strip()
    highlights = [str(item).strip() for item in (entry.get('highlights') or []) if str(item).strip()]
    sources = [
        item for item in (entry.get('sources') or [])
        if isinstance(item, dict) and item.get('url') and item.get('label')
    ]
    if not bio and not highlights:
        return ''
    parts = ['<section class="section" id="career"><h2>Career and background</h2>']
    if bio:
        parts.append(f'<p>{esc(bio)}</p>')
    if highlights:
        items = ''.join(f'<li>{esc(item)}</li>' for item in highlights)
        parts.append('<h3 id="highlights">Highlights</h3>')
        parts.append(f'<ul class="career-notes">{items}</ul>')
    if sources:
        links = ', '.join(
            f'<a href="{esc(item["url"])}" target="_blank" rel="noopener">{esc(item["label"])}</a>'
            for item in sources
        )
        parts.append(f'<p class="wnbl-note">Background sources: {links}.</p>')
    parts.append('</section>')
    html_text = ''.join(parts)
    data.assert_no_em_dash(html_text, 'career')
    return html_text


def season_faq(player: dict, label: str) -> tuple[str, str]:
    """Built from the live line so a later sync cannot leave an old average in the answer."""
    question = f"What is the official {label} WNBL line for {player['name']}?"
    answer = (
        f"The official {label} WNBL feed lists {player['g']} games and {player['gs']} starts, "
        f"with {data.num(player.get('mpg'))} minutes, {data.num(player.get('ppg'))} points, "
        f"{data.num(player.get('rpg'))} rebounds and {data.num(player.get('apg'))} assists per game. "
        f"Field-goal percentage is {data.pct_text(player.get('fg_pct'))}, "
        f"three-point percentage is {data.pct_text(player.get('fg3_pct'))}, "
        f"and the season plus-minus is {data.signed(player.get('plus_minus'))}."
    )
    return question, answer


def faq_section(entry: dict, player: dict, label: str, page_url: str) -> tuple[str, dict | None]:
    stored = entry.get('faqs') or []
    pairs = []
    if stored:
        pairs.append(season_faq(player, label))
    for item in stored:
        if not isinstance(item, dict):
            continue
        question = (item.get('question') or '').strip()
        answer = (item.get('answer') or '').strip()
        if question and answer:
            pairs.append((question, answer))
    if not pairs:
        return '', None
    items = ''.join(
        f'<div class="faq-item"><h3>{esc(question)}</h3><p>{esc(answer)}</p></div>'
        for question, answer in pairs
    )
    html_text = f'<section class="section" id="faq"><h2>Questions</h2>{items}</section>'
    data.assert_no_em_dash(html_text, f"faq {player['slug']}")
    entity = {
        '@type': 'FAQPage',
        '@id': page_url + '#faq',
        'mainEntity': [
            {
                '@type': 'Question',
                'name': question,
                'acceptedAnswer': {'@type': 'Answer', 'text': answer},
            }
            for question, answer in pairs
        ],
    }
    return html_text, entity


def photo_html(player: dict, photo: dict | None) -> str:
    if not photo or not photo.get('src'):
        return ''
    alt = photo.get('alt') or f"{player['name']}, {player['team']}"
    width = photo.get('width') or 400
    height = photo.get('height') or 500
    credit = photo.get('credit') or PHOTO_CREDIT
    return (
        f'<figure class="wnbl-figure"><img class="wnbl-photo" src="{esc(photo["src"])}" alt="{esc(alt)}" '
        f'width="{int(width)}" height="{int(height)}" fetchpriority="high" decoding="async">'
        f'<figcaption>{esc(credit)}</figcaption></figure>'
    )


def player_page_parts(root: Path, player: dict, profile: dict | None, ranks: dict, players: list[dict],
                      published: set[str], curated: dict, photos: dict, label: str, updated: str) -> dict:
    entry = (curated.get('players') or {}).get(player['slug']) or {}
    overview = (entry.get('overview') or '').strip()
    if not overview:
        phrase = data.position_phrase((profile or {}).get('position'))
        if phrase:
            overview = (
                f"{player['name']} is listed as a {phrase} on the official WNBL player record. "
                'The season line below is the live feed, not a saved estimate.'
            )
        else:
            overview = (
                f"{player['name']} is in the 2026-27 WNBL feed. "
                'The season line below is the live feed, not a saved estimate.'
            )
    position = data.position_phrase((profile or {}).get('position'))
    if position:
        lede = f"{position.capitalize()} for the {player['team']} in the {label} WNBL."
    else:
        lede = f"{player['team']} in the {label} WNBL."
    title = player_meta_title(player['name'], label)
    description = page_desc(
        f"{player['name']} of the {player['team']} in the {label} WNBL. "
        'Games, minutes, shooting, plus-minus and league rank come from the official feed.'
    )
    trail = [
        ('Home', '/'),
        ('WNBL', '/wnbl/'),
        ('Players', '/wnbl/players/'),
        (player['name'], f"/wnbl/players/{player['slug']}/"),
    ]
    route = f"/wnbl/players/{player['slug']}/"
    page_url = BASE + route
    wnba = ''
    wnba_slug = player['slug'] if (root / 'wnba' / player['slug'] / 'index.html').is_file() else ''
    # A crossover is never given this page. A historical WNBA page can still be linked.
    if wnba_slug and wnba_slug not in data.FIFTEEN:
        wnba = (
            f'<p><a href="/wnba/{esc(wnba_slug)}/">WNBA page for {esc(player["name"])}</a></p>'
        )
    photo = photos.get(player['slug'])
    career = career_section(entry)
    faq_html, faq_entity = faq_section(entry, player, label, page_url)
    body = (
        crumbs(trail)
        + '<header class="wnbl-hero"><div>'
        + f'<h1>{esc(player["name"])}</h1>'
        + f'<p class="lede">{esc(lede)}</p></div>'
        + photo_html(player, photo)
        + '</header>'
        + f'<section class="section" id="stats"><h2>{esc(label)} WNBL stats</h2>'
        + stat_table(player, f'{player["name"]}, {label} WNBL regular season.')
        + '</section>'
        + rank_block(player, ranks)
        + '<section class="section" id="overview"><h2>Player overview</h2>'
        + f'<p>{esc(overview)}</p></section>'
        + career
        + f'<section class="section" id="role"><h2>{esc(label)} role</h2>'
        + f'<p>{esc(role_summary(player, ranks, label))}</p></section>'
        + '<section class="section" id="record"><h2>Official player record</h2>'
        + '<p>These fields are copied from the official WNBL player record. Empty fields are left out.</p>'
        + record_list(profile)
        + '</section>'
        + faq_html
        + teammates_html(player, players, published)
        + wnba
        + '<p><a href="/wnbl/">Back to the WNBL hub</a></p>'
        + source_note(label, data.parse_updated(updated))
    )
    person = {
        '@type': 'Person',
        '@id': page_url + '#person',
        'name': player['name'],
        'url': page_url,
        'memberOf': {'@type': 'SportsTeam', 'name': player['team']},
    }
    if photo and photo.get('src'):
        person['image'] = BASE + photo['src']
    if profile and profile.get('birth_date'):
        person['birthDate'] = profile['birth_date']
    if profile and profile.get('height_cm'):
        person['height'] = f"{int(profile['height_cm'])} cm"
    country = data.country_name((profile or {}).get('nationality_code'))
    if country:
        person['nationality'] = {'@type': 'Country', 'name': country}
    graph = {
        '@context': 'https://schema.org',
        '@graph': [
            person,
            {
                '@type': 'WebPage',
                'name': title,
                'url': page_url,
                'description': description,
                'dateModified': updated,
                'about': {'@id': page_url + '#person'},
            },
            breadcrumb_ld(trail, page_url),
        ],
    }
    if faq_entity:
        graph['@graph'].append(faq_entity)
    return {'title': title, 'description': description, 'route': route, 'body': body, 'graph': graph}


def directory_body(players: list[dict], published: set[str], label: str, updated: str) -> dict:
    listed = [player for player in players if player['slug'] in published]
    listed.sort(key=lambda item: (-(item.get('efficiency_average') or 0), item['last_name']))
    items = []
    for player in listed:
        items.append(
            '<li><a href="/wnbl/players/{slug}/">{name}</a>'
            '<span>{team} · {ppg} PPG</span></li>'.format(
                slug=esc(player['slug']),
                name=esc(player['name']),
                team=esc(player['team']),
                ppg=esc(data.num(player.get('ppg'))),
            )
        )
    title = page_title(f'{label} WNBL player stats and bios')
    description = page_desc(
        f'Every remaining non-WNBA player in the {label} WNBL now has a page, '
        'with games, minutes, shooting, plus-minus and rank from the official feed.'
    )
    trail = [('Home', '/'), ('WNBL', '/wnbl/'), ('Players', '/wnbl/players/')]
    route = '/wnbl/players/'
    body = (
        crumbs(trail)
        + '<header class="wnbl-hero"><div>'
        + f'<h1>{esc(label)} WNBL players</h1>'
        + '<p class="lede">Every non-WNBA player on the season line has a page. '
        + 'The 15 WNBA crossovers stay on their WNBA pages. '
        + 'The first 25 pages were the highest official efficiency per game with at least five games. '
        + 'The next 25 were the highest total minutes among players who did not already have a page. '
        + 'The next 25 were the next highest total points. '
        + 'The last group is every remaining unique player.</p>'
        + '</div></header>'
        + '<section class="section"><h2>Published pages</h2>'
        + f'<ul class="wnbl-directory">{"".join(items)}</ul></section>'
        + '<p><a href="/wnbl/">Back to the WNBL hub</a></p>'
        + source_note(label, data.parse_updated(updated))
    )
    graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'WebPage', 'name': title, 'url': BASE + route, 'description': description, 'dateModified': updated},
            breadcrumb_ld(trail, BASE + route),
        ],
    }
    return {'title': title, 'description': description, 'route': route, 'body': body, 'graph': graph}


def leader_table(players: list[dict], spec: tuple, published: set[str]) -> str:
    _key, label, field, attempt, minimum = spec
    pool = [player for player in players if player.get('g')]
    if attempt:
        pool = [player for player in pool if (player.get(attempt) or 0) >= minimum]
    pool = [player for player in pool if player.get(field) is not None]
    pool.sort(key=lambda item: (-item[field], item['last_name']))
    rows = []
    for index, player in enumerate(pool[:5], start=1):
        value = data.pct_text(player[field]) if field.endswith('_pct') else data.num(player[field])
        rows.append(
            f'<tr><td>{index}</td><th scope="row">{player_link(player, published)}</th>'
            f'<td>{esc(player["team"])}</td><td>{esc(value)}</td></tr>'
        )
    qualifier = f' Minimum {minimum} attempts.' if minimum else ' Minimum one game.'
    return (
        f'<div class="table-scroll"><table><caption>{esc(label)}.{esc(qualifier)}</caption>'
        '<thead><tr><th scope="col">#</th><th scope="col">Player</th><th scope="col">Team</th>'
        f'<th scope="col">{esc(label)}</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


def roster_html(players: list[dict], published: set[str]) -> str:
    blocks = []
    by_team: dict[str, list] = {}
    for player in players:
        by_team.setdefault(player['team'], []).append(player)
    for team in data.TEAMS:
        members = by_team.get(team) or []
        members.sort(key=lambda item: (-(item.get('ppg') or 0), item['last_name']))
        rows = []
        for player in members:
            rows.append(
                '<li>{name}<span>{g} GP · {ppg} PPG</span></li>'.format(
                    name=player_link(player, published),
                    g=esc(player['g']),
                    ppg=esc(data.num(player.get('ppg'))),
                )
            )
        blocks.append(
            f'<section class="team-block" id="{esc(data.slugify(team, ""))}">'
            f'<h3>{esc(team)}</h3><ul class="wnbl-roster">{"".join(rows)}</ul></section>'
        )
    extras = [team for team in by_team if team not in data.TEAMS]
    extra = ''
    if extras:
        extra = '<p class="wnbl-note">Also in the feed: ' + esc(', '.join(sorted(extras))) + '.</p>'
    return '<section class="section" id="rosters"><h2>Nine-team rosters</h2>' + ''.join(blocks) + extra + '</section>'


def tracker_table(players: list[dict], wnba_lines: dict[str, dict]) -> str:
    rows = [player for player in players if player.get('wnba_slug')]
    rows.sort(key=lambda item: (-(item.get('ppg') or 0), item['last_name']))
    body = []
    for player in rows:
        line = wnba_lines.get(player['wnba_slug'])
        body.append(
            '<tr>'
            f'<th scope="row"><a href="/wnba/{esc(player["wnba_slug"])}/">{esc(player["name"])}</a></th>'
            f'<td>{esc(player["team"])}</td>'
            f'<td>{esc(data.team_abbrs(line))}</td>'
            f'<td>{esc(player["g"])}</td>'
            f'<td>{esc(data.num(player.get("ppg")))}</td>'
            f'<td>{esc(data.num(player.get("rpg")))}</td>'
            f'<td>{esc(data.num(player.get("apg")))}</td>'
            f'<td>{esc(data.pct_text(player.get("fg_pct")))}</td>'
            f'<td>{esc(data.signed(player.get("plus_minus")))}</td>'
            '</tr>'
        )
    return (
        '<div class="table-scroll" role="region" aria-label="WNBA players in the WNBL" tabindex="0">'
        '<table><caption>15 WNBA players in the 2026-27 WNBL. Plus-minus is the WNBL season total. '
        'The WNBA team is the 2026 regular-season team on that player page.</caption>'
        '<thead><tr>'
        '<th scope="col">Player</th><th scope="col">WNBL team</th><th scope="col">2026 WNBA team</th>'
        '<th scope="col"><abbr title="Games played">G</abbr></th>'
        '<th scope="col"><abbr title="Points per game">PPG</abbr></th>'
        '<th scope="col"><abbr title="Rebounds per game">RPG</abbr></th>'
        '<th scope="col"><abbr title="Assists per game">APG</abbr></th>'
        '<th scope="col"><abbr title="Field-goal percentage">FG%</abbr></th>'
        '<th scope="col"><abbr title="Season plus-minus">+/-</abbr></th>'
        f'</tr></thead><tbody>{"".join(body)}</tbody></table></div>'
    )


def ladder_section() -> str:
    path = data.DATA / 'ladder.json'
    if not path.is_file():
        return ''
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return ''
    teams = [team for team in payload.get('teams') or [] if isinstance(team, dict)]
    if not teams:
        return ''
    rows = []
    for team in teams:
        slug = str(team.get('slug') or data.slugify(str(team.get('name') or ''), ''))
        name = str(team.get('name') or '')
        line = f'{team.get("wins")}-{team.get("losses")}'
        rows.append(
            '<tr>'
            f'<td>{esc(team.get("rank"))}</td>'
            f'<th scope="row"><a href="#{esc(slug)}">{esc(name)}</a></th>'
            f'<td>{esc(line)}</td>'
            '</tr>'
        )
    updated = str(payload.get('updated') or '')[:10]
    note = ''
    if len(updated) == 10:
        year, month, day = (int(part) for part in updated.split('-'))
        note = f'<p>Updated {data.MONTHS[month - 1]} {day}, {year}. Wins and losses are complete games on the official feed.</p>'
    return (
        '<section class="section" id="ladder"><h2>Ladder</h2>'
        + note
        + '<div class="table-scroll"><table><caption>2026-27 WNBL ladder from the official match feed.</caption>'
        + '<thead><tr><th scope="col">#</th><th scope="col">Team</th><th scope="col">W-L</th></tr></thead>'
        + f'<tbody>{"".join(rows)}</tbody></table></div></section>'
    )


def hub_body(players: list[dict], published: set[str], wnba_lines: dict, label: str, updated: str) -> dict:
    leaders = ''.join(
        f'<h3>{esc(spec[1])}</h3>{leader_table(players, spec, published)}'
        for spec in LEADER_SPECS
    )
    title = page_title(f'{label} WNBL scores, stats and rosters')
    description = page_desc(
        f'Live {label} WNBL stats for nine teams, a tracker of 15 WNBA players in the league, '
        'and free FIBA YouTube streams for viewers in the US.'
    )
    trail = [('Home', '/'), ('WNBL', '/wnbl/')]
    route = '/wnbl/'
    body = (
        crumbs(trail)
        + '<header class="wnbl-hero"><div>'
        + f'<h1>{esc(label)} WNBL stats and rosters</h1>'
        + '<p class="lede">Live numbers for all nine teams, the 15 WNBA players in this season, '
        + 'and how to watch every game free outside Australia.</p>'
        + '</div></header>'
        + ladder_section()
        + '<section class="section" id="tracker"><h2>WNBA players in the WNBL</h2>'
        + '<p>These 15 players already have WNBA pages. The WNBL line is on that page, not a second profile.</p>'
        + '<p>The weekly roundup, <a href="/news/wnba-players-in-wnbl-weekly-stats/">every WNBA player in the WNBL</a>, '
        + 'has the full line and each player\'s latest game. '
        + esc((data.read_json(data.DATA / 'weekly.json', {}) or {}).get('line') or '')
        + '</p>'
        + tracker_table(players, wnba_lines)
        + '</section>'
        + '<section class="section" id="leaders"><h2>League leaders</h2>'
        + '<p>Per-game leaders from the same feed. Shooting leaders need the attempt minimum in the caption.</p>'
        + leaders
        + '</section>'
        + roster_html(players, published)
        + '<section class="section" id="watch"><h2>How to watch WNBL in the US</h2>'
        + '<p>Every 2026-27 WNBL game streams free outside Australia on the '
        + '<a href="https://www.youtube.com/@FIBA" target="_blank" rel="noopener">FIBA YouTube channel</a>. '
        + 'In Australia, games are carried on '
        + '<a href="https://www.9now.com.au/" target="_blank" rel="noopener">9Now</a> '
        + 'and on ESPN through Disney+.</p>'
        + '<p>League site: <a href="https://www.wnbl.com.au/" target="_blank" rel="noopener">wnbl.com.au</a>. '
        + f'<a href="/wnbl/players/">Player pages</a> cover every non-WNBA player in this season, outside the 15 WNBA crossovers.</p>'
        + '<p><a href="/overseas/">WNBA players overseas</a> has the winter list outside Australia, including Turkey and EuroLeague Women.</p>'
        + '</section>'
        + source_note(label, data.parse_updated(updated))
    )
    graph = {
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'WebPage', 'name': title, 'url': BASE + route, 'description': description, 'dateModified': updated},
            breadcrumb_ld(trail, BASE + route),
        ],
    }
    return {'title': title, 'description': description, 'route': route, 'body': body, 'graph': graph}


def comparison_table(player: dict, line: dict | None) -> str:
    columns = (
        ('G', player.get('g'), None if not line else line.get('g'), False),
        ('MPG', data.num(player.get('mpg')), data.num(None if not line else line.get('mpg')), False),
        ('PPG', data.num(player.get('ppg')), data.num(None if not line else line.get('ppg')), False),
        ('RPG', data.num(player.get('rpg')), data.num(None if not line else line.get('rpg')), False),
        ('APG', data.num(player.get('apg')), data.num(None if not line else line.get('apg')), False),
        ('FG%', data.pct_text(player.get('fg_pct')), data.pct_text(None if not line else line.get('fg_pct')), False),
        ('3P%', data.pct_text(player.get('fg3_pct')), data.pct_text(None if not line else line.get('fg3_pct')), False),
        ('FT%', data.pct_text(player.get('ft_pct')), data.pct_text(None if not line else line.get('ft_pct')), False),
        ('+/-', data.signed(player.get('plus_minus')), 'not listed', False),
    )
    heads = ''.join(f'<th scope="col">{esc(label)}</th>' for label, *_rest in columns)
    wnbl = ''.join(f'<td>{esc(value)}</td>' for _label, value, _wnba, _flag in columns)
    wnba = ''.join(f'<td>{esc(value)}</td>' for _label, _wnbl, value, _flag in columns)
    return (
        '<div class="table-scroll" role="region" aria-label="WNBL and WNBA comparison" tabindex="0">'
        '<table><caption>2026-27 WNBL next to the 2026 WNBA regular season on this page. '
        'Plus-minus is the WNBL season total. The 2026 WNBA line here does not include plus-minus.</caption>'
        f'<thead><tr><th scope="col">Season</th>{heads}</tr></thead><tbody>'
        f'<tr><th scope="row">2026-27 WNBL</th>{wnbl}</tr>'
        f'<tr><th scope="row">2026 WNBA</th>{wnba}</tr>'
        '</tbody></table></div>'
    )


def wnba_season_section(root: Path, slug: str) -> str:
    bundle = data.read_json(root / 'data' / 'wnbl' / 'players.json', {})
    players = bundle.get('players') or []
    player = next((item for item in players if item.get('wnba_slug') == slug), None)
    if not player:
        return ''
    label = bundle.get('label') or '2026-27'
    updated = data.parse_updated(bundle.get('updated') or '')
    line = data.wnba_line(root, slug)
    split = ''
    if line and len(line.get('teams') or []) > 1:
        bits = [f"{team['name']} ({team['g']} games)" for team in line['teams']]
        split = '<p>The 2026 WNBA line combines ' + esc(' and '.join(bits)) + '.</p>'
    elif line and line.get('teams'):
        split = f"<p>2026 WNBA team: {esc(line['teams'][0]['name'])}.</p>"
    html_text = (
        f'{MARK_START}<section class="section" id="wnbl-season">'
        '<p class="eyebrow">Also this season</p>'
        f'<h2>{esc(label)} WNBL season</h2>'
        f'<p>{esc(player["name"])} is with the {esc(player["team"])} in the {esc(label)} WNBL. '
        f'Through the latest official update: {esc(player["g"])} games, '
        f'{esc(data.num(player.get("ppg")))} points, {esc(data.num(player.get("rpg")))} rebounds and '
        f'{esc(data.num(player.get("apg")))} assists per game, shooting '
        f'{esc(data.pct_text(player.get("fg_pct")))} from the field, in '
        f'{esc(data.num(player.get("mpg")))} minutes, with a season plus-minus of '
        f'{esc(data.signed(player.get("plus_minus")))}.</p>'
        + stat_table(player, f'{player["name"]}, {label} WNBL.')
        + '<h3>Side by side with 2026 WNBA</h3>'
        + comparison_table(player, line)
        + split
        + '<p><a href="/wnbl/">All 2026-27 WNBL coverage</a></p>'
        + '<p class="wnbl-note">WNBL figures are the official league feed'
        + (f', updated {esc(updated)}' if updated else '')
        + '. The WNBA figures are the 2026 regular-season line already on this page. '
        'A split season is weighted by games. Plus-minus is not part of that WNBA line.</p>'
        + '</section>'
        + MARK_END
    )
    data.assert_no_em_dash(html_text, f'wnba section {slug}')
    return html_text


def render_document(part: dict, menu) -> str:
    import build_players
    import site_nav
    import social_meta
    page = build_players.document(
        part['title'], part['description'], part['route'], part['body'], part['graph'], True, menu,
    )
    page = site_nav.install(page, part['route'], menu)
    if '/wnbl/assets/wnbl.css' not in page:
        page = page.replace('</head>', '<link rel="stylesheet" href="/wnbl/assets/wnbl.css"></head>', 1)
    page = social_meta.social_block(
        page,
        social_meta.default_image_url(),
        social_meta.DEFAULT_ALT,
        social_meta.W,
        social_meta.H,
    )
    data.assert_no_em_dash(page, part['route'])
    return page
