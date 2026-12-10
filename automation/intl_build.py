#!/usr/bin/env python3
"""Assemble the international pages and the player-block data file."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'automation'))

import intl_pages as ui  # noqa: E402
import wnbl_data  # noqa: E402

UPDATED = ui.UPDATED_LABEL

# Standalone national-team pages. Each needs at least 3 of the 5 elements.
# Folded teams are named in FOLDED and rendered on a regional hub instead.
PUBLISHED = {
    'usa': {
        'elements': ['tie', 'story', 'club'],
        'h1': 'USA women\'s national basketball team',
        'title': 'USA women\'s national basketball team: FIBA rank and overseas tracker | Full Court Buckets',
        'description': 'The USA is No. 1 in the FIBA women\'s ranking. This page ties that ranking to the WNBA players spending the winter overseas and in Unrivaled.',
        'intro': 'The USA is No. 1 in the FIBA women\'s ranking, at 1,076.1 points on the list FIBA was still showing on Dec 10, 2026. I do not print a camp roster here, because I have not re-pulled a December training list. What I can keep current is where the American pros are this winter.',
        'angle_title': 'The winter is a club map, not a camp list',
        'angle': 'Most of the Americans on the overseas tracker are in Australia or Turkey, or they are on an Unrivaled club instead of a European roster. Gabby Williams, Marine Johannès and Dominique Malonga are on Unrivaled clubs (Laces, Laces and Breeze). Lauren Betts is at Fenerbahçe. The page to use for the club list is the overseas tracker, not a guessed national-team roster.',
    },
    'france': {
        'elements': ['tie', 'result', 'story', 'photo', 'club'],
        'h1': 'France women\'s national basketball team',
        'title': 'France women\'s national basketball team: roster, WNBA players, results | Full Court Buckets',
        'description': 'France is No. 2 in the FIBA women\'s ranking. The November qualifier list, the WNBA-tied pool, two verified results, and the February window.',
        'photo': 'carla-leite-france',
        'photo_alt': 'Carla Leite in a white France jersey, number 0, during the 2026 World Cup',
        'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Carla_Leite_0_France_20260905_(2).JPG" target="_blank" rel="noopener">File:Carla Leite 0 France 20260905 (2).JPG</a>, <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons. Cropped for the page.',
        'intro': 'France is No. 2 in the FIBA women\'s ranking, at 936.4 points, and the November qualifier group did not look like the World Cup roster. Jean-Aimé Toupane\'s camp list of 14 left the WNBA core at home. I keep both lists on this page so you can see who was actually in the gym.',
        'angle_title': 'Who was in the November camp, and who was not',
        'angle': 'The FFBB list of Oct 27, 2026 has 14 players. Gabby Williams, Janelle Salaün, Marine Johannès, Carla Leite, Leïla Lacan, Pauline Astier and Dominique Malonga are not on it. Four World Cup silver medalists are: Valériane Ayayi, Marième Badiane, Migna Touré and Aminata Gueye, plus Marine Fauthoux and Nell Angloma. France then beat Great Britain 104-57 on Nov 11 in Mouilleron-le-Captif and Luxembourg 100-49 on Nov 14 at La Coque. A third November game, against Ukraine in Riga, is on the FFBB schedule. I have not re-pulled that box score, so the margin is not on this page. The exposure file checked Dec 1 still has France 3-0 in the group.',
    },
    'spain': {
        'elements': ['tie', 'story', 'photo'],
        'h1': 'Spain women\'s national basketball team',
        'title': 'Spain women\'s national basketball team: FIBA rank and WNBA players | Full Court Buckets',
        'description': 'Spain is No. 3 in the FIBA women\'s ranking. The WNBA players on the exposure list, the qualifier standing, and Awa Fam\'s winter status as far as it is confirmed.',
        'photo': 'awa-fam-spain',
        'photo_alt': 'Awa Fam in a red Spain jersey, number 11, shouting from the sideline at the 2026 World Cup',
        'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Awa_Fam_Thiam_11_Spain_20260905_(3).JPG" target="_blank" rel="noopener">File:Awa Fam Thiam 11 Spain 20260905 (3).JPG</a>, <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons. Cropped for the page.',
        'intro': 'Spain is No. 3, at 885.1 points, up three places from the April ranking on the same FIBA table. Five WNBA players are tied to Spain on the Full Court Buckets exposure list, and that list had Spain 3-0 and first in its EuroBasket qualifier group when it was checked on Dec 1.',
        'angle_title': 'Awa Fam is the name people search, and her winter club is not confirmed here',
        'angle': 'Awa Fam went third overall to Seattle in the 2026 draft. A November report said she was back in Valencia to rest and train. I have not re-opened that article for this page, so I am not quoting it and I am not listing a Valencia stat line. What is on the record here is her place on the Spain exposure list and the group standing in that file.',
    },
    'germany': {
        'elements': ['tie', 'result', 'story'],
        'h1': 'Germany women\'s national basketball team',
        'title': 'Germany women\'s national basketball team: roster ties and qualifier standing | Full Court Buckets',
        'description': 'Germany is No. 4 in the FIBA women\'s ranking. Four WNBA players are on the exposure list, and the qualifier group was 2-1 when it was checked Dec 1.',
        'intro': 'Germany is No. 4, at 782.3 points, which is seven places above the April list. The exposure file has four WNBA players and a Group N record of 2-1, second, still in a qualifying spot, checked against FIBA boxes on Dec 1.',
        'angle_title': 'The Liberty and the Fire are both in this pool',
        'angle': 'Leonie Fiebich and Nyara Sabally give Germany two high-minute WNBA forwards, and Frieda Buhner and Luisa Geiselsöder are on the Fire. I am not printing a December camp roster. The qualifier standing is the sourced result, and the four names are the WNBA tie.',
    },
    'australia': {
        'elements': ['tie', 'story', 'club'],
        'h1': 'Australia women\'s national basketball team',
        'title': 'Australia women\'s national basketball team and the WNBL winter | Full Court Buckets',
        'description': 'Australia is No. 5 in the FIBA women\'s ranking. Seven WNBA players are on the exposure list, and the WNBL is the winter league with its own tracker.',
        'intro': 'Australia is No. 5, at 723.7 points. The winter that matters for WNBA fans is not a national-team camp. It is the WNBL, and Full Court Buckets already tracks that league from the official feed.',
        'angle_title': 'The national team and the WNBL are not the same list',
        'angle': 'The exposure file ties seven WNBA players to Australia, including Jade Melbourne, Stephanie Talbot, Alanna Smith, Isobel Borlase, Ezi Magbegor, Chloe Bibby and Miela Sowah. The WNBL tracker also includes Americans and Han Xu, who is on the China page, not this roster. Use the WNBL hub for club stats. This page is the ranking and the national-team names.',
    },
    'belgium': {
        'elements': ['tie', 'story', 'club'],
        'h1': 'Belgium women\'s national basketball team',
        'title': 'Belgium women\'s national basketball team: Belgian Cats and WNBA ties | Full Court Buckets',
        'description': 'Belgium is No. 6 in the FIBA women\'s ranking and a EuroBasket 2027 co-host. The WNBA ties and the Dec 9 Presidential Cup lines for Meesseman and Allemand.',
        'intro': 'Belgium is No. 6, at 714.2 points, and it co-hosts EuroBasket Women 2027 with Finland, Lithuania and Sweden from June 16 to 27. The Belgian story this week is not a qualifier. It is two Belgian pros winning the Turkish Presidential Cup with Fenerbahçe.',
        'angle_title': 'Meesseman was the Cup MVP, Allemand ran the offense',
        'angle': 'On Dec 9 in Gaziantep, Fenerbahçe beat Galatasaray 76-72. The Turkish federation named Emma Meesseman the MVP with 18 points. RTBF reported Julie Allemand with 6 points, 7 assists and 3 rebounds in 28 minutes. Both play for Fenerbahçe. Antonia Delaere and Kyara Linskens are the other WNBA ties on the exposure list. I do not have a December national-team camp list.',
    },
    'china': {
        'elements': ['tie', 'story', 'club'],
        'h1': 'China women\'s national basketball team',
        'title': 'China women\'s national basketball team: Han Xu, Li Yueru, WNBA ties | Full Court Buckets',
        'description': 'China is No. 7 in the FIBA women\'s ranking. Han Xu is in the WNBL, and Li Yueru\'s reported WCBA exit is dated and sourced.',
        'intro': 'China is No. 7, at 711.7 points. The search interest is the national team, and the winter fact is that the two WNBA centers are not in the same place. Han Xu is with Geelong in the WNBL. Li Yueru is the one tied to a WCBA club in a source I could check.',
        'angle_title': 'Do not treat Han Xu as a WCBA player this month',
        'angle': 'Han Xu\'s WNBL line is on her player page and on the WNBL hub: 10 games, 22.5 points and 8.5 rebounds through the Dec 7 feed. Li Yueru is on the Unrivaled Phantom roster. A Shanxi announcement, quoted by Titan Sports on Oct 14, said she would play part of the WCBA first stage and leave around Dec 18. That date is still ahead of this update, and I have not opened the original Shanxi post, so the exit is reported, not treated as completed.',
    },
    'italy': {
        'elements': ['tie', 'result', 'story'],
        'h1': 'Italy women\'s national basketball team',
        'title': 'Italy women\'s national basketball team: qualifier standing and WNBA ties | Full Court Buckets',
        'description': 'Italy is No. 13 in the FIBA women\'s ranking. Cecilia Zandalasini and Costanza Verona are the WNBA ties. The Schio exit is not confirmed here.',
        'intro': 'Italy is No. 13, at 480.4 points. The exposure file had Italy first in its EuroBasket qualifier group at 3-0 when the boxes were checked on Dec 1. That is the result I will stand behind.',
        'angle_title': 'A Schio exit for Zandalasini is still one newspaper\'s story',
        'angle': 'Il Giornale di Vicenza reported on Dec 1 that Cecilia Zandalasini was stepping away from Schio. A second site repeated that piece the same day. I do not count a rewrite of the same article as a second source, and Schio has not posted an exit on a page I have checked. She stays on this page as a WNBA tie. She does not get an overseas club line.',
    },
    'serbia': {
        'elements': ['tie', 'result', 'story'],
        'h1': 'Serbia women\'s national basketball team',
        'title': 'Serbia women\'s national basketball team: WNBA ties and qualifier standing | Full Court Buckets',
        'description': 'Serbia is No. 15 in the FIBA women\'s ranking. Angela Dugalic and Jovana Nogic are the WNBA ties, and the qualifier group was 3-0 on Dec 1.',
        'intro': 'Serbia is No. 15, at 471.7 points. The exposure file has Angela Dugalic and Jovana Nogic, and it had Serbia first in its group at 3-0, in a qualifying spot, on the Dec 1 check.',
        'angle_title': 'Two Mystics and Mercury guards, one group lead',
        'angle': 'Dugalic\'s 2026 WNBA line on that exposure file is 38 games and 2.7 points. Nogic\'s is 16 games and 10.4 points, and the file marks that she has spoken publicly about 2027. I am not assigning either of them a December club. Crvena zvezda is in EuroLeague Women Group E, which is a club fact, not a statement that Dugalic is on that roster.',
    },
    'hungary': {
        'elements': ['tie', 'result', 'club'],
        'h1': 'Hungary women\'s national basketball team',
        'title': 'Hungary women\'s national basketball team: Dorka Juhasz and the qualifier | Full Court Buckets',
        'description': 'Hungary is No. 16 in the FIBA women\'s ranking and led its qualifier group on Dec 1. Dorka Juhasz is at Galatasaray and on the Lynx.',
        'intro': 'Hungary is No. 16, at 418.8 points, and the exposure file had the team first in Group N at 3-0 on Dec 1. The WNBA tie is one player, and she is easy to find this month because she just played in the Turkish Cup final.',
        'angle_title': 'Juhasz is Hungary\'s WNBA player and a Galatasaray rebounder',
        'angle': 'Galatasaray\'s own recap of the Dec 9 Presidential Cup lists Dorka Juhász with 13 points, 9 rebounds and 5 assists. FIBA\'s Galatasaray team page, checked Dec 10, lists her at 8.3 rebounds per EuroLeague game. The games-played cell is not on that leaders card, so it is not filled in here. Her WNBA team is the Lynx.',
    },
    'turkiye': {
        'elements': ['tie', 'story', 'club'],
        'h1': 'Türkiye women\'s national basketball team',
        'title': 'Türkiye women\'s national basketball team and the WNBA club winter | Full Court Buckets',
        'description': 'Türkiye is No. 17 in the FIBA women\'s ranking. The national-team page points at the verified WNBA players on Fenerbahçe and Galatasaray, starting with Sevgi Uzun.',
        'intro': 'Türkiye is No. 17, at 398.8 points. The reason the country is on this site is the clubs, not a December camp. Fenerbahçe and Galatasaray played for the Presidential Cup on Dec 9, and several WNBA players were in that box score.',
        'angle_title': 'Sevgi Uzun is the confirmed national-team tie on the Cup roster',
        'angle': 'Galatasaray\'s recap gives Sevgi Uzun 14 points, 2 rebounds and 10 assists in the 76-72 loss. She has a WNBA page with the Sparks. An older exposure file also lists Kennedy Burke under Türkiye. I have not confirmed that she plays for the national team, so she is not counted here. The club list, with sources, is on the Turkey overseas page.',
    },
    'czechia': {
        'elements': ['tie', 'result', 'club'],
        'h1': 'Czechia women\'s national basketball team',
        'title': 'Czechia women\'s national basketball team: qualifier standing and USK Praha | Full Court Buckets',
        'description': 'Czechia is No. 18 and was outside the EuroBasket qualifying spots on Dec 1. USK Praha is a different story: the club is in EuroLeague Women Group F.',
        'intro': 'Czechia is No. 18, at 397.3 points, one place behind Türkiye. The national team and the Prague club are having different winters, and that split is the reason this page exists.',
        'angle_title': 'The national team went 0-3. The club is second in Group F.',
        'angle': 'The exposure file has Eliska Joklova as the WNBA tie and Czechia fourth in its group at 0-3, outside a qualifying spot, on Dec 1. ZVVZ USK Praha is 5-1 in EuroLeague Women Group F on the FIBA standings page checked Dec 10. The FFBB November list puts Aminata Gueye and Migna Touré at Prague. They are French national-team players, not Czech ones. The club is stacked. The national team is not.',
    },
    'slovenia': {
        'elements': ['tie', 'result', 'story'],
        'h1': 'Slovenia women\'s national basketball team',
        'title': 'Slovenia women\'s national basketball team: Jessica Shepard and the qualifier | Full Court Buckets',
        'description': 'Slovenia is No. 26 in the FIBA women\'s ranking. Jessica Shepard is the WNBA tie, and the qualifier group was 2-1 on Dec 1.',
        'intro': 'Slovenia is No. 26, at 242.1 points. The exposure file has one WNBA player, Jessica Shepard of the Wings, and a Group K record of 2-1, second, in a qualifying spot on Dec 1.',
        'angle_title': 'One WNBA starter is the whole tie',
        'angle': 'Shepard\'s 2026 line on the exposure file is 42 games, 42 starts, 31.7 minutes and 14.5 points. The file also says no public comment about 2027 was found. I am not adding a club. The distinct fact is how much of this qualifier window sits on one Wings center.',
    },
    'netherlands': {
        'elements': ['tie', 'result', 'story'],
        'h1': 'Netherlands women\'s national basketball team',
        'title': 'Netherlands women\'s national basketball team: Emese Hof and the qualifier | Full Court Buckets',
        'description': 'The Netherlands is No. 55 in the FIBA women\'s ranking. Emese Hof is the WNBA tie, and the qualifier group was 2-1 on Dec 1.',
        'intro': 'The Netherlands is No. 55, at 121.3 points, which is a long way from the teams at the top of this index. The exposure file still has the team second in its group at 2-1, in a qualifying spot, on Dec 1.',
        'angle_title': 'A small federation with one Lynx player in the spot',
        'angle': 'Emese Hof is the WNBA name, on the Lynx, with 3 games and 2.3 points on the exposure file. That is a thin WNBA line and a real qualifier position. I do not have a December camp list or a confirmed winter club beyond what is already on her player page.',
    },
    'finland': {
        'elements': ['tie', 'result', 'club'],
        'h1': 'Finland women\'s national basketball team',
        'title': 'Finland women\'s national basketball team: Awak Kuier and EuroBasket 2027 | Full Court Buckets',
        'description': 'Finland co-hosts EuroBasket Women 2027. Awak Kuier is the WNBA tie, at Galatasaray, with a FIBA qualifier line and a EuroLeague line.',
        'intro': 'Finland is No. 69, at 92.8 points, and it is one of the four EuroBasket Women 2027 hosts. The player who makes the page worth opening is Awak Kuier, who plays for the Wings and for Galatasaray.',
        'angle_title': 'Kuier\'s qualifier line and her EuroLeague line are both on FIBA',
        'angle': 'FIBA\'s player page, checked Dec 10, lists 4 games in the 2027 EuroBasket qualifiers at 18.5 points, 8.0 rebounds and 4.8 assists. The same page lists 6 EuroLeague games for Galatasaray at 15.0 points, 6.2 rebounds and 3.0 assists. The competition stats page has her at 31.1 minutes and 48.5 percent shooting across those 6 games. Galatasaray\'s Cup recap adds 19 points on Dec 9. Finland\'s host role is June 16 to 27, 2027, with Belgium, Lithuania and Sweden.',
    },
    'kenya': {
        'elements': ['tie', 'story', 'club'],
        'h1': 'Kenya women\'s national basketball team',
        'title': 'Kenya women\'s national basketball team: Madina Okot in the WNBL | Full Court Buckets',
        'description': 'Kenya is No. 85 in the FIBA women\'s ranking. Madina Okot, the WNBA tie, is with the Tasmania Jewels in the WNBL, with official per-game numbers.',
        'intro': 'Kenya is No. 85, at 73.5 points. The WNBA tie is Madina Okot of the Dream, and she is not in a Kenyan league this winter. She is with the Tasmania Jewels.',
        'angle_title': 'The national-team tie is an Australian-league stat line',
        'angle': 'The WNBL feed updated Dec 7 has Okot at 5 games, 13.4 points, 9.2 rebounds, 1.8 assists and 63.3 percent shooting in 22.0 minutes. That line is also on her WNBA page. AfroBasket 2027 is July 23 to Aug 1, host still not set on the calendar file. I am not inventing a Kenya camp roster around one player.',
    },
}

FOLDED = {
    'canada': 'Four WNBA players are on the exposure list: Bridget Carleton, Aaliyah Edwards, Kia Nurse and Kayla Alexander. Canada is qualified for AmeriCup 2027 in San Salvador, July 3 to 11. I do not have a licensed team photo or a national-team game inside the last 90 days, so this stays a section instead of a thin standalone page.',
    'brazil': 'Kamilla Cardoso and Damiris Dantas are the WNBA ties, and the exposure file has Brazil qualified for AmeriCup 2027. That is two of the five elements this site requires before a team gets its own URL.',
    'nigeria': 'Amy Okonkwo is the WNBA tie. The exposure file has Nigeria qualified for AfroBasket 2027 as a top-five team from 2025. No December result and no team photo were confirmed, so D\'Tigress stays on this hub.',
    'japan': 'Mai Yamamoto is the WNBA tie on the exposure list, 14 games and 5.1 points for the Aces in 2026. Asia Cup 2027 is in Cebu City, July 11 to 18. A 2030 World Cup host claim is not repeated here because the dates were not re-checked.',
    'great-britain': 'France beat Great Britain 104-57 on Nov 11, 2026, at the Vendéspace in Mouilleron-le-Captif. FIBA\'s game page and the FFBB recap both have that score. I do not have a confirmed WNBA player on the current GB roster, so the result lives here instead of on a one-fact team page.',
    'lithuania': 'Lithuania co-hosts EuroBasket Women 2027, and the final phase is in Vilnius on the calendar file. FIBA rank 34, 183.6 points. A winter club for a Lithuanian WNBA player was not confirmed, so there is no standalone page.',
    'mali': 'Sika Koné is the WNBA tie, and the exposure file has Mali qualified for AfroBasket 2027 from a top-five finish in 2025. No recent box score was re-pulled.',
    'korea': 'The exposure file lists Jihyun Park of the Sparks, 36 games and 2.2 points in 2026. South Korea is No. 14, at 475.1 points, on the Asia Cup path. That is not enough for a separate URL.',
}


def lead_pack(page_id: str):
    import intl_leads
    fact = intl_leads.opening(page_id)
    photo = og = alt = ''
    if fact.get('photo'):
        photo = ui.figure(
            fact['photo'], fact.get('alt') or '', fact.get('credit') or '', logo=bool(fact.get('logo')),
        )
        og = 'https://fullcourtbuckets.com/images/international/' + fact['photo'] + '-og.jpg'
        alt = fact.get('alt') or ''
    return fact['text'], photo, og, alt


def wnba_team(root: Path, slug: str) -> str:
    path = root / 'data' / 'wnba' / 'players' / f'{slug}.json'
    if not path.is_file():
        return ''
    data = json.loads(path.read_text(encoding='utf-8'))
    team = data.get('current_team') or {}
    return team.get('full_name') or ''


def wnbl_rows(root: Path, slugs: dict) -> list[dict]:
    bundle = json.loads((root / 'data' / 'wnbl' / 'players.json').read_text(encoding='utf-8'))
    by = {player.get('wnba_slug'): player for player in bundle.get('players') or []}
    rows = []
    for slug in wnbl_data.FIFTEEN:
        player = by.get(slug)
        if not player:
            continue
        rows.append({
            'name': player['name'],
            'slug': slug,
            'wnba': wnba_team(root, slug),
            'club': player['team'],
            'country': 'Australia',
            'league': 'WNBL',
            'competition': 'WNBL',
            'gp': player.get('g'),
            'min': player.get('mpg'),
            'ppg': player.get('ppg'),
            'rpg': player.get('rpg'),
            'apg': player.get('apg'),
            'fg': f"{player.get('fg_pct')}%" if player.get('fg_pct') is not None else '',
            'as_of': 'Dec 7, 2026',
            'source': 'wnbl',
            'unrivaled': 'no',
        })
    return rows


def manual_rows() -> list[dict]:
    return [
        {'name': 'Lauren Betts', 'slug': 'lauren-betts', 'club': 'Fenerbahçe', 'country': 'Turkey', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women, TKBL', 'gp': 6, 'min': 21.6, 'ppg': 13.2, 'rpg': 7.7, 'apg': 1.0, 'fg': '72.5%', 'as_of': 'Dec 10, 2026', 'source': 'betts', 'unrivaled': 'no'},
        {'name': 'Emma Meesseman', 'slug': 'emma-meesseman', 'club': 'Fenerbahçe', 'country': 'Turkey', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women, TKBL', 'gp': '', 'min': '', 'ppg': 11.7, 'rpg': 5.7, 'apg': '', 'fg': '', 'as_of': 'Dec 10, 2026', 'source': 'fener-leaders', 'unrivaled': 'no'},
        {'name': 'Julie Allemand', 'slug': 'julie-allemand', 'club': 'Fenerbahçe', 'country': 'Turkey', 'league': 'TKBL', 'competition': 'TKBL, EuroLeague Women', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Dec 9, 2026', 'source': 'cup', 'unrivaled': 'no', 'note': 'Cup line: 6 points, 7 assists, 3 rebounds (RTBF).'},
        {'name': 'Nell Angloma', 'slug': 'nell-angloma', 'club': 'Fenerbahçe', 'country': 'Turkey', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women, TKBL', 'gp': '', 'min': '', 'ppg': 12.5, 'rpg': 4.8, 'apg': '', 'fg': '', 'as_of': 'Dec 10, 2026', 'source': 'fener-leaders', 'unrivaled': 'no'},
        {'name': 'Leila Lacan', 'slug': 'leila-lacan', 'club': 'Fenerbahçe', 'country': 'Turkey', 'league': 'TKBL', 'competition': 'TKBL', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Dec 9, 2026', 'source': 'fanatik', 'unrivaled': 'no', 'note': 'Fanatik box: 7 points in the Cup. The federation recap did not print a full Fenerbahçe line.'},
        {'name': 'Awak Kuier', 'slug': 'awak-kuier', 'club': 'Galatasaray', 'country': 'Turkey', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women, TKBL', 'gp': 6, 'min': 31.1, 'ppg': 15.0, 'rpg': 6.2, 'apg': 3.0, 'fg': '48.5%', 'as_of': 'Dec 10, 2026', 'source': 'kuier', 'unrivaled': 'no'},
        {'name': 'Natasha Howard', 'slug': 'natasha-howard', 'club': 'Galatasaray', 'country': 'Turkey', 'league': 'TKBL', 'competition': 'TKBL, EuroLeague Women', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Dec 9, 2026', 'source': 'gs', 'unrivaled': 'no', 'note': 'Cup line: 10 points, 5 rebounds, 2 assists (Galatasaray.org).'},
        {'name': 'Dorka Juhasz', 'slug': 'dorka-juhasz', 'club': 'Galatasaray', 'country': 'Turkey', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women, TKBL', 'gp': '', 'min': '', 'ppg': '', 'rpg': 8.3, 'apg': '', 'fg': '', 'as_of': 'Dec 10, 2026', 'source': 'gala-leaders', 'unrivaled': 'no', 'note': 'Cup line: 13 points, 9 rebounds, 5 assists.'},
        {'name': 'Janelle Salaun', 'slug': 'janelle-salaun', 'club': 'Galatasaray', 'country': 'Turkey', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women, TKBL', 'gp': '', 'min': '', 'ppg': 12.0, 'rpg': 7.0, 'apg': '', 'fg': '', 'as_of': 'Dec 10, 2026', 'source': 'gala-leaders', 'unrivaled': 'no', 'note': 'Cup line: 6 points, 8 rebounds.'},
        {'name': 'Sevgi Uzun', 'slug': 'sevgi-uzun', 'club': 'Galatasaray', 'country': 'Turkey', 'league': 'TKBL', 'competition': 'TKBL', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Dec 9, 2026', 'source': 'gs', 'unrivaled': 'no', 'note': 'Cup line: 14 points, 2 rebounds, 10 assists.'},
        {'name': 'Marine Fauthoux', 'slug': 'marine-fauthoux', 'club': 'Galatasaray', 'country': 'Turkey', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women, TKBL', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': 3.8, 'fg': '', 'as_of': 'Dec 10, 2026', 'source': 'gala-leaders', 'unrivaled': 'no'},
        {'name': 'Marieme Badiane', 'slug': '', 'club': 'Besiktas', 'country': 'Turkey', 'league': 'TKBL', 'competition': 'TKBL', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Oct 27, 2026', 'source': 'ffbb', 'unrivaled': 'no'},
        {'name': 'Aminata Gueye', 'slug': 'aminata-gueye', 'club': 'USK Praha', 'country': 'Czechia', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Oct 27, 2026', 'source': 'ffbb', 'unrivaled': 'no'},
        {'name': 'Migna Toure', 'slug': 'mamignan-toure', 'club': 'USK Praha', 'country': 'Czechia', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Oct 27, 2026', 'source': 'ffbb', 'unrivaled': 'no'},
        {'name': 'Noemie Brochant', 'slug': 'noemie-brochant', 'club': 'Flammes Carolo', 'country': 'France', 'league': 'EuroLeague Women', 'competition': 'EuroLeague Women', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Oct 27, 2026', 'source': 'ffbb', 'unrivaled': 'no'},
        {'name': 'Li Yueru', 'slug': 'li-yueru', 'club': 'Shanxi', 'country': 'China', 'league': 'WCBA', 'competition': 'WCBA', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Oct 14, 2026', 'source': 'titan', 'unrivaled': 'yes', 'note': 'Shanxi announcement quoted by Titan Sports: leave around Dec 18 for Unrivaled, then return. Not treated as completed on Dec 10.'},
        {'name': 'Gabby Williams', 'slug': 'gabby-williams', 'club': 'Unrivaled Laces', 'country': 'United States', 'league': 'Unrivaled', 'competition': 'Unrivaled', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Nov 4, 2026', 'source': 'unrivaled', 'unrivaled': 'yes'},
        {'name': 'Marine Johannes', 'slug': 'marine-johannes', 'club': 'Unrivaled Laces', 'country': 'United States', 'league': 'Unrivaled', 'competition': 'Unrivaled', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Nov 4, 2026', 'source': 'unrivaled', 'unrivaled': 'yes'},
        {'name': 'Dominique Malonga', 'slug': 'dominique-malonga', 'club': 'Unrivaled Breeze', 'country': 'United States', 'league': 'Unrivaled', 'competition': 'Unrivaled', 'gp': '', 'min': '', 'ppg': '', 'rpg': '', 'apg': '', 'fg': '', 'as_of': 'Nov 4, 2026', 'source': 'unrivaled', 'unrivaled': 'yes'},
    ]


def all_rows(root: Path, slugs: dict) -> list[dict]:
    rows = []
    for row in wnbl_rows(root, slugs) + manual_rows():
        if not row.get('wnba'):
            row['wnba'] = wnba_team(root, row['slug']) if row.get('slug') else ''
        rows.append(row)
    return rows


def write_placements(root: Path, rows: list[dict]) -> None:
    path = root / 'data' / 'international' / 'overseas-placements.csv'
    fields = ['player', 'slug', 'wnba_team', 'club', 'club_country', 'league', 'competition', 'start_date', 'end_or_exit_date', 'exit_reason', 'source_url', 'source_date', 'verified']
    sources = {
        'wnbl': 'https://www.wnbl.com.au/stats',
        'betts': 'https://www.fiba.basketball/en/events/euroleague-women-26-27/teams/fenerbahce-tarfin/268462-lauren-betts',
        'kuier': 'https://www.fiba.basketball/en/players/239103-awak-kuier',
        'fener-leaders': 'https://www.fiba.basketball/en/events/euroleague-women-26-27/teams/fenerbahce-tarfin',
        'gala-leaders': 'https://www.fiba.basketball/en/events/euroleague-women-26-27/teams/galatasaray-cagdas-faktoring',
        'gs': 'https://www.galatasaray.org/haber/basketbol/kadin-basketbol/fenerbahce-tarfin-76-72-galatasaray-cagdas-faktoring/61597',
        'cup': 'https://www.rtbf.be/article/julie-allemand-et-emma-meesseman-mvp-gagnent-la-supercoupe-de-turquie-avec-fenerbahce-11827827',
        'fanatik': 'https://www.fanatik.com.tr/fenerbahce-kadin-basketbol/basketbol/ozet-2026-kadinlar-cumhurbaskanligi-kupasi-fenerbahcenin-fenerbahce-tarfin-2647491',
        'ffbb': 'https://www.ffbb.com/actualites/14-joueuses-retenues-pour-debuter-les-qualifications',
        'titan': 'https://www.ttplus.cn/publish/app/data/2026/10/14/663246/os_news.html',
        'unrivaled': 'https://www.unrivaled.basketball/news/unrivaled-announces-2027-club-rosters-j51bz0hxvcux',
    }
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                'player': row['name'],
                'slug': row.get('slug') or '',
                'wnba_team': row.get('wnba') or '',
                'club': row['club'],
                'club_country': row['country'],
                'league': row['league'],
                'competition': row['competition'],
                'start_date': '',
                'end_or_exit_date': 'around Dec 18, 2026' if row['name'] == 'Li Yueru' else '',
                'exit_reason': 'Unrivaled, reported' if row['name'] == 'Li Yueru' else '',
                'source_url': sources.get(row['source'], ''),
                'source_date': row.get('as_of') or '',
                'verified': 'yes',
            })


def write_player_json(root: Path, rows: list[dict]) -> None:
    """Blocks for the top profiles whose winter status is confirmed."""
    by_slug = {row['slug']: row for row in rows if row.get('slug')}
    blocks = {}

    def base(slug, line, note, links, stats=None):
        blocks[slug] = {
            'slug': slug,
            'publish_block': True,
            'line': line,
            'note': note,
            'links': links,
            'club_stats': stats or [],
            'updated_label': UPDATED,
            'winter_status': 'set',
        }

    betts = by_slug['lauren-betts']
    base(
        'lauren-betts',
        'This winter: Fenerbahçe, Turkish league (TKBL) and EuroLeague Women, Turkey.',
        'Latest result: Presidential Cup, Dec 9, 2026, Fenerbahçe 76, Galatasaray 72. Betts scored 6, in the Fanatik box. The Turkish federation recap confirms the score, the venue in Gaziantep, and Meesseman as MVP. A Turkish-league per-game line is not on this page.',
        [('All WNBA players overseas', '/overseas/'), ('Turkey', '/overseas/turkey/'), ('EuroLeague Women', '/overseas/euroleague-women/'), ('The Fenerbahçe story', '/news/lauren-betts-fenerbahce-stats-schedule/')],
        [{'competition': 'EuroLeague Women', 'gp': betts['gp'], 'min': betts['min'], 'ppg': betts['ppg'], 'rpg': betts['rpg'], 'apg': betts['apg'], 'fg_pct': betts['fg'], 'as_of': 'Dec 10, 2026'}],
    )
    for slug, club, country_href in (
        ('kate-martin', 'Bendigo Spirit', '/national-teams/australia/'),
        ('han-xu', 'Geelong Venom', '/national-teams/australia/'),
        ('madina-okot', 'Tasmania Jewels', '/national-teams/kenya/'),
        ('gianna-kneepkens', 'Tasmania Jewels', '/national-teams/australia/'),
    ):
        row = by_slug[slug]
        base(
            slug,
            f'This winter: {club}, WNBL, Australia.',
            'The full WNBL line, including plus-minus, is in the WNBL season section on this page. These averages are the same official feed.',
            [('All WNBA players overseas', '/overseas/'), ('WNBL hub', '/wnbl/'), ('Country page', country_href)],
            [{'competition': 'WNBL', 'gp': row['gp'], 'min': row['min'], 'ppg': row['ppg'], 'rpg': row['rpg'], 'apg': row['apg'], 'fg_pct': row['fg'], 'as_of': 'Dec 7, 2026'}],
        )
    base(
        'gabby-williams',
        'This winter: Unrivaled, Laces. No overseas club is listed on this page.',
        'The Nov 4, 2026 Unrivaled roster release puts Williams on Laces. A European club is not confirmed here.',
        [('Unrivaled', '/unrivaled/'), ('All WNBA players overseas', '/overseas/'), ('France', '/national-teams/france/')],
    )
    base(
        'marine-johannes',
        'This winter: Unrivaled, Laces. No overseas club is listed on this page.',
        'The Nov 4, 2026 Unrivaled roster release puts Johannès on Laces. She was also left off France\'s November qualifier list of 14.',
        [('Unrivaled', '/unrivaled/'), ('All WNBA players overseas', '/overseas/'), ('France', '/national-teams/france/')],
    )
    base(
        'dominique-malonga',
        'This winter: Unrivaled, Breeze. No overseas club is listed on this page.',
        'The Nov 4, 2026 Unrivaled roster release puts Malonga on the Breeze. She was not on France\'s November list of 14.',
        [('Unrivaled', '/unrivaled/'), ('All WNBA players overseas', '/overseas/'), ('France', '/national-teams/france/')],
    )
    base(
        'natasha-howard',
        'This winter: Galatasaray, Turkish league and EuroLeague Women, Turkey.',
        'Galatasaray.org lists 10 points, 5 rebounds and 2 assists in the Dec 9 Presidential Cup. A EuroLeague per-game line was not on the team leaders card I checked, so it is not printed.',
        [('All WNBA players overseas', '/overseas/'), ('Turkey', '/overseas/turkey/')],
    )
    path = root / 'data' / 'international' / 'player-overseas.json'
    path.write_text(json.dumps(blocks, indent=2), encoding='utf-8')


def exposure_by_country(root: Path) -> dict[str, list[dict]]:
    path = root / 'news' / 'wnba-2027-offseason-fiba-exposure' / 'data' / 'fiba-2027-players.csv'
    grouped: dict[str, list[dict]] = {}
    with path.open(encoding='utf-8', newline='') as handle:
        for row in csv.DictReader(handle):
            country = row['country']
            if country == 'Türkiye' and row['player'] == 'Kennedy Burke':
                continue
            grouped.setdefault(country, []).append(row)
    return grouped


COUNTRY_KEY = {
    'usa': 'USA',
    'france': 'France',
    'spain': 'Spain',
    'germany': 'Germany',
    'australia': 'Australia',
    'belgium': 'Belgium',
    'china': 'China',
    'italy': 'Italy',
    'serbia': 'Serbia',
    'hungary': 'Hungary',
    'turkiye': 'Türkiye',
    'czechia': 'Czechia',
    'slovenia': 'Slovenia',
    'netherlands': 'Netherlands',
    'finland': 'Finland',
    'kenya': 'Kenya',
}


def guard(published: dict) -> None:
    from difflib import SequenceMatcher
    for slug, page in published.items():
        if len(page['elements']) < 3:
            raise RuntimeError(f'{slug} has fewer than 3 unique elements')
    slugs = list(published)
    for i, left in enumerate(slugs):
        for right in slugs[i + 1:]:
            a = published[left]['intro'] + ' ' + published[left]['angle']
            b = published[right]['intro'] + ' ' + published[right]['angle']
            ratio = SequenceMatcher(None, a, b).ratio()
            if ratio > 0.70:
                raise RuntimeError(f'{left} and {right} share {ratio:.0%} boilerplate')


def part(title, description, route, trail, body, og='', og_alt='') -> dict:
    return {
        'title': title,
        'description': description,
        'route': route,
        'body': ui.crumbs(trail) + body,
        'graph': ui.ld(title, description, route, trail),
        'og': og,
        'og_alt': og_alt,
    }


def overseas_page(rows: list[dict], slugs: dict) -> dict:
    overseas = [row for row in rows if row['league'] != 'Unrivaled']
    countries = sorted({row['country'] for row in overseas})
    leaving = [row for row in overseas if row.get('unrivaled') == 'yes']
    country_counts = []
    for country in countries:
        group = [row for row in overseas if row['country'] == country]
        clubs = sorted({row['club'] for row in group})
        href = {
            'Turkey': '/overseas/turkey/',
            'Australia': '/wnbl/',
            'China': '/overseas/china/',
        }.get(country, '')
        link = f'<a href="{href}">{ui.esc(country)} page</a>' if href else 'no child page yet'
        leagues = ', '.join(sorted({row['league'] for row in group}))
        country_counts.append((len(group), (
            '<tr>'
            f'<th scope="row">{ui.esc(country)}</th>'
            f'<td>{ui.esc(leagues)}</td>'
            f'<td>{len(group)}</td>'
            f'<td>{ui.esc(", ".join(clubs))}</td>'
            f'<td>{link}</td></tr>'
        )))
    country_counts.sort(key=lambda item: (-item[0], item[1]))
    options_country = ''.join(f'<option>{ui.esc(c)}</option>' for c in countries + ['United States'])
    teams = sorted({row['wnba'] for row in rows if row.get('wnba')})
    options_team = ''.join(f'<option>{ui.esc(t)}</option>' for t in teams)
    leagues = sorted({row['league'] for row in rows})
    options_league = ''.join(f'<option>{ui.esc(l)}</option>' for l in leagues)
    player_rows = []
    for row in sorted(rows, key=lambda item: item['name']):
        player_rows.append(
            f'<tr data-country="{ui.esc(row["country"])}" data-wnba="{ui.esc(row.get("wnba") or "")}" data-league="{ui.esc(row["league"])}">'
            f'<th scope="row">{ui.cell_link(row["name"], row.get("slug") or "", slugs)}</th>'
            f'<td>{ui.esc(row.get("wnba") or "not listed")}</td>'
            f'<td>{ui.esc(row["club"])}</td>'
            f'<td>{ui.esc(row["country"])}</td>'
            f'<td>{ui.esc(row["competition"])}</td>'
            f'<td>{ui.esc("yes" if row.get("unrivaled") == "yes" else "no")}</td></tr>'
        )
    lead, photo, og, og_alt = lead_pack('overseas')
    intro = (
        '<h1>WNBA players overseas: 2026-27 tracker</h1>'
        f'<p class="lead">{ui.esc(lead)}</p>'
    )
    sections = [
        ('summary', 'Where the verified list stands', ui.cards([
            ('Players tracked overseas', str(len(overseas))),
            ('Countries with a verified placement', str(len(countries))),
            ('Of those, headed to Unrivaled', str(len(leaving))),
            ('Next key date', 'Dec 16, 2026'),
        ]) + '<p>These four numbers count rows that have a source. They are not a full offseason spreadsheet.</p>'),
        ('countries', 'By country', ui.table(
            'Verified placements only, as of Dec 10, 2026. A club that shows up only on a secondary tracker is left off. Australia uses the WNBL feed through Dec 7.',
            ['Country', 'League', 'WNBA players verified', 'Clubs', 'Page'],
            [html for _count, html in country_counts],
            'Countries',
        )),
        ('players', 'By player', (
            '<div class="intl-filters">'
            f'<label>Country <select id="f-country"><option value="">All</option>{options_country}</select></label>'
            f'<label>WNBA team <select id="f-team"><option value="">All</option>{options_team}</select></label>'
            f'<label>League <select id="f-league"><option value="">All</option>{options_league}</select></label>'
            '</div>'
            + ui.table(
                'Each row is verified. Unrivaled-only players are listed so the filter can separate them from overseas clubs.',
                ['Player', 'WNBA team', 'Club', 'Country', 'Competition', 'Unrivaled 2027?'],
                player_rows,
                'Players',
            )
            + '<script>(function(){var t=document.querySelector(\'[aria-label="Players"]\');if(!t)return;function apply(){var c=document.getElementById("f-country").value,w=document.getElementById("f-team").value,l=document.getElementById("f-league").value;t.querySelectorAll("tbody tr").forEach(function(tr){tr.hidden=(c&&tr.dataset.country!==c)||(w&&tr.dataset.wnba!==w)||(l&&tr.dataset.league!==l);});}["f-country","f-team","f-league"].forEach(function(id){document.getElementById(id).addEventListener("change",apply);});})();</script>'
        )),
        ('turkey', 'Turkey, the first country page', (
            f'<p>{ui.logo("galatasaray")}Fenerbahçe beat Galatasaray 76-72 in the Turkish Women\'s Presidential Cup on Dec 9 in Gaziantep. The federation named Emma Meesseman MVP with 18 points. The <a href="/overseas/turkey/">Turkey page</a> has the rest of the verified scoring and the EuroLeague lines.</p>'
        )),
        ('pay', 'Why they go, and what they earn', (
            '<p>The WNBA season is over by the fall, and the European and Australian leagues run through the winter. Unrivaled then pulls a group back in January. That is the calendar reason.</p>'
            '<p>Club salaries are not published in a form I can cite, so this page does not print a pay range.</p>'
        )),
        ('related', 'Related on this site', (
            '<ul><li><a href="/unrivaled/">Unrivaled 2027</a></li>'
            '<li><a href="/wnbl/">WNBL</a></li>'
            '<li><a href="/national-teams/">National teams</a></li>'
            '<li><a href="/news/wnba-2027-offseason-fiba-exposure/">2027 offseason and FIBA exposure</a></li></ul>'
        )),
    ]
    notes = ui.sources_block([
        ('FIBA women\'s ranking', 'https://www.fiba.basketball/en/ranking/women'),
        ('Turkish federation, Presidential Cup', 'https://www.tbf.org.tr/haber/31-cumhurbaskanligi-kadinlar-basketbol-kupasi-nda-sampiyon-fenerbahce-tarfin-2026-12-09'),
        ('WNBL stats', 'https://www.wnbl.com.au/stats'),
        ('EuroLeague Women standings', 'https://www.fiba.basketball/en/events/euroleague-women-26-27/standings'),
    ])
    body = intro + ui.layout('', photo, sections, notes)
    return part(
        'WNBA players overseas: 2026-27 tracker by country and club | Full Court Buckets',
        'Where WNBA players are playing this winter, country by country and club by club, with the placements and stats that have a source.',
        '/overseas/',
        [('Home', '/'), ('Overseas', '/overseas/')],
        body,
        og,
        og_alt,
    )


def turkey_page(rows: list[dict], slugs: dict) -> dict:
    turkey = [row for row in rows if row['country'] == 'Turkey']
    body_rows = []
    for row in turkey:
        body_rows.append(
            '<tr>'
            f'<th scope="row">{ui.cell_link(row["name"], row.get("slug") or "", slugs)}</th>'
            f'<td>{ui.esc(row.get("wnba") or "not listed")}</td>'
            f'<td>{ui.esc(row["club"])}</td>'
            f'<td>{ui.esc(row["competition"])}</td>'
            f'<td>{ui.esc(row["gp"] if row["gp"] != "" else "not listed")}</td>'
            f'<td>{ui.esc(row["ppg"] if row["ppg"] != "" else "not listed")}</td>'
            f'<td>{ui.esc(row["rpg"] if row["rpg"] != "" else "not listed")}</td>'
            f'<td>{ui.esc(row["apg"] if row["apg"] != "" else "not listed")}</td></tr>'
        )
    lead, photo, og, og_alt = lead_pack('turkey')
    intro = (
        '<h1>WNBA players in Turkey, 2026-27</h1>'
        f'<p class="lead">{ui.esc(lead)}</p>'
    )
    cup = (
        '<div class="intl-card"><span>Turkish Women\'s Presidential Cup</span><b>Fenerbahçe 76, Galatasaray 72</b></div>'
        '<p>Dec 9, 2026, Kamil Ocak Spor Salonu, Gaziantep. The Turkish federation has the score and names Emma Meesseman MVP with 18 points, plus Nell Angloma with 13. Galatasaray.org lists Kuier 19, Uzun 14, Juhász 13, Howard 10, Erdoğan 10 and Salaün 6. Fanatik\'s box adds Onar 12, Lacan 7, Allemand 6 and Betts 6 for Fenerbahçe. Tima Pouye\'s injury is not on the federation recap I used, so it is not repeated here.</p>'
        '<p><a href="/news/lauren-betts-fenerbahce-stats-schedule/">Lauren Betts at Fenerbahçe: the stats story</a></p>'
    )
    clubs = (
        f'<article class="club-card"><h3 class="club-name">Fenerbahçe</h3><p>EuroLeague Women Group F, 5-1 on the FIBA standings page, and TKBL. Verified WNBA-tied names: Betts, Meesseman, Allemand, Angloma, Lacan. Next listed game: Wednesday, Dec 16, against Tango Bourges in Istanbul. FIBA lists a 17:00 tip. That is 6:00 a.m. PT if the clock is local.</p></article>'
        f'<article class="club-card"><h3 class="club-name">{ui.logo("galatasaray")}Galatasaray</h3><p>EuroLeague Women Group E, 3-3. Verified names: Kuier, Howard, Juhasz, Salaün, Uzun, Fauthoux. FIBA lists Galatasaray at Kibirkstis in Vilnius on Dec 16, 17:00 local.</p></article>'
        '<article class="club-card"><h3>Besiktas</h3><p>Marième Badiane is listed at Besiktas on the FFBB November camp release. She does not have a player page here. A stat line was not pulled.</p></article>'
        '<p>Çukurova names from secondary trackers are not on this page. I could not confirm them from a club or federation source in this pass.</p>'
    )
    watch = (
        '<p>The Presidential Cup was on TRT Spor, according to the Turkish federation. I have not confirmed a season-long US broadcast for the Turkish league.</p>'
        f'<p>{ui.logo("euroleague-women")}For EuroLeague Women, check the competition YouTube channel. I have not confirmed that every game is available in the US, and some territories are geo-blocked.</p>'
        '<p>National team: <a href="/national-teams/turkiye/">Türkiye</a>. Tracker: <a href="/overseas/">all overseas placements</a>.</p>'
    )
    sections = [
        ('cup', 'Presidential Cup', cup),
        ('players', 'WNBA players on Turkish clubs', ui.table(
            'Per-game cells are EuroLeague Women unless the note on the overseas file says the number is from the Cup. TKBL season averages were not pulled.',
            ['Player', 'WNBA team', 'Club', 'Competitions', 'GP', 'PPG', 'RPG', 'APG'],
            body_rows,
            'Turkey players',
        )),
        ('clubs', 'Clubs', clubs),
        ('watch', 'Where to watch in the US', watch),
    ]
    notes = ui.sources_block([
        ('Turkish Basketball Federation', 'https://www.tbf.org.tr/haber/31-cumhurbaskanligi-kadinlar-basketbol-kupasi-nda-sampiyon-fenerbahce-tarfin-2026-12-09'),
        ('Galatasaray match recap', 'https://www.galatasaray.org/haber/basketbol/kadin-basketbol/fenerbahce-tarfin-76-72-galatasaray-cagdas-faktoring/61597'),
        ('Lauren Betts, FIBA EuroLeague Women', 'https://www.fiba.basketball/en/events/euroleague-women-26-27/teams/fenerbahce-tarfin/268462-lauren-betts'),
        ('Awak Kuier, FIBA', 'https://www.fiba.basketball/en/players/239103-awak-kuier'),
        ('FFBB November list', 'https://www.ffbb.com/actualites/14-joueuses-retenues-pour-debuter-les-qualifications'),
    ])
    body = intro + ui.layout('', photo, sections, notes)
    return part(
        'WNBA players in Turkey 2026-27: Fenerbahçe, Galatasaray and more | Full Court Buckets',
        'Every WNBA player confirmed on a Turkish club this season, with club, league, the numbers that have a source, and the Presidential Cup result.',
        '/overseas/turkey/',
        [('Home', '/'), ('Overseas', '/overseas/'), ('Turkey', '/overseas/turkey/')],
        body,
        og,
        og_alt,
    )


def euroleague_page(rows: list[dict], slugs: dict) -> dict:
    groups = [
        ('E', [
            ('Casademont Zaragoza', 6, 0),
            ('Beretta Famila Schio', 5, 1),
            ('KKZ Crvena zvezda', 4, 2),
            ('Galatasaray', 3, 3),
            ('Kibirkstis-TOKS', 3, 3),
            ('Basket Landes', 2, 4),
        ]),
        ('F', [
            ('Fenerbahçe', 5, 1),
            ('ZVVZ USK Praha', 5, 1),
            ('Valencia Basket', 4, 2),
            ('Tango Bourges', 4, 2),
            ('Flammes Carolo', 3, 3),
            ('Emlak Konut', 2, 4),
        ]),
    ]
    names = {
        'Fenerbahçe': 'Betts, Meesseman, Angloma',
        'Galatasaray': 'Kuier, Salaün, Juhasz, Fauthoux',
        'ZVVZ USK Praha': 'Gueye, Touré (France camp list)',
        'Flammes Carolo': 'Brochant (France camp list)',
    }
    blocks = []
    for group, teams in groups:
        html_rows = []
        for i, (team, wins, losses) in enumerate(teams, start=1):
            html_rows.append(
                f'<tr><td>{i}</td><th scope="row">{ui.esc(team)}</th><td>{wins}</td><td>{losses}</td>'
                f'<td>{ui.esc(names.get(team, "none verified"))}</td></tr>'
            )
        blocks.append('<h3>Group ' + group + '</h3>' + ui.table(
            'Win-loss from the FIBA standings page, checked Dec 10, 2026. Points scored and allowed were not on that card, so those columns are omitted. Play-in dates and the Final Six were not re-checked, so they are not in this section.',
            ['Pos', 'Team', 'W', 'L', 'Verified WNBA-tied players'],
            html_rows,
            f'Group {group}',
        ))
    elw = [row for row in rows if 'EuroLeague' in row['league'] or 'EuroLeague' in row['competition']]
    stat_rows = []
    for row in elw:
        if row['ppg'] == '' and row['rpg'] == '' and row['apg'] == '':
            continue
        stat_rows.append(
            '<tr>'
            f'<th scope="row">{ui.cell_link(row["name"], row.get("slug") or "", slugs)}</th>'
            f'<td>{ui.esc(row.get("wnba") or "not listed")}</td>'
            f'<td>{ui.esc(row["club"])}</td>'
            f'<td>{ui.esc(row["gp"] if row["gp"] != "" else "not listed")}</td>'
            f'<td>{ui.esc(row["ppg"] if row["ppg"] != "" else "not listed")}</td>'
            f'<td>{ui.esc(row["rpg"] if row["rpg"] != "" else "not listed")}</td>'
            f'<td>{ui.esc(row["apg"] if row["apg"] != "" else "not listed")}</td></tr>'
        )
    lead, photo, og, og_alt = lead_pack('euroleague-women')
    intro = (
        '<h1>EuroLeague Women 2026-27: how to watch, standings and WNBA players</h1>'
        f'<p class="lead">{ui.logo("euroleague-women")}{ui.esc(lead)}</p>'
    )
    watch = (
        '<p>I have not confirmed a US television partner. The competition posts games on its YouTube channel, and that feed is geo-blocked in some countries. Check the channel before the Dec 16 tip.</p>'
        '<p>Fenerbahçe vs Tango Bourges is listed by FIBA for Wednesday, Dec 16, in Istanbul, at 17:00. If that clock is local, it is 6:00 a.m. PT. Galatasaray is listed the same day in Vilnius at 17:00 local.</p>'
    )
    sections = [
        ('standings', 'Second-round standings', ''.join(blocks)),
        ('players', 'WNBA-tied players with a EuroLeague number', ui.table(
            'Only rows where FIBA printed at least one rate. Empty rates stay off the table.',
            ['Player', 'WNBA team', 'Club', 'GP', 'PPG', 'RPG', 'APG'],
            stat_rows,
            'EuroLeague players',
        )),
        ('week', 'This week', (
            '<p>Wednesday, Dec 16: Fenerbahçe vs Bourges, Istanbul, 17:00 listed by FIBA. That is 6:00 a.m. PT if the clock is local. Galatasaray is at Kibirkstis in Vilnius the same day, also 17:00 local. I have not confirmed a US television partner. Check the EuroLeague Women YouTube channel. Some countries are geo-blocked.</p>'
            '<p><a href="/overseas/">Overseas tracker</a>. <a href="/overseas/turkey/">Turkey</a>.</p>'
        )),
        ('dates', 'Dates already on the record', (
            '<ul><li>Betts\' first logged Fenerbahçe game: Oct 14, 2026, against Valencia.</li>'
            '<li>Second-round groups confirmed by FIBA on Dec 2, 2026, with results carried over.</li>'
            '<li>Second round opens Dec 16, 2026.</li></ul>'
        )),
    ]
    notes = ui.sources_block([
        ('FIBA standings', 'https://www.fiba.basketball/en/events/euroleague-women-26-27/standings'),
        ('FIBA second-round groups, Dec 2, 2026', 'https://about.fiba.basketball/en/regions/europe/news/second-round-groups-confirmed-euroleague-women-26-27'),
        ('FIBA event page, Dec 16 schedule', 'https://www.fiba.basketball/en/events/euroleague-women-26-27'),
    ])
    body = intro + ui.layout('', photo, sections, notes)
    return part(
        'EuroLeague Women 2026-27: how to watch in the US, standings, WNBA players | Full Court Buckets',
        'EuroLeague Women second-round groups and win-loss, the WNBA-tied players with a FIBA line, and the Dec 16 games with the tip times FIBA listed.',
        '/overseas/euroleague-women/',
        [('Home', '/'), ('Overseas', '/overseas/'), ('EuroLeague Women', '/overseas/euroleague-women/')],
        body,
        og,
        og_alt,
    )


def china_page(rows: list[dict], slugs: dict) -> dict:
    china = [row for row in rows if row['country'] == 'China']
    body_rows = []
    for row in china:
        body_rows.append(
            '<tr>'
            f'<th scope="row">{ui.cell_link(row["name"], row.get("slug") or "", slugs)}</th>'
            f'<td>{ui.esc(row.get("wnba") or "not listed")}</td>'
            f'<td>{ui.esc(row["club"])}</td>'
            f'<td>reported still with the club until about Dec 18</td>'
            f'<td>around Dec 18, 2026, reported</td>'
            '<td>not listed</td><td>not listed</td><td>not listed</td></tr>'
        )
    lead, photo, og, og_alt = lead_pack('china')
    intro = (
        '<h1>WNBA players in China: 2026-27 WCBA tracker</h1>'
        f'<p class="lead">{ui.esc(lead)}</p>'
    )
    sections = [
        ('summary', 'What is confirmed', ui.cards([
            ('WNBA players verified in the WCBA', str(len(china))),
            ('Clubs with a verified name', 'Shanxi'),
            ('Reported Unrivaled exits', '1'),
            ('Unrivaled opening', 'Jan 8, 2027'),
        ])),
        ('players', 'Verified WCBA row', ui.table(
            'One row. A secondary tracker counted 19 names. The other 18 are not here because no club announcement was opened for them. This row is the Shanxi announcement as quoted by Titan Sports on Oct 14, 2026. Counting stats were not in that announcement.',
            ['Player', 'WNBA team', 'WCBA club', 'Status', 'Exit date', 'GP', 'PPG', 'RPG'],
            body_rows,
            'China players',
        )),
        ('exit', 'The Unrivaled exit', (
            '<p>Li Yueru is on the Phantom roster in the Nov 4 Unrivaled release, which this site already published. Titan Sports quoted Shanxi saying she would play part of the first stage and travel around Dec 18. Today is Dec 10, so that trip is still ahead, and it is not marked completed.</p>'
        )),
        ('stars', 'Chinese stars who are not in that WCBA row', (
            f'<p>{ui.cell_link("Han Xu", "han-xu", slugs)} is with Geelong in the WNBL, not in China, at 22.5 points and 8.5 rebounds through Dec 7. Zhang Ziyu does not have a page here, so the name stays plain text. I am not attaching a stat line to her.</p>'
        )),
        ('watch', 'How to follow the games', (
            '<p>I have not confirmed a platform that carries WCBA games for viewers in the US. If that changes, it will be added with a source.</p>'
            '<p><a href="/overseas/">Overseas tracker</a>. <a href="/unrivaled/">Unrivaled</a>. <a href="/national-teams/china/">China national team</a>.</p>'
        )),
    ]
    notes = ui.sources_block([
        ('Titan Sports, quoting Shanxi, Oct 14, 2026', 'https://www.ttplus.cn/publish/app/data/2026/10/14/663246/os_news.html'),
        ('Unrivaled 2027 rosters, Nov 4, 2026', 'https://www.unrivaled.basketball/news/unrivaled-announces-2027-club-rosters-j51bz0hxvcux'),
        ('WNBL feed for Han Xu', 'https://www.wnbl.com.au/stats'),
    ])
    body = intro + ui.layout('', photo, sections, notes)
    return part(
        'WNBA players in China 2026-27: WCBA tracker, clubs and stats | Full Court Buckets',
        'The WNBA player confirmed with a WCBA club this winter, the reported Dec 18 exit, and a plain note that a US stream is not confirmed.',
        '/overseas/china/',
        [('Home', '/'), ('Overseas', '/overseas/'), ('China', '/overseas/china/')],
        body,
        og,
        og_alt,
    )


def team_page(slug: str, meta: dict, rankings: list[dict], exposure: dict, slugs: dict) -> dict:
    row = next(item for item in rankings if ui.page_slug(item) == slug or item['national_team'].casefold() == meta['h1'].split()[0].casefold())
    # page_slug for turkiye works. For others suggested url is clean.
    players = exposure.get(COUNTRY_KEY.get(slug, ''), [])
    player_rows = []
    for player in players:
        name = player['player']
        player_rows.append(
            '<tr>'
            f'<th scope="row">{ui.cell_link(name, "", slugs)}</th>'
            f'<td>{ui.esc(player["team_2026"])}</td>'
            f'<td>{ui.esc(player["gp_2026"])}</td>'
            f'<td>{ui.esc(player["ppg"])}</td>'
            f'<td>{ui.esc(player["country_status"])}</td></tr>'
        )
    player_table = ui.table(
        '2026 WNBA lines from the Full Court Buckets exposure file, checked against FIBA boxes on Dec 1, 2026. This is not a full national-team roster.',
        ['Player', '2026 WNBA team', 'GP', 'PPG', 'Qualifier note in that file'],
        player_rows or ['<tr><td colspan="5">No name on the exposure list.</td></tr>'],
        'WNBA ties',
    ) if players or True else ''
    facts = ui.cards([
        ('FIBA rank', f'{row["fiba_rank"]} ({row["fiba_points"]} pts)'),
        ('2027 path', row['2027_competition_path']),
        ('WNBA names on the exposure list', str(len(players))),
        ('Ranking date', 'Sep 14, 2026'),
    ])
    lead, photo, og, og_alt = lead_pack(slug)
    if not photo and meta.get('photo'):
        photo = ui.figure(meta['photo'], meta.get('photo_alt') or meta['h1'], meta.get('credit') or '')
        og = f'https://fullcourtbuckets.com/images/international/{meta["photo"]}-og.jpg'
        og_alt = meta.get('photo_alt') or meta['h1']
    intro = f'<h1>{ui.esc(meta["h1"])}</h1><p class="lead">{ui.esc(lead)}</p>'
    sections = [
        ('facts', 'Key facts', facts),
        ('players', 'WNBA players on the exposure list', player_table),
        ('angle', meta['angle_title'], f'<p>{meta["angle"]}</p>'),
        ('path', 'Competition path', (
            f'<p>{ui.logo("fiba")}{ui.esc(row["2027_competition_path"])}. The 2027 continental dates on the Full Court Buckets calendar file were checked against FIBA pages on Dec 1. The next Women\'s World Cup is in the same pipeline. Exact 2030 dates are not repeated here.</p>'
            '<p><a href="/overseas/">Overseas tracker</a>. <a href="/national-teams/">All 118 teams</a>.</p>'
        )),
    ]
    notes = ui.sources_block([
        ('FIBA women\'s ranking', 'https://www.fiba.basketball/en/ranking/women'),
        ('Full Court Buckets exposure list', 'https://fullcourtbuckets.com/news/wnba-2027-offseason-fiba-exposure/'),
    ])
    body = intro + ui.layout('', photo, sections, notes)
    return part(meta['title'], meta['description'], f'/national-teams/{slug}/', [
        ('Home', '/'), ('National teams', '/national-teams/'), (meta['h1'].split(' women')[0], f'/national-teams/{slug}/'),
    ], body, og, og_alt)


def index_page(rankings: list[dict], published_slugs: set[str], exposure: dict) -> dict:
    rows = []
    for row in rankings:
        slug = ui.page_slug(row)
        hub, _label = ui.hub_for(row['2027_competition_path'])
        anchor = ui.anchor_for(row)
        if slug in published_slugs:
            link = f'<a href="/national-teams/{ui.esc(slug)}/">{ui.esc(row["national_team"])}</a>'
            page = f'<a href="/national-teams/{ui.esc(slug)}/">Team page</a>'
        else:
            link = f'<a href="/national-teams/{hub}/#{ui.esc(anchor)}">{ui.esc(row["national_team"])}</a>'
            page = f'<a href="/national-teams/{hub}/#{ui.esc(anchor)}">On the {ui.esc(hub.replace("-", " "))} hub</a>'
        rows.append(
            '<tr>'
            f'<td>{ui.esc(row["fiba_rank"])}</td>'
            f'<th scope="row">{link}</th>'
            f'<td>{ui.esc(row["fiba_points"])}</td>'
            f'<td>{ui.esc(row["2027_competition_path"])}</td>'
            f'<td>{ui.esc(row["wnba_players_on_national_team"])}</td>'
            f'<td>{page}</td></tr>'
        )
    counts = sorted(((len(v), k) for k, v in exposure.items()), reverse=True)[:5]
    count_cards = ui.cards([(country, str(n)) for n, country in counts])
    lead, photo, og, og_alt = lead_pack('national-teams')
    intro = (
        '<h1>Women\'s national basketball teams and FIBA rankings</h1>'
        f'<p class="lead">{ui.esc(lead)}</p>'
    )
    sections = [
        ('ranking', 'FIBA ranking', ui.table(
            'All 118 teams. FIBA\'s public table matched this order at the top on Dec 10, 2026. The file date is Sep 14, 2026. A name links to its own page only when that page cleared the bar. Everyone else links to a section on a regional hub.',
            ['Rank', 'Team', 'Points', '2027 competition', 'WNBA count in the source file', 'Page'],
            rows,
            'FIBA ranking',
        )),
        ('most', 'Teams with the most WNBA players on the exposure list', count_cards + '<p>Those counts are the Full Court Buckets exposure file, not a full federation roster. Kennedy Burke is left out of the Türkiye count on that card because her national-team tie was not confirmed.</p>'),
        ('hubs', 'Regional hubs', (
            '<ul>'
            '<li><a href="/national-teams/eurobasket/">EuroBasket</a></li>'
            '<li><a href="/national-teams/americup/">AmeriCup</a></li>'
            '<li><a href="/national-teams/asia-cup/">Asia Cup and Oceania</a></li>'
            '<li><a href="/national-teams/afrobasket/">AfroBasket</a></li>'
            '</ul>'
            '<p><a href="/overseas/">WNBA players overseas</a></p>'
        )),
    ]
    notes = ui.sources_block([
        ('FIBA women\'s ranking', 'https://www.fiba.basketball/en/ranking/women'),
    ])
    body = intro + ui.layout('', photo, sections, notes)
    return part(
        'FIBA women\'s basketball rankings and national teams | Full Court Buckets',
        'All 118 FIBA-ranked women\'s national teams, with ranking, 2027 path, and a page only where the team has enough of its own facts.',
        '/national-teams/',
        [('Home', '/'), ('National teams', '/national-teams/')],
        body,
        og,
        og_alt,
    )


def regional_page(hub: str, title_name: str, rankings: list[dict], published_slugs: set[str]) -> dict:
    rows = []
    featured = []
    for row in rankings:
        row_hub, _label = ui.hub_for(row['2027_competition_path'])
        if row_hub != hub:
            continue
        slug = ui.page_slug(row)
        anchor = ui.anchor_for(row)
        if slug in published_slugs:
            name = f'<a href="/national-teams/{ui.esc(slug)}/">{ui.esc(row["national_team"])}</a>'
        else:
            name = ui.esc(row['national_team'])
        rows.append(
            f'<tr id="{ui.esc(anchor)}"><td>{ui.esc(row["fiba_rank"])}</td><th scope="row">{name}</th>'
            f'<td>{ui.esc(row["fiba_points"])}</td><td>{ui.esc(row["2027_competition_path"])}</td></tr>'
        )
        if slug in FOLDED:
            featured.append(f'<h3 id="{ui.esc(anchor)}-note">{ui.esc(row["national_team"])}</h3><p>{FOLDED[slug]}</p>')
    lead, photo, og, og_alt = lead_pack(hub)
    intro = (
        f'<h1>{ui.esc(title_name)} teams in the FIBA women\'s ranking</h1>'
        f'<p class="lead">{ui.esc(lead)}</p>'
    )
    sections = [
        ('table', 'Teams on this path', ui.table(
            'Rank and points from the FIBA list dated Sep 14, 2026. A linked name has its own page. The others stayed here because they did not clear three distinct, sourced elements.',
            ['Rank', 'Team', 'Points', '2027 path'],
            rows,
            title_name,
        )),
        ('notes', 'Teams held off a standalone page', ''.join(featured) or '<p>Every team on this path that qualified for its own page is linked in the table.</p>'),
        ('related', 'Related', '<p><a href="/national-teams/">Full ranking</a>. <a href="/overseas/">Overseas tracker</a>.</p>'),
    ]
    notes = ui.sources_block([
        ('FIBA women\'s ranking', 'https://www.fiba.basketball/en/ranking/women'),
        ('France 104-57 Great Britain, FIBA game page', 'https://www.fiba.basketball/en/events/fiba-womens-eurobasket-2027-qualifiers/games/129147-GBR-FRA'),
    ])
    body = intro + ui.layout('', photo, sections, notes)
    route = f'/national-teams/{hub}/'
    return part(
        f'{title_name} women\'s basketball teams in the FIBA ranking | Full Court Buckets',
        f'Every FIBA-ranked women\'s team on the {title_name} path, with rank, points, and a longer note only where there is a sourced fact.',
        route,
        [('Home', '/'), ('National teams', '/national-teams/'), (title_name, route)],
        body,
        og,
        og_alt,
    )


def build(root: Path = ROOT) -> list[str]:
    import site_nav
    guard(PUBLISHED)
    menu = site_nav.build_menu(root)
    # The new hubs are not in the menu yet. Build pages anyway.
    slugs = ui.load_slugs(root)
    rankings = ui.load_rankings(root)
    if len(rankings) != 118:
        raise RuntimeError(f'Expected 118 teams, found {len(rankings)}')
    rows = all_rows(root, slugs)
    if len(rows) < 15:
        raise RuntimeError('Placement rows dropped under the shrink guard')
    write_placements(root, rows)
    write_player_json(root, rows)
    exposure = exposure_by_country(root)
    parts = [
        overseas_page(rows, slugs),
        turkey_page(rows, slugs),
        euroleague_page(rows, slugs),
        china_page(rows, slugs),
        index_page(rankings, set(PUBLISHED), exposure),
    ]
    for slug, meta in PUBLISHED.items():
        parts.append(team_page(slug, meta, rankings, exposure, slugs))
    for hub, label in (
        ('eurobasket', 'EuroBasket'),
        ('americup', 'AmeriCup'),
        ('asia-cup', 'Asia Cup'),
        ('afrobasket', 'AfroBasket'),
    ):
        parts.append(regional_page(hub, label, rankings, set(PUBLISHED)))
    routes = []
    for item in parts:
        ui.write_page(root, item, menu)
        routes.append(item['route'])
    return routes


if __name__ == '__main__':
    done = build(ROOT)
    print('\n'.join(done))
