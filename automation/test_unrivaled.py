"""Unrivaled Season 3 pages: house rules and data checks.

- Every game reads "TV: X. Streaming: Y." and a TV channel needs an official source.
- No em dashes, no ticket affiliate links, no betting content.
- Caitlin Clark leads /unrivaled/who-is-not-playing/.
- Every player is linked to a real /wnba/<slug>/ page on first mention.
- The committed pages and downloads match what the generator writes today.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_nav  # noqa: E402
import unrivaled_pages as up  # noqa: E402

ROOT = up.ROOT
PAGES = ('unrivaled/index.html', 'unrivaled/schedule/index.html', 'unrivaled/who-is-not-playing/index.html')


def main_html(text: str) -> str:
    """The page body only. The shared menu and ticker are tested elsewhere."""
    start = text.index('<main')
    return text[start:text.index('</main>', start)]


def visible(text: str) -> str:
    text = re.sub(r'<script\b.*?</script>', ' ', text, flags=re.S)
    text = re.sub(r'<style\b.*?</style>', ' ', text, flags=re.S)
    return text


class UnrivaledDataTests(unittest.TestCase):
    def setUp(self):
        self.schedule = up.load_schedule()
        self.absences = up.load_absences()
        self.roster = up.load_roster()

    def test_56_games_14_per_club(self):
        games = self.schedule['games']
        self.assertEqual(len(games), 56)
        count = Counter()
        for g in games:
            count[g['club_a']] += 1
            count[g['club_b']] += 1
        self.assertEqual(set(count), set(up.CLUB_ORDER))
        self.assertEqual(set(count.values()), {14})

    def test_schedule_matches_the_roster_story_csv(self):
        path = ROOT / 'news' / 'unrivaled-season-3-rosters' / 'data' / 'unrivaled-season-3-schedule.csv'
        with path.open(encoding='utf-8') as handle:
            old = list(csv.DictReader(handle))
        self.assertEqual(len(old), len(self.schedule['games']))
        for row, game in zip(old, self.schedule['games']):
            self.assertEqual((row['club_named_first'], row['club_named_second']), (game['club_a'], game['club_b']))
            if game['tip_et']:
                self.assertEqual(row['tip_et'], game['tip_et'] + ' ET')

    def test_tv_needs_an_official_source(self):
        for g in self.schedule['games']:
            if g.get('tv'):
                self.assertTrue(g.get('tv_source', '').startswith('https://www.unrivaled.basketball/'), g)
            line = up.watch_line(g)
            self.assertRegex(line, r'^TV: [^.]+\. Streaming: [^.]+\.$')
        with self.assertRaises(RuntimeError):
            up.watch_line({'tv': 'TNT', 'tv_source': None, 'stream': 'HBO Max'})

    def test_official_night_channels_cover_52_games(self):
        games = self.schedule['games']
        tnt = [g for g in games if g.get('tv') == 'TNT and truTV']
        tru = [g for g in games if g.get('tv') == 'truTV']
        flex = [g for g in games if not g.get('tv')]
        self.assertEqual(len(tnt), 30)
        self.assertEqual(len(tru), 22)
        self.assertEqual(len(flex), 4)
        self.assertTrue(all(g['date'] == '2027-03-05' and g.get('flex') for g in flex))
        for g in tnt:
            self.assertEqual(up.watch_line(g), 'TV: TNT and truTV. Streaming: HBO Max.')
        for g in tru:
            self.assertEqual(up.watch_line(g), 'TV: truTV. Streaming: HBO Max.')
        for g in flex:
            self.assertEqual(up.watch_line(g), 'TV: not yet announced. Streaming: HBO Max.')
        nights = {n['date']: up.one_on_one_watch(n) for n in self.schedule['one_on_one']}
        self.assertEqual(nights['2027-02-18'], 'TV: TNT. Streaming: HBO Max.')
        self.assertEqual(nights['2027-02-19'], 'TV: TNT and truTV. Streaming: HBO Max.')
        self.assertEqual(nights['2027-02-20'], 'TV: TNT and truTV. Streaming: HBO Max.')

    def test_clark_first_and_every_absence_sourced(self):
        rows = self.absences['rows']
        self.assertEqual(rows[0]['player'], 'Caitlin Clark')
        for r in rows:
            self.assertTrue(r['source_url'].startswith('https://'), r['player'])
            self.assertRegex(r['source_date'], r'^\d{4}-\d{2}-\d{2}$')
            self.assertIn(r['source_type'], {'league', 'report', 'absence check'})
            self.assertTrue((ROOT / 'wnba' / r['slug'] / 'index.html').is_file(), r['slug'])
        rostered = {row['player'] for row in self.roster}
        for r in rows:
            self.assertNotIn(r['player'], rostered)

    def test_csv_and_ics_downloads(self):
        files = up.downloads()
        schedule_rows = list(csv.DictReader(io.StringIO(files[up.SCHEDULE_CSV])))
        self.assertEqual(len(schedule_rows), 56)
        self.assertEqual(tuple(schedule_rows[0].keys()), up.SCHEDULE_FIELDS)
        for row in schedule_rows:
            self.assertTrue(row['watch_line'].startswith('TV: '))
            self.assertIn('. Streaming: ', row['watch_line'])
        ics = files[up.SCHEDULE_ICS]
        self.assertTrue(ics.startswith('BEGIN:VCALENDAR\r\n'))
        self.assertTrue(ics.endswith('END:VCALENDAR\r\n'))
        self.assertEqual(ics.count('BEGIN:VEVENT'), 56 + 3)
        self.assertIn('DTSTART:20270109T000000Z', ics)  # Boston opener, 7:00 PM ET
        self.assertIn('DTSTART:20270109T030000Z', ics)  # Los Angeles opener, 7:00 PM PT
        for line in ics.split('\r\n'):
            self.assertLessEqual(len(line.encode('utf-8')), 75, line)
        absent = list(csv.DictReader(io.StringIO(files[up.ABSENCES_CSV])))
        self.assertEqual(absent[0]['player'], 'Caitlin Clark')
        for text in files.values():
            self.assertNotIn('\u2014', text)


class UnrivaledPageTests(unittest.TestCase):
    def test_committed_pages_match_the_generator(self):
        menu = site_nav.build_menu(ROOT)
        for part in up.parts(ROOT):
            rel = part['route'].strip('/') + '/index.html'
            committed = (ROOT / rel).read_text(encoding='utf-8')
            fresh = up.render_document(part, menu)
            # The shared menu, ticker and footer are refreshed by other jobs. The page body is ours.
            self.assertEqual(main_html(committed), main_html(fresh), rel)
            self.assertEqual(committed.split('<title>', 1)[1].split('</title>', 1)[0], part['title'], rel)
        for name, text in up.downloads(ROOT).items():
            self.assertEqual((ROOT / 'unrivaled' / 'data' / name).read_bytes(), text.encode('utf-8'), name)

    def test_house_rules_on_every_page(self):
        for rel in PAGES:
            text = (ROOT / rel).read_text(encoding='utf-8')
            for dash in up.EM_DASHES:
                self.assertNotIn(dash, text, rel)
            low = visible(main_html(text)).casefold()
            for word in ('betting', 'sportsbook', 'odds', 'parlay', 'spread', 'gambl'):
                self.assertNotRegex(low, r'\b' + word, f'{rel}: {word}')
            for host in ('stubhub', 'seatgeek', 'vividseats', 'tickpick', 'gametime'):
                self.assertNotIn(host, low, rel)
            self.assertIn('<meta name="robots" content="index,follow', text, rel)
            self.assertIn('href="/unrivaled/assets/unrivaled.css"', text, rel)
            # Byline directly under the H1.
            self.assertRegex(visible(text), r'</h1>\s*<div class="byline-row[^"]*">\s*<a class="byline"', rel)
            for line in re.findall(r'TV: [^<]*', visible(text)):
                if line.startswith('TV: X'):
                    continue
                self.assertRegex(line, r'^TV: [^.]+\. Streaming: [^.]+\.', f'{rel}: {line}')

    def test_every_player_links_to_a_real_page_once(self):
        roster = up.load_roster()
        names = [row['player'] for row in roster]
        hub = main_html((ROOT / 'unrivaled' / 'index.html').read_text(encoding='utf-8'))
        for row in roster:
            href = row['fcb_player_page']
            self.assertTrue((ROOT / href.strip('/') / 'index.html').is_file(), href)
            self.assertEqual(hub.count(f'<a href="{href}">'), 1, row['player'])
        self.assertEqual(len(names), 48)
        page = main_html((ROOT / 'unrivaled' / 'who-is-not-playing' / 'index.html').read_text(encoding='utf-8'))
        self.assertLess(page.index('Is Caitlin Clark playing in Unrivaled 2027?'), page.index('id="tracker"'))
        self.assertEqual(page.count('<a href="/wnba/caitlin-clark/">'), 1)
        self.assertIn('id="quick-answer"', page)
        self.assertIn('Quick answer, the 12 by status', page)
        self.assertIn('What changed since Dec. 3', page)
        self.assertIn('TV: TNT and truTV. Streaming: HBO Max.', page)
        self.assertIn('Updated Dec. 28, 2026', page)
        self.assertIn('href="/news/kate-martin-wnbl-bendigo-stats/"', page)
        self.assertNotIn('Dec. 3, 2026', page)

    def test_menu_sitemaps_and_hub_links(self):
        labels = [item['label'] for item in site_nav.build_menu(ROOT)]
        self.assertIn('Unrivaled', labels)
        sitemap = (ROOT / 'pages-sitemap.xml').read_text(encoding='utf-8')
        html_sitemap = (ROOT / 'sitemap' / 'index.html').read_text(encoding='utf-8')
        hub = (ROOT / 'unrivaled' / 'index.html').read_text(encoding='utf-8')
        for route in (up.HUB, up.SCHEDULE, up.ABSENCES):
            self.assertIn(f'<loc>{up.BASE}{route}</loc>', sitemap)
            self.assertIn(f'href="{route}"', html_sitemap)
        for href in (up.SCHEDULE, up.ABSENCES, up.ROSTER_ARTICLE):
            self.assertIn(f'href="{href}"', hub)
        story = (ROOT / 'news' / 'unrivaled-season-3-rosters' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('href="/unrivaled/"', story)


if __name__ == '__main__':
    unittest.main()


class UnrivaledHeroTests(unittest.TestCase):
    """Each page leads with its own 16:9 hero and shares its own 1200x630 card."""

    def setUp(self):
        from PIL import Image
        self.Image = Image

    def test_hero_files_exist_with_the_right_sizes_and_differ(self):
        seen = {}
        for route in (up.HUB, up.SCHEDULE, up.ABSENCES):
            one, two, og = up.hero_files(route)
            for rel, size in ((one, (1200, 675)), (two, (2400, 1350)), (og, (1200, 630))):
                path = ROOT / rel.lstrip('/')
                self.assertTrue(path.is_file(), rel)
                with self.Image.open(path) as im:
                    self.assertEqual(im.size, size, rel)
                seen[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(len(set(seen.values())), 9, 'every hero and card must be its own image')

    def test_hero_is_sharp_with_the_real_logo_on_it(self):
        import numpy as np
        for route in (up.HUB, up.SCHEDULE, up.ABSENCES):
            with self.Image.open(ROOT / up.hero_files(route)[1].lstrip('/')) as im:
                gray = np.asarray(im.convert('L'), dtype=np.float32)
            lap = (gray[1:-1, 1:-1] * 4 - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:])
            self.assertGreater(lap.var(), 60, f'{route} hero looks soft')
            if route == up.HUB:
                # A photographed face, not the shield graphic.
                self.assertIn('Chelsea Gray', up.HEROES[route][1])
                continue
            # The shield's white outline and U are pure white; a hero without the logo has far fewer.
            white = float((gray > 245).mean())
            self.assertGreater(white, 0.012, f'{route} hero is missing the Unrivaled shield')

    def test_page_markup_and_share_tags(self):
        for route, page in ((up.HUB, PAGES[0]), (up.SCHEDULE, PAGES[1]), (up.ABSENCES, PAGES[2])):
            text = (ROOT / page).read_text(encoding='utf-8')
            one, two, og = up.hero_files(route)
            alt = up.HEROES[route][1]
            self.assertIn('<figure class="unr-lead-photo"><img src="%s"' % one, text, page)
            self.assertIn('width="1200" height="675"', text)
            self.assertIn('fetchpriority="high"', text)
            self.assertIn(f'alt="{alt}"', text)
            self.assertIn('Unrivaled', alt)
            self.assertNotIn('\u2014', alt)
            at = text.index('unr-lead-photo')
            if route == up.ABSENCES:
                self.assertLess(text.index('id="caitlin-clark"'), at, 'the Clark answer stays above the hero')
                self.assertLess(at, text.index('id="quick-answer"'))
                self.assertLess(text.index('id="quick-answer"'), text.index('id="tracker"'))
            else:
                self.assertLess(at, text.index('<section'), 'hero sits above the first section')
            for key in ('og:image', 'twitter:image'):
                m = re.search(r'<meta (?:property|name)="%s" content="([^"]+)"' % key, text)
                self.assertIsNotNone(m, (page, key))
                self.assertTrue(m.group(1).startswith('https://fullcourtbuckets.com' + og + '?v='), (page, m.group(1)))
            for key in ('og:image:alt', 'twitter:image:alt'):
                self.assertIn(f'content="{alt}"', text)
            self.assertIn('"@type": "ImageObject"', text.replace('"@type":"ImageObject"', '"@type": "ImageObject"'))

    def test_schedule_hero_alt_matches_the_tv_count(self):
        games = up.load_schedule()['games']
        n = sum(1 for g in games if g.get('tv'))
        word = up.count_word(n).lower()
        self.assertIn(f'the {word} games that have a confirmed TV channel', up.HEROES[up.SCHEDULE][1])
        self.assertEqual(len(games), 56)
        self.assertIn('56 squares', up.HEROES[up.SCHEDULE][1])
