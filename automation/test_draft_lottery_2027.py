"""The 2027 draft lottery page enumerates the Oct. 28, 2026 rules."""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import unittest
from fractions import Fraction
from pathlib import Path

import build_draft_lottery_2027 as lottery
import build_players
from test_data_table_first import gap_between_byline_and_table

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / 'wnba' / 'draft-lottery-2027' / 'index.html'
CSV_PATH = ROOT / 'data' / 'wnba-draft-lottery-2027-odds.csv'
RESULTS = ROOT / 'data' / 'wnba-draft-lottery-2027-results.json'


class LotteryMath(unittest.TestCase):
    def setUp(self):
        self.table = lottery.pick_probabilities()

    def test_chances_and_columns_sum(self):
        self.assertEqual(sum(lottery.CHANCES.values()), 1000)
        for slot, probs in self.table.items():
            self.assertEqual(sum(probs), 1)
            self.assertEqual(probs[0], Fraction(lottery.CHANCES[slot], 1000))
        for index in range(7):
            self.assertEqual(sum(probs[index] for probs in self.table.values()), 1)

    def test_tiebreak_limits(self):
        self.assertEqual(sum(self.table['HOU'][3:]), 0)
        self.assertGreater(self.table['HOU'][2], 0)
        self.assertEqual(sum(self.table['TOR'][4:]), 0)
        self.assertGreater(self.table['TOR'][3], 0)
        self.assertEqual(self.table['SEA'][2], 0)
        self.assertGreater(self.table['LAL-PHX'][6], Fraction(9, 10))

    def test_csv_matches_the_enumeration(self):
        with CSV_PATH.open(encoding='utf-8') as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([row['slot_id'] for row in rows], lottery.ORDER)
        for row in rows:
            for index in range(7):
                shown = Fraction(row[f'pick_{index + 1}_fraction'])
                self.assertEqual(shown, self.table[row['slot_id']][index])
        self.assertEqual(rows[0]['method'], 'exact enumeration of 42 ordered pairs')
        expected = {
            'HOU': '2.0537',
            'TOR': '2.1417',
            'WAS': '2.8381',
            'SEA': '3.6730',
            'POR': '4.6679',
            'LAL': '5.7788',
            'LAL-PHX': '6.8467',
        }
        for row in rows:
            slot = row['slot_id']
            computed = lottery.dec(sum(Fraction(k + 1) * self.table[slot][k] for k in range(7)), 4)
            self.assertEqual(row['expected_pick'], computed, slot)
            self.assertEqual(row['expected_pick'], expected[slot], slot)


