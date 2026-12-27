"""WNBL hub, crossover sections, and curated player pages."""
from __future__ import annotations

import html as htmlmod
import json
import re
import unittest
from pathlib import Path

import wnbl_data as data
import wnbl_pages as pages

ROOT = Path(__file__).resolve().parents[1]
FIFTEEN = data.FIFTEEN


class WnblDataTests(unittest.TestCase):
    def test_height_and_dates_use_the_feed_numbers(self):
        self.assertEqual(data.height_label(190), '190 cm (6 ft 3 in)')
        self.assertEqual(data.height_label(211), '211 cm (6 ft 11 in)')
        self.assertEqual(data.long_date('1992-09-17'), 'September 17, 1992')
        self.assertEqual(data.country_name('DEU'), 'Germany')
        self.assertIsNone(data.country_name('ZZZ'))

    def test_half_up_rounding_for_x5_averages(self):
        # Python round() is half-to-even: 6.25 -> 6.2 and 16.25 -> 16.2.
        self.assertEqual(data.one(6.25), 6.3)
        self.assertEqual(data.one(16.25), 16.3)
        self.assertEqual(data.one(31.75), 31.8)
        self.assertEqual(data.average_from_total(50, 8), 6.3)
        self.assertEqual(data.average_from_total(65, 4), 16.3)
        self.assertEqual(data.pct_from_counts(61, 80), 76.3)
        self.assertEqual(data.rate_pct(0.7625), 76.3)

    def test_rank_puts_the_high_value_first(self):
        ranks = data.rank_map([('a', 10), ('b', 30), ('c', 10)])
        self.assertEqual(ranks['b']['rank'], 1)
        self.assertEqual(ranks['a']['rank'], 2)
        self.assertEqual(ranks['a']['percentile'], ranks['c']['percentile'])
        self.assertGreater(ranks['b']['percentile'], ranks['a']['percentile'])

    def test_split_wnba_season_is_weighted_by_games(self):
        root = ROOT
        line = data.wnba_line(root, 'maddy-westbeld')
        self.assertIsNotNone(line)
        self.assertEqual(line['g'], 10)
        self.assertEqual(len(line['teams']), 2)
        self.assertEqual(line['ppg'], 2.6)
        key = data.wnba_line(root, 'teonni-key')
        # 2.15 times 39 recovers 84 points. Half up is 2.2, not Python round()'s 2.1.
        self.assertEqual(key['g'], 39)
        self.assertEqual(key['ppg'], 2.2)

    def test_curated_file_is_not_a_stats_payload(self):
        curated = json.loads((ROOT / 'data/wnbl/players-curated.json').read_text(encoding='utf-8'))
        stats = json.loads((ROOT / 'data/wnbl/players.json').read_text(encoding='utf-8'))
        self.assertNotIn('ppg', json.dumps(curated['players']['haley-peters']))
        self.assertEqual(len(curated['players']), 95)
        self.assertEqual(data.jersey_text(4.0), '4')
        self.assertEqual(data.jersey_text('4.0'), '4')
        self.assertEqual(data.jersey_text('12'), '12')
        self.assertEqual(len(stats['players']), 118)
        self.assertNotIn('\u2014', json.dumps(curated))
        self.assertNotIn('&mdash;', json.dumps(curated).lower())
        batch_two = (
            'alexandra-sharp', 'lauren-jensen', 'lilly-rotunno', 'manuela-puoch',
            'agnes-emma-nnopu', 'wang-siyu', 'maya-dodson', 'casey-samuels',
            'haylee-andrews', 'indiah-bowyer', 'sharne-robati', 'dakota-crichton',
            'jessica-mcdowell-white', 'yang-shuyu', 'lucy-cochrane',
            'mackenzie-clinch-hoycard', 'nicole-munger', 'katie-deeble',
            'lara-edmanson', 'stephanie-gorman', 'kelly-wilson', 'ella-tofaeono',
            'abbey-wehrung', 'elissa-brett', 'chloe-hodges',
        )
        for slug in batch_two:
            overview = curated['players'][slug]['overview']
            self.assertGreater(len(overview), 80, slug)
            self.assertIn('official WNBL player record', overview, slug)
        batch_three = (
            'bec-cole', 'unique-thompson', 'mia-jacobs', 'charlotte-whittaker',
            'isabel-palmer', 'carley-ernst', 'samantha-ashby', 'sara-rose-smith',
            'darcy-rees', 'kiara-waite', 'gemma-potter', 'shyla-heal',
            'charlise-dunn', 'kelsey-rees', 'marianela-fakalata', 'georgia-booth',
            'isabella-brancatisano', 'teige-morrell', 'isabelle-morgan',
            'wanglai-zhang', 'olivia-olechnowicz', 'chloe-forster',
            'chloe-broomhall', 'isobelle-wightman', 'bree-stephens',
        )
        questions = []
        for slug in batch_three:
            entry = curated['players'][slug]
            overview = entry['overview']
            self.assertGreater(len(overview), 80, slug)
            self.assertIn('official WNBL player record', overview, slug)
            self.assertGreater(len(entry.get('bio') or ''), 80, slug)
            self.assertGreaterEqual(len(entry.get('highlights') or []), 3, slug)
            self.assertGreaterEqual(len(entry.get('faqs') or []), 3, slug)
            self.assertTrue(entry.get('sources'), slug)
            for item in entry['faqs']:
                questions.append(item['question'])
                self.assertNotIn('\u2014', item['question'] + item['answer'], slug)
            self.assertNotIn('\u2014', entry['bio'], slug)
        self.assertEqual(len(questions), len(set(questions)))
        batch_four = (
            'aspen-crase', 'coco-hodges', 'abbey-jones', 'sienna-lehmann',
            'mia-harvey', 'millie-mccarthy', 'reece-anticevic', 'brooke-malone',
            'kyana-weir', 'macey-boyle', 'holly-griffiths', 'zoey-miller',
            'ava-mcdonald', 'taylor-mole', 'mikaela-ruef', 'georgia-taylor',
            'cheyenne-bobongie', 'antoniette-emma-nnopu', 'catelyn-van-es',
            'caitlyn-jones',
        )
        self.assertEqual(curated['selection']['batches'][-1]['id'], 4)
        self.assertEqual(curated['selection']['batches'][-1]['count'], 20)
        questions_four = []
        for slug in batch_four:
            entry = curated['players'][slug]
            overview = entry['overview']
            self.assertGreater(len(overview), 80, slug)
            self.assertIn('official WNBL player record', overview, slug)
            self.assertGreater(len(entry.get('bio') or ''), 80, slug)
            self.assertGreaterEqual(len(entry.get('highlights') or []), 3, slug)
            self.assertGreaterEqual(len(entry.get('faqs') or []), 3, slug)
            self.assertTrue(entry.get('sources'), slug)
            for item in entry['faqs']:
                questions_four.append(item['question'])
                self.assertNotIn(item['question'], questions, slug)
                self.assertNotIn('\u2014', item['question'] + item['answer'], slug)
            self.assertNotIn('\u2014', entry['bio'], slug)
            self.assertNotIn('\u2014', overview, slug)
        self.assertEqual(len(questions_four), len(set(questions_four)))
        self.assertEqual(len(batch_four), 20)

    def test_refresh_does_not_rewrite_curated_copy(self):
        path = ROOT / 'data/wnbl/players-curated.json'
        before = path.read_text(encoding='utf-8')
        data.write_json(ROOT / 'data/wnbl/meta.json', data.read_json(ROOT / 'data/wnbl/meta.json', {}))
        self.assertEqual(path.read_text(encoding='utf-8'), before)


