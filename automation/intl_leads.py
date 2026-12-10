#!/usr/bin/env python3
"""Pick the opening line for each international page.

The lead is a positive standout: a trophy, a record, a streak, a big game, a
breakout, or a signing. It is not a slump, a low line, or an injury. The hero
photo is the person or team that sentence names. A newer fact replaces the
lead only when it is at least as striking, and only when it names someone we
can picture. The daily job reads data/international/lead-facts.json.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS_PATH = ROOT / 'data' / 'international' / 'lead-facts.json'
ACTIVE_PATH = ROOT / 'data' / 'international' / 'active-leads.json'

# interest is 0-100. date is YYYY-MM-DD. Higher interest wins. The date
# breaks a tie, so a same-strength fact that is newer takes the lead.
DEFAULTS = {
    'overseas': [
        {
            'id': 'betts-cup-2026-12-10',
            'date': '2026-12-10',
            'interest': 97,
            'text': 'Lauren Betts is averaging 13.2 points and shooting 72.5% for Fenerbahçe, which just won the Presidential Cup, beating Galatasaray 76-72 on Dec 9.',
            'photo': 'lauren-betts-euroleague',
            'alt': 'Lauren Betts in a Fenerbahçe jersey during a EuroLeague Women game',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Lauren_Betts_51_Fenerbah%C3%A7e_WB_EuroLeague_Women_20261103_(5).JPG" target="_blank" rel="noopener">File:Lauren Betts 51 Fenerbahçe WB EuroLeague Women 20261103 (5).JPG</a>, <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons. Cropped for the page.',
        },
        {
            'id': 'betts-elw-2026-12-10',
            'date': '2026-12-10',
            'interest': 88,
            'text': 'Lauren Betts is averaging 13.2 points and shooting 72.5% in six EuroLeague Women games for Fenerbahçe, against 6.4 points as a WNBA rookie.',
            'photo': 'lauren-betts-euroleague',
            'alt': 'Lauren Betts in a Fenerbahçe jersey during a EuroLeague Women game',
            'credit': 'Photo: Zafer, CC BY-SA 4.0, via Wikimedia Commons.',
        },
    ],
    'turkey': [
        {
            'id': 'betts-turkey-2026-12-10',
            'date': '2026-12-10',
            'interest': 97,
            'text': 'Lauren Betts is shooting 72.5% and averaging 13.2 points for Fenerbahçe, the club that beat Galatasaray 76-72 to win the Presidential Cup on Dec 9.',
            'photo': 'lauren-betts-tkbl',
            'alt': 'Lauren Betts in a Fenerbahçe jersey during a Turkish league game',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Lauren_Betts_51_Fenerbah%C3%A7e_WB_TKBSL_20261010_(2).JPG" target="_blank" rel="noopener">File:Lauren Betts 51 Fenerbahçe WB TKBSL 20261010 (2).JPG</a>, <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'euroleague-women': [
        {
            'id': 'betts-elw-2026-12-10',
            'date': '2026-12-10',
            'interest': 94,
            'text': 'Lauren Betts is at 13.2 points, 7.7 rebounds and 72.5% shooting in six EuroLeague Women games, and Fenerbahçe is 5-1 going into the second round on Dec 16.',
            'photo': 'lauren-betts-euroleague',
            'alt': 'Lauren Betts in a Fenerbahçe jersey during a EuroLeague Women game',
            'credit': 'Photo: Zafer, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
        {
            'id': 'groups-2026-12-02',
            'date': '2026-12-02',
            'interest': 70,
            'text': 'FIBA set the second-round groups on Dec 2, with Zaragoza still unbeaten at 6-0 and Fenerbahçe and USK Praha both 5-1.',
        },
    ],
    'national-teams': [
        {
            'id': 'france-pool-2026-12-01',
            'date': '2026-12-01',
            'interest': 90,
            'text': 'France took silver at the 2026 World Cup and has 11 WNBA players on the exposure list, more than any other country in that file.',
            'photo': 'carla-leite-france',
            'alt': 'Carla Leite in a France jersey at the 2026 World Cup',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Carla_Leite_0_France_20260905_(2).JPG" target="_blank" rel="noopener">File:Carla Leite 0 France 20260905 (2).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'eurobasket': [
        {
            'id': 'france-gb-2026-11-11',
            'date': '2026-11-11',
            'interest': 93,
            'text': 'France opened EuroBasket qualifying with a 104-57 win, then a 100-49 win three nights later.',
            'photo': 'carla-leite-france',
            'alt': 'Carla Leite in a France jersey at the 2026 World Cup',
            'credit': 'Photo: Zafer, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'americup': [
        {
            'id': 'canada-pool-2026-12-01',
            'date': '2026-12-01',
            'interest': 80,
            'text': 'Canada is qualified for AmeriCup 2027 in San Salvador.',
            'photo': 'americup-logo',
            'alt': "FIBA Women's AmeriCup logo",
            'credit': 'Logo: FIBA. <a href="https://commons.wikimedia.org/wiki/File:FIBA_Women%27s_AmeriCup_logo.svg" target="_blank" rel="noopener">File:FIBA Women\'s AmeriCup logo.svg</a>, public domain, via Wikimedia Commons.',
            'logo': True,
        },
    ],
    'asia-cup': [
        {
            'id': 'han-xu-wnbl-2026-12-07',
            'date': '2026-12-07',
            'interest': 86,
            'text': 'Han Xu took home a World Cup player-of-the-game trophy in a China jersey, and she is averaging 22.5 points and 8.5 rebounds for Geelong.',
            'photo': 'han-xu-china',
            'alt': 'Han Xu smiling in a China jersey, holding a World Cup player-of-the-game trophy',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Han_Xu_(basketball)_15_China_20260906_(3).JPG" target="_blank" rel="noopener">File:Han Xu (basketball) 15 China 20260906 (3).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'afrobasket': [
        {
            'id': 'okot-wnbl-2026-12-07',
            'date': '2026-12-07',
            'interest': 85,
            'text': 'Nigeria is No. 8 in the world, the highest-ranked team in Africa, and is qualified for AfroBasket 2027.',
        },
    ],
    'usa': [
        {
            'id': 'betts-elw-2026-12-10',
            'date': '2026-12-10',
            'interest': 92,
            'text': 'Lauren Betts is averaging 13.2 points on 72.5% shooting for Fenerbahçe this winter, more than double her 6.4 points a game as a Mystics rookie.',
            'photo': 'lauren-betts-euroleague',
            'alt': 'Lauren Betts in a Fenerbahçe jersey during a EuroLeague Women game',
            'credit': 'Photo: Zafer, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'france': [
        {
            'id': 'france-gb-2026-11-11',
            'date': '2026-11-11',
            'interest': 95,
            'text': 'France opened EuroBasket qualifying with a 104-57 win and a 100-49 win, the World Cup silver medalist starting with two blowouts.',
            'photo': 'carla-leite-france',
            'alt': 'Carla Leite in a France jersey at the 2026 World Cup',
            'credit': 'Photo: Zafer, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'spain': [
        {
            'id': 'spain-group-2026-12-01',
            'date': '2026-12-01',
            'interest': 82,
            'text': 'Awa Fam was the No. 3 pick in the 2026 WNBA draft, and Spain is 3-0 and first in its EuroBasket qualifier group.',
            'photo': 'awa-fam-spain',
            'alt': 'Awa Fam in a Spain jersey at the 2026 World Cup',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Awa_Fam_Thiam_11_Spain_20260905_(3).JPG" target="_blank" rel="noopener">File:Awa Fam Thiam 11 Spain 20260905 (3).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'germany': [
        {
            'id': 'germany-jump-2026-09-14',
            'date': '2026-09-14',
            'interest': 84,
            'text': 'Germany jumped seven places to No. 4 in the world. Leonie Fiebich started all 21 of her WNBA games.',
            'photo': 'leonie-fiebich-germany',
            'alt': 'Leonie Fiebich in a Germany jersey at the 2026 World Cup',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Leonie_Fiebich_13_Germany_20260905_(3).JPG" target="_blank" rel="noopener">File:Leonie Fiebich 13 Germany 20260905 (3).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'australia': [
        {
            'id': 'melbourne-wnbl-2026-12-07',
            'date': '2026-12-07',
            'interest': 83,
            'text': 'Jade Melbourne is averaging 17.3 points and 7.5 assists for Bendigo in the WNBL.',
            'photo': 'jade-melbourne-australia',
            'alt': 'Jade Melbourne in a green Australia jersey, number 2, at the 2026 World Cup',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Jade_Melbourne_2_Australia_20260906_(2).JPG" target="_blank" rel="noopener">File:Jade Melbourne 2 Australia 20260906 (2).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'belgium': [
        {
            'id': 'cup-2026-12-09',
            'date': '2026-12-09',
            'interest': 94,
            'text': 'Emma Meesseman scored 18 and was named MVP as Fenerbahçe won the Presidential Cup, 76-72 over Galatasaray, on Dec 9.',
            'photo': 'emma-meesseman-fenerbahce',
            'alt': 'Emma Meesseman in a Fenerbahçe jersey, holding a basketball',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Emma_Meesseman_11_Fenerbah%C3%A7e_WB_TKBSL_20260926_(5).JPG" target="_blank" rel="noopener">File:Emma Meesseman 11 Fenerbahçe WB TKBSL 20260926 (5).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'china': [
        {
            'id': 'han-vs-li-2026-12-07',
            'date': '2026-12-07',
            'interest': 88,
            'text': 'Han Xu took home a World Cup player-of-the-game trophy in a China jersey, and she is averaging 22.5 points and 8.5 rebounds for Geelong.',
            'photo': 'han-xu-china',
            'alt': 'Han Xu smiling in a China jersey, holding a World Cup player-of-the-game trophy',
            'credit': 'Photo: Zafer, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'italy': [
        {
            'id': 'italy-group-2026-12-01',
            'date': '2026-12-01',
            'interest': 80,
            'text': 'Italy is 3-0 and first in its EuroBasket qualifier group.',
            'photo': 'italy-fip',
            'alt': "Italy women's national basketball team logo",
            'credit': 'Logo: Federazione Italiana Pallacanestro (FIP). <a href="https://commons.wikimedia.org/wiki/File:Logo_FIP_bianco.svg" target="_blank" rel="noopener">File:Logo FIP bianco.svg</a>, public domain, via Wikimedia Commons.',
            'logo': True,
        },
    ],
    'serbia': [
        {
            'id': 'serbia-group-2026-12-01',
            'date': '2026-12-01',
            'interest': 78,
            'text': 'Serbia is 3-0 in EuroBasket qualifying, and Angela Dugalić is playing EuroLeague Women for Crvena zvezda.',
            'photo': 'angela-dugalic-zvezda',
            'alt': 'Angela Dugalić in a red Crvena zvezda jersey during a EuroLeague Women game',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Angela_Dugali%C4%87_32_%C5%BDKK_Crvena_zvezda_EuroLeague_Women_20261029_(1).JPG" target="_blank" rel="noopener">File:Angela Dugalić 32 ŽKK Crvena zvezda EuroLeague Women 20261029 (1).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'hungary': [
        {
            'id': 'juhasz-cup-2026-12-09',
            'date': '2026-12-09',
            'interest': 90,
            'text': 'Dorka Juhász had 13 points, 9 rebounds and 5 assists for Galatasaray in the Dec 9 Presidential Cup, and Hungary is 3-0 in EuroBasket qualifying.',
            'photo': 'dorka-juhasz-lynx',
            'alt': 'Dorka Juhász smiling in a Minnesota Lynx jersey',
            'credit': 'Photo: John Mac (John McClellan), <a href="https://commons.wikimedia.org/wiki/File:Dorka_Juh%C3%A1sz_(53063062868).jpg" target="_blank" rel="noopener">File:Dorka Juhász (53063062868).jpg</a>, <a href="https://creativecommons.org/licenses/by-sa/2.0/" target="_blank" rel="noopener">CC BY-SA 2.0</a>, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'turkiye': [
        {
            'id': 'uzun-cup-2026-12-09',
            'date': '2026-12-09',
            'interest': 91,
            'text': 'Sevgi Uzun had 14 points and 10 assists for Galatasaray in the Dec 9 Presidential Cup.',
            'photo': 'sevgi-uzun-galatasaray',
            'alt': 'Sevgi Uzun in a Galatasaray jersey',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Sevgi_Uzun_10_Galatasaray_WB_TKBSL_20261025_(4).JPG" target="_blank" rel="noopener">File:Sevgi Uzun 10 Galatasaray WB TKBSL 20261025 (4).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'czechia': [
        {
            'id': 'usk-2026-12-10',
            'date': '2026-12-10',
            'interest': 87,
            'text': 'Aminata Gueye is with USK Praha, which is 5-1 and tied for first in EuroLeague Women Group F.',
            'photo': 'aminata-gueye-france',
            'alt': 'Aminata Gueye in a France jersey, number 31, at the 2026 World Cup',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Aminata_Gueye_31_France_20260905_(2).JPG" target="_blank" rel="noopener">File:Aminata Gueye 31 France 20260905 (2).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'slovenia': [
        {
            'id': 'shepard-2026-12-01',
            'date': '2026-12-01',
            'interest': 81,
            'text': 'Slovenia is 2-1 and still in a EuroBasket qualifying spot.',
            'photo': 'slovenia-kzs',
            'alt': "Slovenia women's national basketball team logo",
            'credit': 'Logo: Košarkarska zveza Slovenije (KZS), from <a href="https://www.kzs.si/" target="_blank" rel="noopener">kzs.si</a>.',
            'logo': True,
        },
    ],
    'netherlands': [
        {
            'id': 'ned-group-2026-12-01',
            'date': '2026-12-01',
            'interest': 76,
            'text': 'Emese Hof is at Galatasaray this winter, and the Netherlands is 2-1 in EuroBasket qualifying.',
            'photo': 'emese-hof-galatasaray',
            'alt': 'Emese Hof in a Galatasaray jersey',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Emese_Hof_21_Galatasaray_WB_TKBSL_20261025_(2).JPG" target="_blank" rel="noopener">File:Emese Hof 21 Galatasaray WB TKBSL 20261025 (2).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'finland': [
        {
            'id': 'kuier-2026-12-10',
            'date': '2026-12-10',
            'interest': 92,
            'text': 'Awak Kuier is averaging 18.5 points in EuroBasket qualifiers and 15.0 points in EuroLeague Women for Galatasaray.',
            'photo': 'awak-kuier-galatasaray',
            'alt': 'Awak Kuier in a Galatasaray jersey, number 34',
            'credit': 'Photo: Zafer, <a href="https://commons.wikimedia.org/wiki/File:Awak_Kuier_34_Galatasaray_WB_TKBSL_20261025_(2).JPG" target="_blank" rel="noopener">File:Awak Kuier 34 Galatasaray WB TKBSL 20261025 (2).JPG</a>, CC BY-SA 4.0, via Wikimedia Commons. Cropped for the page.',
        },
    ],
    'kenya': [
        {
            'id': 'okot-wnbl-2026-12-07',
            'date': '2026-12-07',
            'interest': 89,
            'text': 'Kenya is qualified for AfroBasket 2027.',
            'photo': 'kenya-kbf',
            'alt': "Kenya women's national basketball team logo",
            'credit': 'Logo: Kenya Basketball Federation (KBF). The mark is <a href="https://en.wikipedia.org/wiki/File:Kenya_Basketball_Federation.jpg" target="_blank" rel="noopener">File:Kenya Basketball Federation.jpg</a> on English Wikipedia, which credits the FIBA national federation profile.',
            'logo': True,
        },
    ],
    'lauren-betts-story': [
        {
            'id': 'betts-elw-2026-12-10',
            'date': '2026-12-10',
            'interest': 95,
            'text': 'Lauren Betts is averaging 13.2 points and shooting 72.5% for Fenerbahçe in EuroLeague Women, more than double her 6.4 points a game as a WNBA rookie. She also scored 6 in the Dec 9 Cup final.',
        },
    ],
}


def pick(facts: list[dict]) -> dict:
    """Most striking fact. A newer fact wins only when it is at least as striking."""
    if not facts:
        raise ValueError('no lead facts')
    return max(facts, key=lambda fact: (int(fact['interest']), str(fact['date'])))


def load(root: Path = ROOT) -> dict:
    path = root / 'data' / 'international' / 'lead-facts.json'
    if path.is_file():
        return json.loads(path.read_text(encoding='utf-8'))
    return DEFAULTS


def save_defaults(root: Path = ROOT) -> None:
    path = root / 'data' / 'international' / 'lead-facts.json'
    if path.is_file():
        return
    path.write_text(json.dumps(DEFAULTS, indent=2) + '\n', encoding='utf-8')


def refresh(root: Path = ROOT) -> dict:
    """Write the winning lead for each page. Returns the active map."""
    save_defaults(root)
    facts = load(root)
    active = {}
    for page, items in facts.items():
        winner = pick(items)
        active[page] = {
            'id': winner['id'],
            'date': winner['date'],
            'interest': winner['interest'],
            'text': winner['text'],
            'photo': winner.get('photo') or '',
            'alt': winner.get('alt') or '',
            'credit': winner.get('credit') or '',
            'logo': bool(winner.get('logo')),
        }
    path = root / 'data' / 'international' / 'active-leads.json'
    previous = {}
    if path.is_file():
        previous = json.loads(path.read_text(encoding='utf-8'))
    if previous != active:
        path.write_text(json.dumps(active, indent=2) + '\n', encoding='utf-8')
        changed = [page for page in active if previous.get(page, {}).get('id') != active[page]['id']]
        if changed:
            print('Lead line changed:', ', '.join(changed))
    return active


def opening(page: str, root: Path = ROOT) -> dict:
    active = refresh(root)
    if page not in active:
        raise KeyError(page)
    return active[page]


def text(page: str, root: Path = ROOT) -> str:
    return opening(page, root)['text']