class LotteryPage(unittest.TestCase):
    def setUp(self):
        self.html = PAGE.read_text(encoding='utf-8')

    def test_seo_copy_and_schema(self):
        self.assertEqual(self.html.count('<h1'), 1)
        self.assertIn(f'<title>{lottery.page_title()}</title>', self.html)
        self.assertIn(lottery.page_description(), self.html)
        self.assertGreaterEqual(len(lottery.DESCRIPTION), 140)
        self.assertLessEqual(len(lottery.DESCRIPTION), 160)
        self.assertIn('rel="canonical" href="https://fullcourtbuckets.com/wnba/draft-lottery-2027/"', self.html)
        self.assertIn('"@type": "FAQPage"', self.html)
        self.assertIn('"@type": "Dataset"', self.html)
        self.assertIn('"@type": "BreadcrumbList"', self.html)
        self.assertIn('/data/wnba-draft-lottery-2027-odds.csv', self.html)
        self.assertIn('Free to use and republish (CC0)', self.html)
        self.assertNotIn('\u2014', self.html)
        self.assertNotIn('guaranteed', self.html.lower())
        self.assertNotIn('espn.com', self.html.lower())
        self.assertIn('class="byline"', self.html)
        self.assertLess(self.html.index('<h1'), self.html.index('class="byline"'))
        self.assertLess(self.html.index('class="breadcrumbs"'), self.html.index('<h1'))
        self.assertEqual(gap_between_byline_and_table(self.html, news=True, max_lead=500), '')
        self.assertIn('class="meta-row"', self.html)
        self.assertIn('class="lead-photo"', self.html)
        self.assertIn('class="button primary"', self.html)
        self.assertIn('class="shell article-wrap"', self.html)
        self.assertNotIn('background:#2a1458', self.html)
        self.assertIn('draft-lottery-2027', build_players.SKIP_PLAYER_DIRS)

    def test_rules_and_sources_are_on_the_page(self):
        for needle in (
            'April 12, 2027',
            'April 3, 2026',
            '4:30 to 5:00 p.m. PT',
            '7:30 to 8:00 p.m. ET',
            'Bethany Donaphin',
            'Ernst &amp; Young',
            'State Street Investment Management SPY',
            '329',
            'Ariel Atkins',
            'Kelsey Plum',
            'connecticut-sun/',
            'JuJu Watkins',
            'to be confirmed',
            'seed, 20261115',
            'https://www.wnba.com/news/wnba-draft-lottery-2027-sunday-november-15',
            'https://www.sports-reference.com/cbb/players/juju-watkins-1.html',
        ):
            self.assertIn(needle, self.html)
        self.assertNotIn('href="/wnba/teams/houston', self.html)


    def test_houston_links_name_the_connecticut_sun(self):
        self.assertIn('href="/wnba/teams/connecticut-sun/">Houston (formerly Connecticut Sun)</a>', self.html)
        self.assertIn('href="/wnba/teams/connecticut-sun/">Houston Comets (formerly Connecticut Sun)</a>', self.html)
        self.assertGreaterEqual(self.html.count('>Houston (formerly Connecticut Sun)<'), 2)
        self.assertNotIn('href="/wnba/teams/connecticut-sun/">Houston</a>', self.html)
        self.assertNotIn('href="/wnba/teams/connecticut-sun/">Houston Comets</a>', self.html)

    def test_results_file_can_lock_the_simulator(self):
        data = json.loads(RESULTS.read_text(encoding='utf-8'))
        self.assertEqual(data['status'], 'final')
        self.assertEqual(data['title'], 'Toronto Tempo wins the 2027 WNBA Draft Lottery')
        self.assertTrue(str(data.get('source') or '').startswith('https://'))
        self.assertTrue(data.get('updated'))
        self.assertEqual([pick['pick'] for pick in data['picks']], list(range(1, 16)))
        expected = {
            1: 'TOR',
            2: 'HOU',
            3: 'WAS',
            4: 'SEA',
            5: 'POR',
            6: 'LAL',
            7: 'LAL-PHX',
        }
        by_pick = {pick['pick']: pick for pick in data['picks']}
        for number, slot in expected.items():
            self.assertEqual(by_pick[number]['slot'], slot)
            self.assertTrue(by_pick[number]['team'])
        self.assertEqual(sorted(expected.values()), sorted(expected[n] for n in expected))
        self.assertEqual(
            sorted(pick['slot'] for pick in data['picks'] if pick['pick'] <= 7),
            sorted(expected.values()),
        )
        self.assertTrue(all(pick['label'] == 'to be confirmed' for pick in data['picks'] if pick['pick'] > 7))
        self.assertTrue(all(pick['slot'] is None and pick['team'] is None for pick in data['picks'] if pick['pick'] > 7))
        self.assertIn('status !== \'final\'', self.html)

    def test_seeded_draws_match_javascript(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node not installed')
        slots = [
            {'id': slot['id'], 'chances': slot['chances']}
            for slot in lottery.SLOTS
        ]
        script = r'''
const fs = require('fs');
const SLOTS = JSON.parse(fs.readFileSync('/tmp/lottery-slots.json','utf8'));
const ORDER = SLOTS.map(s => s.id);
function lcg(seed){ let state = seed >>> 0; return function(){ state = (Math.imul(1664525, state) + 1013904223) >>> 0; return state; }; }
function below(next, n){ const limit = Math.floor(0x100000000 / n) * n; let x; do { x = next(); } while (x >= limit); return x % n; }
function pick(next, items){ let total=0; for (const it of items) total += it.chances; let r=below(next,total), acc=0; for (const it of items){ acc += it.chances; if (r < acc) return it; } return items[items.length-1]; }
function draw(next){ let pool=SLOTS.slice(); const first=pick(next,pool); pool=pool.filter(s=>s.id!==first.id); const second=pick(next,pool); const used={}; used[first.id]=1; used[second.id]=1; const rest=[]; for (const id of ORDER) if(!used[id]) rest.push(id); return [first.id, second.id].concat(rest); }
const next=lcg(20261115);
const out=[];
for (let i=0;i<25;i++) out.push(draw(next).join(','));
process.stdout.write(out.join('\n'));
'''
        path = Path('/tmp/lottery-slots.json')
        path.write_text(json.dumps(slots), encoding='utf-8')
        js = subprocess.check_output([node, '-e', script], text=True).splitlines()
        mask = 0xFFFFFFFF

        def make(seed):
            state = seed & mask

            def nxt():
                nonlocal state
                state = (1664525 * state + 1013904223) & mask
                return state
            return nxt

        def below(nxt, n):
            limit = (0x100000000 // n) * n
            while True:
                value = nxt()
                if value < limit:
                    return value % n

        def pick(nxt, items):
            total = sum(item['chances'] for item in items)
            roll = below(nxt, total)
            acc = 0
            for item in items:
                acc += item['chances']
                if roll < acc:
                    return item
            return items[-1]

        order = [slot['id'] for slot in slots]
        nxt = make(20261115)
        py = []
        for _ in range(25):
            pool = list(slots)
            first = pick(nxt, pool)
            pool = [item for item in pool if item['id'] != first['id']]
            second = pick(nxt, pool)
            used = {first['id'], second['id']}
            rest = [slot_id for slot_id in order if slot_id not in used]
            py.append(','.join([first['id'], second['id'], *rest]))
        self.assertEqual(py, js)

    def test_sitemap_search_and_free_agency_link(self):
        self.assertIn(
            'https://fullcourtbuckets.com/wnba/draft-lottery-2027/',
            (ROOT / 'pages-sitemap.xml').read_text(encoding='utf-8'),
        )
        self.assertIn('href="/wnba/draft-lottery-2027/"', (ROOT / 'sitemap' / 'index.html').read_text(encoding='utf-8'))
        index = json.loads((ROOT / 'search-index.json').read_text(encoding='utf-8'))
        self.assertIn('/wnba/draft-lottery-2027/', {item['u'] for item in index['items']})
        article = (ROOT / 'news' / 'wnba-free-agents-2027' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('href="/wnba/draft-lottery-2027/"', article)
        self.assertIn('/wnba/draft-lottery-2027/', (ROOT / 'content' / 'articles' / 'wnba-free-agents-2027' / 'article.md').read_text(encoding='utf-8'))

    def test_json_files_are_not_linked(self):
        self.assertIsNone(re.search(r'<a\b[^>]*href="[^"]+\.json"', self.html))
        self.assertIn("fetch('/data/wnba-draft-lottery-2027-results.json'", self.html)

    def test_hero_uses_the_shared_16_9_lead_class(self):
        """Article heroes render 16:9 through figure.lead-photo, the class news posts use."""
        self.assertLess(self.html.index('class="byline"'), self.html.index('class="lead-photo"'))
        self.assertIn('.article figure.lead-photo img', self.html)
        self.assertIn('.article figure.card.lead.lead-photo img', self.html)
        self.assertIn('aspect-ratio:16/9', self.html)
        self.assertIn('object-fit:cover', self.html)
        figure = re.search(r'<figure class="lead-photo">.*?</figure>', self.html, re.S)
        self.assertIsNotNone(figure)
        img = re.search(r'<img\b[^>]*>', figure.group(0)).group(0)
        self.assertIn('object-position:', img)
        self.assertIn('fetchpriority="high"', img)
        self.assertNotIn('loading=', img)
        width = int(re.search(r'width="(\d+)"', img).group(1))
        height = int(re.search(r'height="(\d+)"', img).group(1))
        self.assertLess(img.index('width="'), img.index('height="'))
        self.assertAlmostEqual(width / height, 16 / 9, places=2)
        from PIL import Image
        with Image.open(ROOT / img.split('src="', 1)[1].split('"', 1)[0].lstrip('/')) as im:
            self.assertAlmostEqual(im.size[0] / im.size[1], 16 / 9, places=2)
        self.assertEqual(len(re.findall(r'<figure class="lead-photo">', self.html)), 7)
        self.assertEqual(len(re.findall(r'<article class="fcb-card need-card">', self.html)), 6)
        self.assertEqual(len(re.findall(r'<article class="fcb-card need-card prospect">', self.html)), 10)
        self.assertIn('class="stat-tiles need-tiles"', self.html)
        self.assertIn('class="section-note table-note"', self.html)
        self.assertIn('Nichols has no freely licensed photo', self.html)
        self.assertNotIn('Ultimate Big Board rank', self.html)
        self.assertNotIn('class="team-shot"', self.html)
        self.assertNotIn('Minute-weighted age is', self.html)
        self.assertIn('class="face"', self.html)

    def test_expected_pick_correction_and_no_free_agent_badges(self):
        self.assertIn(
            "Corrected the CSV's expected-pick column on Nov. 12, 2026; pick probabilities unchanged.",
            self.html,
        )
        self.assertIn(f'"dateModified": "{lottery.page_modified()}"', self.html)
        self.assertEqual(lottery.page_modified(), '2026-12-02')
        self.assertIn('"datePublished": "2026-11-09"', self.html)
        self.assertNotIn('\u2014', self.html)
        self.assertNotIn('>Unrestricted<', self.html)
        self.assertNotIn('unrestricted if the contract ends', self.html)
        self.assertNotIn('marks UFA', self.html)
        self.assertNotIn('player rows are unrestricted', self.html)
        for meta in re.findall(r'class="need-meta">([^<]+)', self.html):
            self.assertNotRegex(meta, r'\b(UFA|RFA|Reserved)\b', meta)
        # The page still links the free-agency article, but does not use that file for badges.
        self.assertIn('href="/news/wnba-free-agents-2027/"', self.html)
        self.assertNotIn('/data/wnba-2026-players-by-service-class.csv', self.html)

    def test_key_findings_summary_and_page_order(self):
        html = self.html
        stakes = (
            "The Connecticut Sun played their last season in Connecticut in 2026 "
            "and will enter 2027 as the Houston Comets, after the WNBA and NBA approved the sale "
            "and relocation on May 13, 2026. Toronto just finished an 11-33 expansion debut. "
            "The top of this draft is expected to turn on JuJu Watkins, the USC guard who is "
            "eligible for the 2027 WNBA Draft because she turns 22 in the 2027 calendar year, "
            "and who is the No. 1 name on the consensus board this page uses."
        )
        findings = (
            "Before the Nov. 15 drawing, Houston and Toronto each had a 61.7% top-two chance. "
            "Toronto Tempo won No. 1 and Houston Comets got No. 2. "
            "Houston could not fall below No. 3, while Toronto could drop to No. 4 8.8% of the time. "
            "Washington (from Chicago) had a 35.0% top-two chance and a 67.3% top-three chance."
        )
        lead = (
            "The 2027 WNBA Draft Lottery was drawn Sunday, Nov. 15, 2026. "
            "Toronto Tempo won the No. 1 pick. Houston Comets got No. 2. "
            "The draft itself is Monday, April 12, 2027."
        )
        self.assertIn(stakes, html)
        self.assertIn(findings, html)
        self.assertLess(html.index(lead), html.index(stakes))
        self.assertLess(html.index(stakes), html.index(findings))
        self.assertIn(f'<p class="lead">{lead}</p>', html)
        self.assertNotIn(f'<p class="lead">{stakes}</p>', html)
        self.assertNotIn(f'<p class="lead">{findings}</p>', html)
        self.assertIn('id="lottery-summary"', html)
        self.assertIn('>61.7%</td><td data-label="Top three">100.0%</td>', html)
        self.assertIn('>61.7%</td><td data-label="Top three">91.2%</td><td data-label="Exactly No. 2 or No. 3">58.3%</td><td data-label="Worst pick">No. 4</td>', html)
        self.assertIn('>35.0%</td><td data-label="Top three">67.3%</td><td data-label="Exactly No. 2 or No. 3">51.2%</td><td data-label="Worst pick">No. 5</td>', html)
        self.assertIn('>21.1%</td><td data-label="Top three">21.1%</td><td data-label="Exactly No. 2 or No. 3">11.8%</td><td data-label="Worst pick">No. 6</td>', html)
        self.assertIn('>12.0%</td><td data-label="Top three">12.0%</td><td data-label="Exactly No. 2 or No. 3">6.8%</td><td data-label="Worst pick">No. 7</td>', html)
        self.assertIn('>5.6%</td><td data-label="Top three">5.6%</td><td data-label="Exactly No. 2 or No. 3">3.2%</td><td data-label="Worst pick">No. 7</td>', html)
        self.assertIn('>2.8%</td><td data-label="Top three">2.8%</td><td data-label="Exactly No. 2 or No. 3">1.6%</td><td data-label="Worst pick">No. 7</td>', html)
        self.assertIn("Calculations: Full Court Buckets, using the WNBA's published lottery allocations and drawing rules.", html)
        self.assertIn('329/1000 x 329/671 = 16.1313%', html)
        self.assertIn('the two orders together = 32.3%', html)
        calc = html.split('id="calculations"', 1)[1].split('id="methods"', 1)[0]
        self.assertNotIn('Worked example', calc)
        footnote = html.split('id="methods-footnote"', 1)[1].split('</p>', 1)[0]
        self.assertIn('Worked example: Houston first then Toronto second = 329/1000 x 329/671 = 16.1313%', footnote)
        self.assertIn('the two orders together = 32.3%', footnote)
        self.assertLess(html.index('id="methods"'), html.index('id="methods-footnote"'))
        self.assertLess(html.index('id="methods-footnote"'), html.index('id="how"'))
        cards = re.findall(r'<article class="fcb-card need-card(?! prospect)">.*?</article>', html, re.S)
        if not cards:
            cards = [c for c in re.findall(r'<article class="fcb-card need-card">.*?</article>', html, re.S) if 'prospect' not in c.split('>',1)[0]]
        self.assertEqual(len(cards), 6)
        for card in cards:
            self.assertNotIn('>Top 2<', card)
            self.assertNotIn('>Top 2, own<', card)
        self.assertIn("FCB's calculated odds dataset is available under CC0", html)
        self.assertIn('mailto:ryan@fullcourtbuckets.com', html)
        self.assertIn('The seven lottery slots are held by six teams.', html)
        self.assertIn('>Lottery results</h2>', html)
        self.assertIn('Published result, updated Nov. 15, 2026.', html)
        self.assertIn('>Official results</h2>', html)
        self.assertIn('id="lottery-official-results"', html)
        self.assertIn('id="official-results"', html)
        self.assertLess(html.index('class="lead"'), html.index('id="official-results"'))
        self.assertLess(html.index('id="official-results"'), html.index('id="lottery-summary"'))
        self.assertIn('id="prelottery-odds"', html)
        self.assertIn("fetch('/data/wnba-draft-lottery-2027-results.json'", html)
        self.assertIn("data.status !== 'final'", html)
        self.assertLess(html.index('class="lead"'), html.index('id="lottery-summary"'))
        self.assertLess(html.index('id="lottery-summary"'), html.index('id="prelottery-odds"'))
        self.assertLess(html.index('id="prelottery-odds"'), html.index('id="calculations"'))
        self.assertLess(html.index('id="calculations"'), html.index('id="how"'))
        self.assertLess(html.index('id="how"'), html.index('id="simulator"'))
        self.assertLess(html.index('id="simulator"'), html.index('id="prospects"'))
        self.assertLess(html.index('id="prospects"'), html.index('id="live-results"'))
        self.assertLess(html.index('id="live-results"'), html.index('id="faq"'))
        # The Nov. 15 live-results routine writes the JSON; this page must keep reading it.
        self.assertTrue((ROOT / 'data' / 'wnba-draft-lottery-2027-outcomes.csv').is_file())
        with (ROOT / 'data' / 'wnba-draft-lottery-2027-outcomes.csv').open(encoding='utf-8') as handle:
            rows = list(__import__('csv').DictReader(handle))
        self.assertEqual(len(rows), 42)
        self.assertEqual(sum(Fraction(row['probability_fraction']) for row in rows), 1)

    def test_final_results_are_written_into_static_html(self):
        data = json.loads(RESULTS.read_text(encoding='utf-8'))
        title = lottery.page_title(data)
        description = lottery.page_description(data)
        self.assertEqual(data['status'], 'final')
        self.assertEqual(title, 'Toronto Tempo wins the 2027 WNBA Draft Lottery')
        self.assertIn('Toronto Tempo won the 2027 WNBA Draft Lottery and gets the No. 1 pick.', description)
        self.assertIn('Houston Comets got No. 2.', description)
        self.assertIn('Updated Dec. 2, 2026.', description)
        self.assertLessEqual(len(description), 160, description)
        self.assertGreaterEqual(len(description), 130, description)
        self.assertNotIn('\u2014', title)
        self.assertNotIn('\u2014', description)
        self.assertIn(f'<title>{title}</title>', self.html)
        self.assertIn(f'<h1>{title}</h1>', self.html)
        self.assertIn(f'<meta property="og:title" content="{title}">', self.html)
        self.assertIn(f'<meta name="twitter:title" content="{title}">', self.html)
        self.assertIn(f'<meta name="description" content="{description}">', self.html)
        self.assertIn(f'<meta property="og:description" content="{description}">', self.html)
        self.assertIn(f'<meta name="twitter:description" content="{description}">', self.html)
        self.assertIn('"headline": "Toronto Tempo wins the 2027 WNBA Draft Lottery"', self.html)
        self.assertIn('"dateModified": "2026-12-02"', self.html)
        self.assertIn('Updated Dec. 2, 2026', self.html)
        self.assertNotIn('The 2027 WNBA Draft Lottery is Sunday, Nov. 15', self.html)
        self.assertNotIn('Houston and Toronto each have a 61.7% top-two chance', self.html)
        self.assertIn('>Official results</h2>', self.html)
        self.assertIn('id="lottery-official-results"', self.html)
        self.assertIn('>No. 1</th><td data-label="Team"><a href="/wnba/teams/toronto-tempo/">Toronto Tempo</a></td>', self.html)
        self.assertIn('>No. 2</th><td data-label="Team"><a href="/wnba/teams/connecticut-sun/">Houston Comets (formerly Connecticut Sun)</a></td>', self.html)
        self.assertIn('Washington Mystics (from Chicago)', self.html)
        self.assertIn('Los Angeles Sparks (from Phoenix)', self.html)
        self.assertIn(f'href="{data["source"]}"', self.html)
        source_note = self.html.split('id="official-results"', 1)[1].split('</section>', 1)[0]
        self.assertIn('Source:', source_note)
        self.assertIn(data['source'], source_note)
        self.assertNotIn('espn.com', source_note.lower())
        self.assertNotIn('>ESPN<', source_note)
        self.assertNotIn('href="#', source_note)
        self.assertIn('class="table-wrap summary-wrap" data-fcb-data-table', source_note)
        self.assertIn('class="fcb-cards fcb-data-table"', source_note)
        # The client-side lock still reads the results file and freezes the simulator.
        self.assertIn("fetch('/data/wnba-draft-lottery-2027-results.json'", self.html)
        self.assertIn("data.status !== 'final'", self.html)
        self.assertIn("document.title = data.title", self.html)
        self.assertIn("lock(order, data.source || '')", self.html)

    def test_pending_results_keep_pre_draw_copy(self):
        original = lottery.RESULTS_PATH
        pending_path = ROOT / 'data' / 'wnba-draft-lottery-2027-results.pending-test.json'
        pending_path.write_text(json.dumps(lottery.default_results(), indent=2) + '\n', encoding='utf-8')
        lottery.RESULTS_PATH = pending_path
        try:
            html = lottery.page(lottery.matrix_rows(lottery.pick_probabilities()), [])
            self.assertEqual(lottery.page_title(), lottery.TITLE)
            self.assertEqual(lottery.page_description(), lottery.DESCRIPTION)
            self.assertEqual(lottery.page_modified(), lottery.MODIFIED)
            self.assertEqual(lottery.official_results_html(), '')
            self.assertIn(f'<title>{lottery.TITLE}</title>', html)
            self.assertIn(f'<h1>{lottery.TITLE}</h1>', html)
            self.assertIn(f'<meta property="og:title" content="{lottery.TITLE}">', html)
            self.assertIn(f'<meta name="twitter:title" content="{lottery.TITLE}">', html)
            self.assertIn(lottery.DESCRIPTION, html)
            self.assertIn('Results will appear here after the Nov. 15, 2026 drawing.', html)
            self.assertNotIn('>Official results</h2>', html)
            self.assertNotIn('id="lottery-official-results"', html)
            self.assertIn("fetch('/data/wnba-draft-lottery-2027-results.json'", html)
            self.assertIn("document.title = data.title", html)
        finally:
            lottery.RESULTS_PATH = original
            pending_path.unlink(missing_ok=True)

    def test_pre_drawing_title_and_current_roster_card_photos(self):

        self.assertEqual(
            lottery.TITLE,
            '2027 WNBA Draft Lottery Odds and Simulator (Drawing Nov 15)',
        )
        self.assertNotIn('Live Results', lottery.TITLE)
        self.assertIn(f'<h1>{lottery.page_title()}</h1>', self.html)
        self.assertIn(f'<title>{lottery.page_title()}</title>', self.html)
        self.assertIn(f'<meta property="og:title" content="{lottery.page_title()}">', self.html)
        self.assertIn(f'<meta name="twitter:title" content="{lottery.page_title()}">', self.html)
        self.assertIn("if (data.title)", self.html)
        self.assertIn("document.title = data.title", self.html)
        self.assertIn('meta[property="og:title"]', self.html)
        note = json.loads(RESULTS.read_text(encoding='utf-8'))['note']
        self.assertIn('set title to the post-drawing headline', note)
        self.assertIn('/images/articles/wnba-draft-lottery-2027/brittney-griner-1200.webp', self.html)
        self.assertIn('/images/articles/wnba-draft-lottery-2027/marina-mabrey-1200.webp', self.html)
        self.assertIn('/images/articles/wnba-draft-lottery-2027/emily-engstler-1200.webp', self.html)
        self.assertNotIn('/images/teams/connecticut-sun.jpg', self.html)
        self.assertNotIn('tempo-aces-vancouver.webp', self.html)
        self.assertNotIn('moda-center.webp', self.html)
        self.assertNotIn('Jasmine Thomas of the Connecticut Sun', self.html)
        for name in (
            'brittney-griner-1200.webp',
            'marina-mabrey-1200.webp',
            'emily-engstler-1200.webp',
        ):
            path = ROOT / 'images' / 'articles' / 'wnba-draft-lottery-2027' / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 10000, name)

    def test_phone_odds_cards_drop_zero_rows(self):
        cards = re.findall(r'<article class="lot-card">.*?</article>', self.html, re.S)
        self.assertEqual(len(cards), 7)
        for card in cards:
            legend = re.search(r'class="lot-legend">(.*?)</p>', card).group(1)
            self.assertNotIn('>0.0<', legend)
            self.assertNotRegex(legend, r'#\d+ 0\.0')
            self.assertRegex(legend, r'#1 \d')
            label = re.search(r'aria-label="([^"]+)"', card).group(1)
            for pick in range(1, 8):
                self.assertIn(f'Pick {pick} ', label)
            self.assertIn('Top 2:', card)
            self.assertIn('No. 1:', card)
            self.assertIn('class="lot-avatar"', card)
        self.assertIn('class="fcb-cards fcb-data-table"', self.html)
        self.assertIn('@media(max-width:640px)', self.html)
        self.assertIn('.lot-odds .table-wrap{display:none', self.html)


class LotteryRender(unittest.TestCase):
    def test_hero_and_phone_cards_measure_16_9_and_short(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest('playwright not installed')
        import functools
        import http.server
        import threading
        chrome = shutil.which('google-chrome') or shutil.which('chromium')
        if not chrome:
            self.skipTest('no chrome')
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
        handler.log_message = lambda *a: None
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{srv.server_address[1]}'
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=chrome, args=['--no-sandbox'])
                desktop = browser.new_page(viewport={'width': 1280, 'height': 900})
                desktop.goto(base + '/wnba/draft-lottery-2027/', wait_until='load')
                hero = desktop.locator('article.article > figure.lead-photo img').bounding_box()
                self.assertAlmostEqual(hero['width'] / hero['height'], 16 / 9, places=2)
                self.assertTrue(desktop.locator('.lot-odds .table-wrap').is_visible())
                self.assertFalse(desktop.locator('.lot-odds-cards').is_visible())
                phone = browser.new_page(viewport={'width': 390, 'height': 844})
                phone.goto(base + '/wnba/draft-lottery-2027/', wait_until='load')
                hero = phone.locator('article.article > figure.lead-photo img').bounding_box()
                self.assertAlmostEqual(hero['width'] / hero['height'], 16 / 9, places=2)
                self.assertFalse(phone.locator('.lot-odds .table-wrap').is_visible())
                heights = phone.locator('.lot-card').evaluate_all(
                    'els => els.map(el => el.getBoundingClientRect().height)'
                )
                self.assertEqual(len(heights), 7)
                for height in heights:
                    self.assertGreaterEqual(height, 120, heights)
                    self.assertLessEqual(height, 160, heights)
                shots = phone.locator('.need-card figure.lead-photo img').evaluate_all(
                    'els => els.map(el => { const b = el.getBoundingClientRect(); return b.width / b.height; })'
                )
                self.assertEqual(len(shots), 6)
                for ratio in shots:
                    self.assertAlmostEqual(ratio, 16 / 9, places=2)
                faces = phone.locator('.prospect .face').evaluate_all(
                    'els => els.map(el => getComputedStyle(el).borderRadius)'
                )
                self.assertTrue(faces)
                self.assertTrue(all(radius == '50%' for radius in faces))
                overflow = phone.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
                self.assertLessEqual(overflow, 1)
                browser.close()
        finally:
            srv.shutdown()



class LotteryHistory(unittest.TestCase):
    def test_history_count_csv_and_placement(self):
        wins, total = lottery.history_counts()
        self.assertEqual((wins, total), (14, 23))
        rows = list(csv.DictReader((ROOT / 'data' / 'wnba-draft-lottery-history.csv').open(encoding='utf-8')))
        self.assertEqual([int(r['draft_year']) for r in rows], list(range(2004, 2027)))
        self.assertEqual(sum(r['best_odds_team_won'] == 'yes' for r in rows), wins)
        for row in rows:
            self.assertTrue(row['sources'].startswith('https://'), row['draft_year'])
        html = PAGE.read_text(encoding='utf-8')
        self.assertIn(lottery.history_finding(), html)
        self.assertIn('href="/data/wnba-draft-lottery-history.csv"', html)
        self.assertLess(html.index('id="simulator"'), html.index('id="history"'))
        self.assertLess(html.index('id="prelottery-odds"'), html.index('id="lottery-history"'))
        self.assertNotIn('\u2014', html)

if __name__ == '__main__':
    unittest.main()