class WnblPageTests(unittest.TestCase):
    def test_hub_tracker_leaders_rosters_and_watch(self):
        html = (ROOT / 'wnbl/index.html').read_text(encoding='utf-8')
        self.assertEqual(len(re.findall(r'<h1[\s>]', html)), 1)
        self.assertIn('2026-27 WNBL stats and rosters', html)
        self.assertIn('id="tracker"', html)
        self.assertIn('id="leaders"', html)
        self.assertIn('id="rosters"', html)
        self.assertIn('id="watch"', html)
        self.assertIn('FIBA YouTube channel', html)
        self.assertIn('9Now', html)
        self.assertIn('Disney+', html)
        self.assertNotIn('espn.com', html.lower())
        self.assertNotIn('balldontlie', html.lower())
        self.assertNotIn('\u2014', html)
        for team in data.TEAMS:
            self.assertIn(team, html)
        for slug in FIFTEEN:
            self.assertIn(f'href="/wnba/{slug}/"', html)
            self.assertFalse((ROOT / 'wnbl/players' / slug / 'index.html').exists(), slug)
        self.assertIn('family=Barlow:', html)
        self.assertIn('href="/assets/site-nav.css"', html)
        self.assertLess(html.index('class="breadcrumbs"'), html.index('<h1'))

    def test_fifteen_wnba_pages_keep_their_own_section(self):
        for slug in FIFTEEN:
            html = (ROOT / 'wnba' / slug / 'index.html').read_text(encoding='utf-8')
            self.assertEqual(html.count('id="wnbl-season"'), 1, slug)
            self.assertIn('Side by side with 2026 WNBA', html, slug)
            self.assertIn('href="/wnbl/"', html, slug)
            self.assertIn('id="stats"', html, slug)
            self.assertEqual(len(re.findall(r'<h1[\s>]', html)), 1, slug)
            self.assertNotIn('\u2014', html[html.index('<!--wnbl-season-->'):html.index('<!--/wnbl-season-->')])

    def test_curated_player_pages(self):
        curated = json.loads((ROOT / 'data/wnbl/players-curated.json').read_text(encoding='utf-8'))
        sitemap = (ROOT / 'pages-sitemap.xml').read_text(encoding='utf-8')
        html_map = (ROOT / 'sitemap/index.html').read_text(encoding='utf-8')
        hub = (ROOT / 'wnbl/index.html').read_text(encoding='utf-8')
        directory = (ROOT / 'wnbl/players/index.html').read_text(encoding='utf-8')
        stats = json.loads((ROOT / 'data/wnbl/players.json').read_text(encoding='utf-8'))
        by_slug = {player['slug']: player for player in stats['players']}
        self.assertIn('https://fullcourtbuckets.com/wnbl/</loc>', sitemap)
        self.assertIn('every non-WNBA player in this season, outside the 15 WNBA crossovers', hub)
        self.assertIn('Every non-WNBA player on the season line has a page', directory)
        self.assertEqual(len(curated['players']), 95)
        for slug, entry in curated['players'].items():
            page = ROOT / 'wnbl/players' / slug / 'index.html'
            html = page.read_text(encoding='utf-8')
            self.assertIn(htmlmod.escape(entry['overview'], quote=True), html, slug)
            if entry.get('bio'):
                self.assertIn('id="career"', html, slug)
                self.assertIn('id="highlights"', html, slug)
                self.assertIn('id="faq"', html, slug)
                self.assertIn(htmlmod.escape(entry['bio'], quote=True), html, slug)
                self.assertIn('FAQPage', html, slug)
                player = by_slug[slug]
                self.assertIn(
                    f"The official 2026-27 WNBL feed lists {player['g']} games and {player['gs']} starts",
                    html,
                    slug,
                )
                self.assertIn(f"{data.num(player.get('ppg'))} points", html, slug)
            else:
                self.assertNotIn('id="career"', html, slug)
            self.assertIn('Official player record', html, slug)
            self.assertIn('Where this line ranks', html, slug)
            self.assertIn('class="wnbl-photo"', html, slug)
            self.assertIn('"@type": "Person"', html, slug)
            self.assertIn('Home', html)
            main_at = html.index('<main')
            h1_at = html.index('<h1>')
            self.assertLess(html.index('class="breadcrumbs"'), h1_at, slug)
            self.assertLess(h1_at, html.index('id="stats"'), slug)
            self.assertLess(h1_at - main_at, 1200, slug)
            self.assertEqual(len(re.findall(r'<h1[\s>]', html)), 1, slug)
            title = re.search(r'<title>(.*?)</title>', html).group(1)
            self.assertTrue(50 <= len(htmlmod.unescape(title)) <= 60, f'{slug} title {len(title)} {title}')
            desc = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
            self.assertTrue(140 <= len(htmlmod.unescape(desc)) <= 155, f'{slug} desc {len(desc)}')
            self.assertNotIn('\u2014', html)
            self.assertNotIn('&mdash;', html.lower())
            self.assertNotIn('balldontlie', html.lower())
            self.assertNotIn('espn.com', html.lower())
            loc = f'https://fullcourtbuckets.com/wnbl/players/{slug}/'
            self.assertIn(loc, sitemap)
            self.assertIn(f'href="/wnbl/players/{slug}/"', html_map)
            self.assertIn(f'href="/wnbl/players/{slug}/"', hub)
            self.assertIn(f'href="/wnbl/players/{slug}/"', directory)
            photo = re.search(r'src="(/images/wnbl/players/[^"]+)"', html)
            self.assertTrue(photo and (ROOT / photo.group(1).lstrip('/')).is_file(), slug)
            alt = re.search(r'class="wnbl-photo"[^>]*alt="([^"]*)"', html)
            self.assertTrue(alt and alt.group(1).strip(), slug)


if __name__ == '__main__':
    unittest.main()
