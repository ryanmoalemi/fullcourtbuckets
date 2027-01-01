"""Synthetic offline fixtures only. These records are never published."""
import copy
import html
import json
from pathlib import Path
import re
import tempfile
import unittest

import offline_tests
import build_players as b

offline_tests.install()

ROOT=Path(__file__).resolve().parent
P={'slug':'example-player','player':{'id':1,'first_name':'Example','last_name':'Player','position':'G','height':"6' 0\"",'weight':None,'college':None,'jersey_number':'22'},'active_in_provider_feed':True,'current_team':{'id':1,'full_name':'Example Team'},'checked_at':'2026-09-16T05:48:36+00:00','season_stats':[{'player_id':1,'season':2026,'season_type':2,'team':{'id':1,'full_name':'Example Team'},'games_played':10,'pts':12.3,'reb':4.5,'ast':6.7,'min':30,'fg_pct':45,'fg3_pct':37,'ft_pct':85}], 'recent_completed_games':[], 'coverage_start':2008}

def setup(root,p=None):
    p=copy.deepcopy(p or P)
    data=root/'data/wnba';(data/'players').mkdir(parents=True)
    (data/'players/example-player.json').write_text(json.dumps(p))
    index={'checked_at':p['checked_at'],'players':[{'id':1,'slug':'example-player','name':'Example Player','current_team':p['current_team'],'active_in_provider_feed':True}]}
    (data/'players-index.json').write_text(json.dumps(index))
    (data/'status.json').write_text(json.dumps({'status':'ok'}))
    (root/'automation').mkdir()
    for name in ('players.css','players.js'):(root/'automation'/name).write_text((ROOT/name).read_text())
    (root/'index.html').write_text('<title>Full Court Buckets</title><nav><a href="/">News</a></nav><p>Keep the homepage.</p>')
    return data

class BuildTests(unittest.TestCase):
    def test_invalid_weight_not_shown(self):
        player = {**P['player'], 'weight': 'Iowa', 'college': None}
        fields=b.bio_fields(player); self.assertNotIn('weight',fields);self.assertNotIn('college',fields)
        profile = copy.deepcopy(P)
        profile['player']['weight'] = 'Iowa'
        page = b.profile_page(profile, menu=[])
        self.assertNotIn('<dt>Weight</dt>', page)
        self.assertNotIn('Iowa', page)
    def test_valid_weight_preserved(self):self.assertEqual(b.bio_fields({'weight':'157 lbs'})['weight'],'157 lbs')
    def test_weight_must_be_a_plausible_number_of_pounds(self):
        bad = copy.deepcopy(P)
        bad['player']['weight'] = 'South Carolina'
        with self.assertRaises(b.BuildError):
            b.validate(bad, bad['slug'])
        bad['player']['weight'] = '--'
        with self.assertRaises(b.BuildError):
            b.validate(bad, bad['slug'])
        bad['player']['weight'] = '12 lbs'
        with self.assertRaises(b.BuildError):
            b.validate(bad, bad['slug'])
        ok = copy.deepcopy(P)
        ok['player']['weight'] = '157 lbs'
        b.validate(ok, ok['slug'])
        ok['player']['weight'] = None
        b.validate(ok, ok['slug'])

    def test_every_stored_weight_is_a_plausible_number_of_pounds(self):
        root = ROOT.parent / 'data' / 'wnba' / 'players'
        shifted = []
        for path in sorted(root.glob('*.json')):
            profile = json.loads(path.read_text(encoding='utf-8'))
            player = profile.get('player') or {}
            weight = player.get('weight')
            if not b.wnba_sync.plausible_pounds(weight):
                shifted.append(path.stem)
            college = player.get('college')
            if college and b.wnba_sync.normalize_pounds(college):
                shifted.append(path.stem + ' college')
        self.assertEqual(shifted, [])

    def test_published_pages_do_not_show_a_non_pound_weight(self):
        pounds = re.compile(r'^\d{2,3}(?:\.\d+)? lbs$')
        bad = []
        for path in sorted((ROOT.parent / 'wnba').glob('*/index.html')):
            text = path.read_text(encoding='utf-8')
            for match in re.finditer(r'<dt>Weight</dt><dd>(.*?)</dd>', text):
                shown = html.unescape(match.group(1))
                if not pounds.fullmatch(shown):
                    bad.append(f'{path.parent.name}: {shown}')
        self.assertEqual(bad, [])
    def test_null_not_zero(self):self.assertEqual(b.value(None),'-')
    def test_zero_preserved(self):self.assertEqual(b.value(0),'0.0')
    def test_unsafe_slug(self):
        with self.assertRaises(b.BuildError):b.validate(P,'../../outside')
    def test_wrong_player_rejected(self):
        p=copy.deepcopy(P);p['season_stats'][0]['player_id']=99
        with self.assertRaises(b.BuildError):b.validate(p,p['slug'])
    def test_duplicate_season_rejected(self):
        p=copy.deepcopy(P);p['season_stats']*=2
        with self.assertRaises(b.BuildError):b.validate(p,p['slug'])
    def test_multiple_stints_not_summed(self):
        p=copy.deepcopy(P);second=copy.deepcopy(p['season_stats'][0]);second['team']['id']=2;second['team']['full_name']='Other Team';p['season_stats'].append(second)
        self.assertIsNone(b.headline(p))
        page=b.profile_page(p)
        self.assertNotIn('No single season line for the latest year', page)
        self.assertIn('Example Team and Other Team', page)
        self.assertIn('Combined from team totals', page)
        self.assertNotIn('fg_pct', page.split('hero-stats', 1)[-1].split('</section>', 1)[0])
        self.assertIn('12.3', page)

    def test_empty_season_is_not_a_split_line(self):
        p=copy.deepcopy(P)
        p['season_stats']=[]
        page=b.profile_page(p)
        self.assertIn('No season records on this page yet', page)
        self.assertNotIn('No single season line for the latest year', page)
        self.assertNotIn('PER GAME', page)
    def test_archive_not_retirement(self):
        p=copy.deepcopy(P);p['active_in_provider_feed']=False
        result=b.profile_page(p);self.assertIn('Inactive player',result);self.assertNotIn('>Retired<',result);self.assertNotIn('Archive profile',result)
    def test_escaped_name(self):
        p=copy.deepcopy(P);p['player']['first_name']='<script>alert(1)</script>'
        result=b.profile_page(p);self.assertNotIn('<script>alert(1)</script>',result);self.assertIn('&lt;script&gt;',result)
    def test_complete_build_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);setup(root);self.assertEqual(b.build(root),1)
            before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            b.build(root);after={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            self.assertEqual(before,after)
            homepage=(root/'index.html').read_text();self.assertIn('aria-label="Main"',homepage);self.assertIn('Keep the homepage.',homepage);self.assertIn('href="/wnba/"',homepage)
            output=(root/'wnba/example-player/index.html').read_text();self.assertEqual(output.count('<h1 '),1)
            self.assertIn('<td>12.3</td>',output);self.assertNotIn('BALLDONTLIE_API_KEY',output)
            self.assertEqual(output.count("gtag('config','G-ZJK92LK3XT')"),1)
            self.assertIn('navigator.webdriver', output)
            self.assertIn('window.outerWidth === 0 || window.outerHeight === 0', output)
            self.assertNotIn('<script async src="https://www.googletagmanager.com/gtag/js?id=G-ZJK92LK3XT">', output)
            self.assertEqual((root/'wnba/index.html').read_text().count("gtag('config','G-ZJK92LK3XT')"),1)
            adsense='adsbygoogle.js?client=ca-pub-6621195315204235'
            self.assertEqual(output.count(adsense),1)
            self.assertLess(output.index("gtag('config','G-ZJK92LK3XT')"), output.index(adsense))
            self.assertEqual((root/'wnba/index.html').read_text().count(adsense),1)
            self.assertNotIn('id="faq"',output);self.assertNotIn('FAQPage',output)
    def test_invalid_input_leaves_existing_page(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);data=setup(root);b.build(root)
            before=(root/'wnba/example-player/index.html').read_bytes()
            p=copy.deepcopy(P);p['slug']='wrong-slug';(data/'players/example-player.json').write_text(json.dumps(p))
            with self.assertRaises(b.BuildError):b.build(root)
            self.assertEqual(before,(root/'wnba/example-player/index.html').read_bytes())
    def test_no_synthetic_career_totals(self):
        result=b.profile_page(P);self.assertIn('Statistics since 2008',result);self.assertNotIn('<h2>Career totals',result)
    def test_team_change_sentence_newest_first(self):
        p=copy.deepcopy(P)
        p['team_changes']=[
            {'from':'Other Team','to':'Example Team','date':'2009-07-21'},
            {'from':'<First> Team','to':'Other Team','date':'2009-07-08'},
        ]
        page=b.profile_page(p)
        newer='Joined the Example Team from the Other Team on Jul 21, 2009.'
        older='Joined the Other Team from the &lt;First&gt; Team on Jul 8, 2009.'
        self.assertIn('<p class="muted small">Team change</p>', page)
        self.assertIn(newer, page)
        self.assertIn(older, page)
        self.assertLess(page.index('Team change'), page.index(newer))
        self.assertLess(page.index(newer), page.index(older))
        self.assertNotIn('Moved', page)
        self.assertNotIn('Traded', page)
        plain=b.profile_page(P)
        self.assertNotIn('Team change', plain)
        self.assertNotIn('Joined the', plain)

    def test_reader_copy_avoids_internal_jargon(self):
        p = copy.deepcopy(P)
        p['game_log_window_start'] = '2026-08-18'
        p['recent_completed_games'] = [{
            'player_id': 1, 'date': '2026-09-20T03:00:00+00:00', 'postseason': False,
            'team': {'id': 1, 'full_name': 'Example Team'},
            'home_team': {'id': 1, 'full_name': 'Example Team'},
            'visitor_team': {'id': 2, 'full_name': 'Other Team'},
            'home_score': 90, 'away_score': 80, 'minutes': '30',
            'pts': 10, 'reb': 4, 'ast': 5, 'stl': 1, 'blk': 0, 'turnover': 2,
        }]
        page = b.profile_page(p)
        for banned in (
            'imported log', 'imported window', 'Imported window', 'imported statistics',
            'imported data', "provider's active-player feed", 'active-player feed',
            'Provider status', 'BALLDONTLIE', 'this dataset', "View this player's imported data",
            'Source snapshot', 'API snapshot',
            'Automatic news and confirmed transaction feeds are not connected',
            'Scheduled data updates',
            'Team-specific lines are preserved when supplied',
            'That alone does not establish retirement',
            'Not a complete transaction history',
            'Archive status is not a retirement designation',
        ):
            self.assertNotIn(banned, page)
        self.assertIn('Player ID: 1.', page)
        self.assertIn('Each season stays with the team she played for that year.', page)
        self.assertIn('Page status', page)
        self.assertIn('This profile does not include news stories or a list of trades and signings.', page)
        self.assertIn('Privacy Policy', page)
        self.assertIn('Do not sell or share my personal information', page)
        self.assertIn('Current team:', page)
        self.assertIn('Recent games: 2026-08-18 onward.', page)
        self.assertIn('Last updated', page)
        self.assertIn('>View player data</a>', page)
        self.assertIn('Most recent completed game:', page)
        self.assertIn('<dt>Current team</dt><dd>Example Team</dd>', page)
        inactive = copy.deepcopy(P)
        inactive['active_in_provider_feed'] = False
        archive = b.profile_page(inactive)
        self.assertIn('Inactive player', archive)
        self.assertIn('id="career"', archive)
        self.assertNotIn('is a guard and is not on a current roster.', archive)
        self.assertNotIn('The page does not call that retirement or free agency.', archive)
        self.assertNotIn('That alone does not establish retirement', archive)
        self.assertNotIn('active-player', archive)
        self.assertNotIn('Provider status', archive)
        self.assertEqual(archive.count('Full Court Buckets gathers its own game data and verifies it.'), 1)
        self.assertNotIn('id="faq"', archive)
        self.assertNotIn('id="sources"', archive)
    def test_no_browser_api_key_or_provider_fetch(self):
        js=(ROOT/'players.js').read_text();self.assertNotIn('api.balldontlie.io',js);self.assertNotIn('Authorization',js)

    def _write_faq(self, root, slug, items, slug_field=None):
        faq_dir = root / 'data/wnba/faq'
        faq_dir.mkdir(parents=True, exist_ok=True)
        payload = {'slug': slug if slug_field is None else slug_field, 'items': items}
        (faq_dir / f'{slug}.json').write_text(json.dumps(payload))
        return root

    def _write_related(self, root, slug, queries, slug_field=None):
        folder = root / 'data' / 'wnba' / 'related-searches'
        folder.mkdir(parents=True, exist_ok=True)
        payload = {
            'slug': slug if slug_field is None else slug_field,
            'player': 'Example Player',
            'source': 'Google Search Console',
            'date_range': '2026-01-01/2026-10-01',
            'queries': queries,
        }
        (folder / f'{slug}.json').write_text(json.dumps(payload))
        return root

    def test_no_faq_file_omits_section(self):
        html, entity = b.faq_section(P)
        self.assertEqual(html, '')
        self.assertIsNone(entity)
        page = b.profile_page(P)
        self.assertNotIn('id="faq"', page)
        self.assertNotIn('FAQPage', page)
        self.assertNotIn("What are Example Player's 2026 regular-season averages?", page)
        self.assertNotIn('How tall is Example Player?', page)

    def test_rich_stats_do_not_generate_template_faq(self):
        p = copy.deepcopy(P)
        p['season_stats'] = [
            {'player_id': 1, 'season': 2026, 'season_type': 2, 'team': {'id': 1, 'full_name': 'Example Team'}, 'games_played': 10, 'pts': 12.3, 'reb': 4.5, 'ast': 6.7},
            {'player_id': 1, 'season': 2025, 'season_type': 2, 'team': {'id': 1, 'full_name': 'Example Team'}, 'games_played': 20, 'pts': 11.0, 'reb': 4.0, 'ast': 5.0},
            {'player_id': 1, 'season': 2025, 'season_type': 3, 'team': {'id': 1, 'full_name': 'Example Team'}, 'games_played': 5, 'pts': 14.0, 'reb': 5.0, 'ast': 4.0},
            {'player_id': 1, 'season': 2024, 'season_type': 2, 'team': {'id': 2, 'full_name': 'Other Team'}, 'games_played': 15, 'pts': 9.5, 'reb': 3.0, 'ast': 4.5},
        ]
        p['recent_completed_games'] = [
            {'date': '2026-09-20', 'pts': 18, 'reb': 5, 'ast': 7, 'team': {'id': 1}, 'home_team': {'id': 1}, 'visitor_team': {'id': 2}},
        ]
        p['player']['college'] = None
        p['player']['weight'] = 'South Carolina'
        html, entity = b.faq_section(p)
        self.assertEqual(html, '')
        self.assertIsNone(entity)
        page = b.profile_page(p)
        self.assertNotIn('id="faq"', page)
        self.assertNotIn('FAQPage', page)
        self.assertNotIn('South Carolina', page)
        self.assertNotIn('regular-season averages', page)
        self.assertNotIn('playoff averages', page)

    def test_related_searches_render_only_answerable_queries(self):
        queries = [
            {'query': f'Question {i}?', 'clicks': i, 'impressions': 10, 'question_like': True}
            for i in range(15)
        ]
        queries.append({
            'query': "What are Example Player's stats?",
            'clicks': 20, 'impressions': 100, 'question_like': True,
        })
        queries.append({
            'query': 'Does Example Player have kids?',
            'clicks': 9, 'impressions': 9, 'question_like': True,
        })
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._write_faq(root, 'example-player', [
                {'question': 'Does Example Player have kids?', 'answer': 'There is no widely reported public information.'},
            ])
            self._write_related(root, 'example-player', queries)
            html, entity = b.faq_section(P, root)
            self.assertEqual(entity['@type'], 'FAQPage')
            self.assertEqual(entity['@id'], 'https://fullcourtbuckets.com/wnba/example-player/#faq')
            self.assertEqual(len(entity['mainEntity']), 1)
            self.assertEqual(entity['mainEntity'][0]['name'], "What are Example Player's stats?")
            self.assertIn('12.3 points', entity['mainEntity'][0]['acceptedAnswer']['text'])
            self.assertEqual(html.count('class="faq-item"'), 1)
            self.assertIn('Quick answers', html)
            self.assertNotIn('Related searches', html)
            self.assertNotIn('no widely', html.casefold())
            self.assertNotIn('have kids', html.casefold())
            self.assertNotIn('<b>', html)
            page = b.profile_page(P, root)
            sources = page.find('id="sources"')
            faq = page.find('id="faq"')
            archive = page.find('archive-band')
            self.assertGreater(faq, 0)
            self.assertGreater(sources, faq)
            self.assertGreater(archive, sources)
            self.assertEqual(page.count('"@type": "Question"'), 1)
            self.assertIn('"@type": "FAQPage"', page)
            self.assertNotIn('have kids', page.casefold())
            self.assertNotIn('no widely', page.casefold())
            self.assertNotIn('balldontlie', page.casefold())

    def test_empty_related_searches_omit_section(self):
        with tempfile.TemporaryDirectory() as d:
            root = self._write_related(Path(d), 'example-player', [])
            html, entity = b.faq_section(P, root)
            self.assertEqual(html, '')
            self.assertIsNone(entity)

    def test_broken_related_searches_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._write_related(
                root, 'example-player',
                [{'query': 'What are Example Player\'s stats?', 'clicks': 1, 'impressions': 1, 'question_like': True}],
                slug_field='someone-else',
            )
            with self.assertRaises(b.BuildError):
                b.faq_section(P, root)
            path = root / 'data/wnba/related-searches/example-player.json'
            path.write_text('{not json')
            with self.assertRaises(b.BuildError):
                b.faq_section(P, root)
            path.write_text(json.dumps({
                'slug': 'example-player', 'player': 'Example Player', 'source': 'Google Search Console',
                'date_range': '2026-01-01/2026-10-01', 'queries': [{}],
            }))
            with self.assertRaises(b.BuildError):
                b.faq_section(P, root)

    def test_gapped_seasons_are_listed_and_ranges_stay_continuous(self):
        base = P['season_stats'][0]
        gapped = copy.deepcopy(P)
        gapped['season_stats'] = [{**base, 'season': year} for year in (2010, 2015, 2016)]
        self.assertIn('Seasons on record: 2010, 2015, 2016.', b.player_description(gapped))
        self.assertNotIn('2010 to 2016', b.player_description(gapped))
        self.assertEqual(
            b.years_faq_answer(gapped, 'Example Player'),
            'Example Player has 3 regular seasons: 2010, 2015, and 2016.',
        )
        wide = copy.deepcopy(P)
        wide['season_stats'] = [{**base, 'season': year} for year in (2008, 2010, 2012, 2014, 2016, 2018)]
        answer = b.years_faq_answer(wide, 'Example Player')
        self.assertNotIn('from 2008 to 2018', answer)
        self.assertIn('2008, 2010, 2012, 2014, 2016, and 2018', answer)
        continuous = copy.deepcopy(P)
        continuous['season_stats'] = [{**base, 'season': year} for year in range(2018, 2027)]
        self.assertIn('Seasons on record: 2018 to 2026.', b.player_description(continuous))
        self.assertIn('from 2018 to 2026', b.years_faq_answer(continuous, 'Example Player'))
        retired = copy.deepcopy(continuous)
        retired['active_in_provider_feed'] = False
        self.assertEqual(
            b.years_faq_answer(retired, 'Example Player'),
            'Example Player played 9 regular seasons, from 2018 to 2026.',
        )
        inactive = copy.deepcopy(gapped)
        inactive['active_in_provider_feed'] = False
        inactive['current_team'] = None
        page = b.profile_page(inactive, menu=[])
        self.assertIn('<dt>Years on record</dt><dd>2010, 2015, 2016</dd>', page)
        active = b.profile_page(gapped, menu=[])
        self.assertIn('<dt>Records available</dt><dd>2010, 2015, 2016</dd>', active)
        self.assertIn('>2010, 2015, 2016</b><span>Available statistical years</span>', active)

    def test_related_searches_drop_misspellings_other_people_and_bare_names(self):
        queries = [
            {'query': 'Example Player stats', 'impressions': 5, 'clicks': 0},
            {'query': 'exampel player stats', 'impressions': 4, 'clicks': 0},
            {'query': 'example playr stats', 'impressions': 3, 'clicks': 0},
            {'query': 'someone else stats', 'impressions': 9, 'clicks': 0},
            {'query': 'Example Player', 'impressions': 8, 'clicks': 0},
            {'query': 'wnba player Example Player', 'impressions': 2, 'clicks': 0},
            {'query': 'how old is Example Player', 'impressions': 2, 'clicks': 0},
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'data' / 'wnba' / 'related-searches'
            path.mkdir(parents=True)
            (path / 'example-player.json').write_text(json.dumps({
                'slug': 'example-player',
                'player': 'Example Player',
                'source': 'Google Search Console',
                'date_range': {'start': '2025-06-09', 'end': '2026-10-06'},
                'queries': queries,
            }))
            html, entity = b.faq_section(P, root)
        self.assertEqual([node['name'] for node in entity['mainEntity']], ["What are Example Player's stats?"])
        self.assertNotIn('someone else', html.casefold())
        self.assertNotIn('how old', html.casefold())
        self.assertNotIn('exampel', html.casefold())

    def test_same_normalized_question_stops_at_two_pages(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data/wnba/players').mkdir(parents=True)
            profiles = []
            for index, slug in enumerate(('alpha-one', 'bravo-two', 'charlie-three')):
                profile = copy.deepcopy(P)
                first, last = slug.split('-')
                profile['slug'] = slug
                profile['player'] = {
                    **P['player'], 'id': index + 1,
                    'first_name': first.title(), 'last_name': last.title(),
                }
                name = f"{profile['player']['first_name']} {profile['player']['last_name']}"
                (root / 'data/wnba/players' / f'{slug}.json').write_text(json.dumps(profile))
                self._write_related(root, slug, [
                    {'query': f'{name} stats', 'impressions': 30 - index, 'clicks': 0},
                ])
                profiles.append(profile)
            published = []
            for profile in profiles:
                _html, entity = b.faq_section(profile, root)
                published.append([] if entity is None else [node['name'] for node in entity['mainEntity']])
        self.assertEqual(published[0], ["What are Alpha One's stats?"])
        self.assertEqual(published[1], ["What are Bravo Two's stats?"])
        self.assertEqual(published[2], [])

    def test_aja_wilson_related_file_is_held(self):
        profile = copy.deepcopy(P)
        profile['slug'] = 'aja-wilson'
        profile['player'] = {**P['player'], 'first_name': "A'ja", 'last_name': 'Wilson'}
        with tempfile.TemporaryDirectory() as folder:
            root = self._write_related(Path(folder), 'aja-wilson', [
                {'query': "What are A'ja Wilson's stats?", 'impressions': 10, 'clicks': 1},
            ])
            html, entity = b.faq_section(profile, root)
        self.assertEqual(html, '')
        self.assertIsNone(entity)

    def test_aja_wilson_template_queries_stay_unpublished(self):
        root = ROOT.parent
        profile = json.loads((root / 'data/wnba/players/aja-wilson.json').read_text())
        self.assertEqual(
            b.answer_related_query(profile, "How many years has A'ja Wilson been in the WNBA?", root),
            "A'ja Wilson has 9 regular seasons, from 2018 to 2026.",
        )
        self.assertEqual(b.answer_related_query(profile, "How many MVPs does A'ja Wilson have?", root), '')
        self.assertEqual(b.answer_related_query(profile, "Does A'ja Wilson have kids?", root), '')
        self.assertEqual(b.answer_related_query(profile, "What is A'ja Wilson's nationality?", root), '')
        fiba = b.answer_related_query(profile, "Where can I read about A'ja Wilson and the 2026 FIBA World Cup?", root)
        self.assertIn('<a href="/news/fiba-womens-basketball-world-cup-2026/">Team USA at the 2026 Women\'s World Cup</a>', fiba)
        self.assertNotIn('on the Team USA roster', fiba)
        self.assertNotIn('balldontlie', fiba.casefold())
        self.assertIsNone(b._NOT_WIDELY_RE.search(fiba))
    def test_aja_wilson_curated_faq_file(self):
        faq_path = ROOT.parent / 'data/wnba/faq/aja-wilson.json'
        faq = json.loads(faq_path.read_text())
        self.assertEqual(faq['slug'], 'aja-wilson')
        self.assertEqual(faq['source'], 'Google search demand via OpenSEO, Oct 8, 2026')
        questions = [item['question'] for item in faq['items']]
        self.assertEqual(questions, [
            "What are A'ja Wilson's stats?",
            "Does A'ja Wilson have a signature shoe?",
            "Who is A'ja Wilson engaged to?",
            "What awards has A'ja Wilson won?",
            "How tall is A'ja Wilson?",
            "How much does A'ja Wilson make?",
            "How old is A'ja Wilson?",
            "How many championships does A'ja Wilson have?",
            "Who is A'ja Wilson?",
            "Where is A'ja Wilson from?",
            "What team does A'ja Wilson play for?",
            "Who are A'ja Wilson's teammates?",
            "How does A'ja Wilson compare to Caitlin Clark?",
            "How much does A'ja Wilson weigh?",
            "Who is A'ja Wilson's brother?",
        ])
        profile = json.loads((ROOT.parent / 'data/wnba/players/aja-wilson.json').read_text())
        html, entity = b.faq_section(profile)
        self.assertEqual(len(entity['mainEntity']), len(faq['items']))
        self.assertEqual([q['name'] for q in entity['mainEntity']], questions)
        for item, node in zip(faq['items'], entity['mainEntity']):
            if not b.faq_stat_kind(item['question']):
                self.assertEqual(node['acceptedAnswer']['text'], item['answer'])
        b.assert_faq_matches_tables(profile, [
            (node['name'], node['acceptedAnswer']['text']) for node in entity['mainEntity']
        ])
        self.assertIn('How tall is A&#x27;ja Wilson?', html)
        self.assertIn('What are A&#x27;ja Wilson&#x27;s stats?', html)
        self.assertIn('Who is A&#x27;ja Wilson engaged to?', html)
        answers = {node['name']: node['acceptedAnswer']['text'] for node in entity['mainEntity']}
        self.assertEqual(
            answers["What are A'ja Wilson's stats?"],
            "In the 2026 regular season, A'ja Wilson averaged 26.2 points, 9.4 rebounds, and 3.2 assists in 41 games for the Las Vegas Aces.",
        )
        self.assertIn('Bam Adebayo', answers["Who is A'ja Wilson engaged to?"])
        self.assertIn('engaged', answers["Who is A'ja Wilson engaged to?"].casefold())
        self.assertIn('not married', answers["Who is A'ja Wilson engaged to?"])
        self.assertNotIn('due', answers["Who is A'ja Wilson engaged to?"].casefold())
        self.assertIn('five WNBA MVP', answers["What awards has A'ja Wilson won?"])
        self.assertIn('9 regular seasons', answers["What team does A'ja Wilson play for?"])
        self.assertIn('22.3 points', answers["How does A'ja Wilson compare to Caitlin Clark?"])
        for dropped in ('playing tonight', 'net worth', 'wingspan', 'tattoo', 'injured', 'last game'):
            self.assertNotIn(dropped, ' '.join(questions).casefold())
        self.assertNotIn('target="_blank"', html[html.find('id="faq"'):html.find('id="sources"')])
        self.assertNotIn('regular-season averages', html)
        self.assertNotIn('google_keyword', html)
        self.assertNotIn('\u2014', faq_path.read_text())
        self.assertNotIn('\u2014', html)
        answers = ' '.join(item['answer'] for item in faq['items'])
        for banned in ('imported log', 'imported window', 'BALLDONTLIE', 'tracked on Full Court Buckets', "in our imported"):
            self.assertNotIn(banned, answers)
            self.assertNotIn(banned, html)

    def test_search_faqs_are_one_curated_section(self):
        root = ROOT.parent
        self.assertEqual(len(b.SEARCH_FAQ_SLUGS), 308)
        self.assertTrue(b.SEARCH_FAQ_SLUGS <= b.CURATED_FAQ_SLUGS)
        self.assertTrue(b.SEARCH_FAQ_SLUGS <= b.RELATED_SEARCH_HOLD)
        october_9 = {
            'becky-hammon', 'chelsea-gray', 'gabby-williams', 'jackie-young', 'liz-cambage',
            'diana-taurasi', 'marina-mabrey', 'sonia-citron', 'chennedy-carter', 'dewanna-bonner',
        }
        october_10 = {
            'gabriela-jaquez', 'lexie-brown', 'maya-moore', 'raven-johnson', 'allisha-gray',
            'arike-ogunbowale', 'kamilla-cardoso', 'kayla-mcbride', 'kiki-rice', 'nneka-ogwumike',
        }
        october_11 = {
            'rhyne-howard', 'shakira-austin', 'veronica-burton', 'dearica-hamby', 'jonquel-jones',
            'kahleah-copper', 'jewell-loyd', 'kiki-iriafen', 'nalyssa-smith', 'natasha-howard',
        }
        october_12 = {
            'natisha-hiedeman', 'rae-burrell', 'alanna-smith', 'awa-fam', 'bridget-carleton',
            'carla-leite', 'chiney-ogwumike', 'dominique-malonga', 'kara-braxton', 'monique-billings',
        }
        october_13 = {
            'deja-kelly', 'han-xu', 'isabelle-harrison', 'kaitlyn-chen', 'odyssey-sims',
            'aaliyah-nye', 'alysha-clark', 'aneesah-morrow', 'elena-delle-donne', 'emily-engstler',
        }
        self.assertTrue(october_9 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_10 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_11 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_12 <= b.SEARCH_FAQ_SLUGS)
        october_19 = {
            'georgia-amoore', 'gianna-kneepkens', 'jacy-sheldon', 'jordin-canada', 'justine-pissott',
            'madina-okot', 'makayla-timpson', 'marine-johannes', 'marta-suarez', 'rori-harmon',
        }
        october_20 = {
            'sarah-ashlee-barker', 'taniya-latson', 'aaliyah-edwards', 'brittney-sykes', 'chloe-bibby',
            'cotie-mcmahon', 'courtney-vandersloot', 'dana-evans', 'erica-wheeler', 'kara-lawson',
        }
        october_21 = {
            'kayla-thornton', 'layshia-clarendon', 'li-yueru', 'maddy-westbeld', 'naz-hillmon',
            'nyara-sabally', 'renee-montgomery', 'saniya-rivers', 'tamika-catchings', 'tiffany-hayes',
        }
        october_22 = {
            'angela-dugalic', 'awak-kuier', 'brianna-turner', 'charlisse-leger-walker', 'grace-vanslooten',
            'myisha-hines-allen', 'olivia-nelson-ododa', 'sydney-colson', 'tina-charles', 'ariel-atkins',
        }
        october_23 = {
            'brionna-jones', 'cecilia-zandalasini', 'diamond-miller', 'glory-johnson', 'kalani-brown',
            'kiah-stokes', 'maddy-siegrist', 'michaela-onyenwere', 'raegan-beers', 'rebecca-allen',
        }
        october_24 = {
            'serah-williams', 'tayler-hill', 'tyasha-harris', 'zia-cooke', 'alissa-pili',
            'cheyenne-parker-tyus', 'damiris-dantas', 'jade-melbourne', 'julie-allemand', 'katie-lou-samuelson',
        }
        october_25 = {
            'kia-nurse', 'leonie-fiebich', 'marta-xargay', 'monique-akoa-makani', 'natasha-mack',
            'penny-taylor', 'rachel-banham', 'saylor-poffenbarger', 'stefanie-dolson', 'swin-cash',
        }
        october_26 = {
            'te-hina-paopao', 'aerial-powers', 'aziaha-james', 'betnijah-laney-hamilton', 'chamique-holdsclaw',
            'chance-gray', 'ezi-magbegor', 'haley-jones', 'jovana-nogic', 'kaila-charles',
        }
        october_27 = {
            'kierstan-bell', 'lexi-held', 'lucy-olsen', 'mai-yamamoto', 'mercedes-russell',
            'monica-wright', 'sami-whitcomb', 'temi-fagbenle', 'tiffany-mitchell', 'anneli-maley',
        }
        october_28 = {
            'azura-stevens', 'dorka-juhasz', 'holly-winterburn', 'karlie-samuelson', 'leila-lacan',
            'lindsay-whalen', 'maria-conde', 'maya-caldwell', 'shatori-walker-kimbrough', 'shay-ciezki',
        }
        october_29 = {
            'stephanie-talbot', 'sylvia-fowles', 'tea-cooper', 'tina-thompson', 'aari-mcdonald',
            'angel-mccoughtry', 'ashlon-jackson', 'cassandre-prosper', 'cheryl-ford', 'kathryn-westbeld',
        }
        october_30 = {
            'kennedy-burke', 'lauren-jackson', 'mackenzie-holmes', 'miela-sowah', 'noelle-quinn',
            'seimone-augustus', 'sug-sutton', 'teonni-key', 'aicha-coulibaly', 'anastasiia-olairi-kosu',
        }
        october_31 = {
            'aubrey-griffin', 'candice-dupree', 'emma-cechova', 'indya-nivar', 'isobel-borlase',
            'jordan-harrison', 'jordan-horston', 'katie-smith', 'laeticia-amihere', 'marine-fauthoux',
        }
        november_2 = {
            'noemie-brochant', 'nyadiew-puoch', 'raquel-carrera', 'rebekah-gardner', 'sania-feagin',
            'taina-mair', 'teaira-mccowan', 'elizabeth-kitley', 'emma-meesseman', 'grace-berger',
        }
        november_3 = {
            'iliana-rupert', 'jj-quinerly', 'julie-vanloo', 'kara-dunn', 'kiana-williams',
            'lindsey-harding', 'nell-angloma', 'shey-peddy', 'sika-kone', 'theresa-plaisance',
        }
        november_4 = {
            'allie-quigley', 'antonia-delaere', 'diamond-deshields', 'frieda-buhner', 'jaylyn-sherrod',
            'juste-jocyte', 'laura-juskaite', 'ndjakalenga-mwenentanda', 'rebekkah-brunson', 'teja-oblak',
        }
        november_5 = {
            'tonie-morgan', 'amy-okonkwo', 'bria-hartley', 'briann-january', 'cappie-pondexter',
            'charli-collier', 'ivory-latta', 'kristi-toliver', 'shyanne-sellers', 'tamera-young',
        }
        november_6 = {
            'taylor-thierry', 'valeriane-ayayi', 'ashten-prechtel', 'crystal-dangerfield', 'didi-richards',
            'liatu-king', 'maria-kliundikova', 'rayah-marshall', 'shoni-schimmel', 'ticha-penicheiro',
        }
        # Nov 7 batch: kathleen-doyle, megan-walker and peyton-williams reuse the Nov 6 pull.
        november_7_reused = {'kathleen-doyle', 'megan-walker', 'peyton-williams'}
        november_7 = {
            'alana-beard', 'celeste-taylor', 'costanza-verona', 'courtney-paris', 'jaelyn-brown',
            'kyara-linskens', 'lindsay-allen',
        }
        # Nov 8 batch: asia taylor backfilled.
        november_8 = {
            'ruth-riley', 'sevgi-uzun', 'shannon-bobbitt', 'candice-wiggins', 'destanni-henderson',
            'kitija-laksa', 'moriah-jefferson', 'tanisha-wright', 'victoria-vivians', 'asia-taylor',
        }
        # Nov 8b: Hodges and Harris backfill. Low-volume player searches count.
        # Family, relationship, salary, net worth, and other-person queries dropped.
        november_8b = {'roneeka-hodges', 'amber-harris'}
        # Nov 9 batch: camryn taylor reuses her Nov 8 pull. Low-volume player searches
        # count, plus Google autocomplete where OpenSEO had too few player searches.
        november_9 = {
            'christyn-williams', 'imani-mcgee-stafford', 'jihyun-park', 'kristy-wallace',
            'michelle-campbell',
        }
        november_9_autocomplete = {
            'danielle-adams', 'janel-mccarville', 'karima-christmas-kelly', 'quionche-carter',
        }
        november_9_reused = {'camryn-taylor'}
        # Nov 10 batch: low-volume player searches count, plus Google autocomplete where
        # OpenSEO had too few player searches. Alex Montgomery and Allison Hightower
        # name searches are mostly other people, so one player FAQ each.
        november_10 = {'sam-thomas', 'morgan-tuck', 'natalie-achonwa', 'alex-montgomery', 'allison-hightower'}
        november_10_autocomplete = {
            'danielle-robinson', 'delisha-milton-jones', 'emese-hof', 'mariella-fasoula', 'nicole-powell',
        }
        # Nov 11 batch: same low-volume rule. Tan White's OpenSEO pull returned no
        # searches about her (all "tan and white" colors and dogs), so her questions
        # come from Google autocomplete only.
        november_11 = {
            'dulcy-fankam-mendjiadeu', 'erica-mccall', 'latoya-sanders', 'marquesha-davis', 'chelsea-dungee',
            'crystal-bradford',
        }
        november_11_autocomplete = {'carolyn-swords', 'deanna-nolan', 'li-meng', 'tan-white'}
        self.assertTrue(october_13 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_19 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_20 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_21 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_22 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_23 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_24 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_25 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_26 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_27 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_28 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_29 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_30 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(october_31 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_2 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_3 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_4 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_5 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_6 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_7 | november_7_reused <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_8 <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_8b <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_9 | november_9_autocomplete | november_9_reused <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_10 | november_10_autocomplete <= b.SEARCH_FAQ_SLUGS)
        self.assertTrue(november_11 | november_11_autocomplete <= b.SEARCH_FAQ_SLUGS)
        exact_counts = {'roneeka-hodges': 2, 'amber-harris': 3}
        for slug in sorted(b.SEARCH_FAQ_SLUGS):
            faq_path = root / 'data/wnba/faq' / f'{slug}.json'
            faq = json.loads(faq_path.read_text(encoding='utf-8'))
            self.assertEqual(faq['slug'], slug)
            if slug in exact_counts:
                self.assertEqual(len(faq['items']), exact_counts[slug], slug)
            if slug in november_11:
                expected_source = 'Google search demand via OpenSEO, Nov 11, 2026'
            elif slug in november_11_autocomplete:
                expected_source = 'Google search demand via OpenSEO + Google autocomplete, Nov 11, 2026'
            elif slug in november_10:
                expected_source = 'Google search demand via OpenSEO, Nov 10, 2026'
            elif slug in november_10_autocomplete:
                expected_source = 'Google search demand via OpenSEO + Google autocomplete, Nov 10, 2026'
            elif slug in november_9:
                expected_source = 'Google search demand via OpenSEO, Nov 9, 2026'
            elif slug in november_9_autocomplete:
                expected_source = 'Google search demand via OpenSEO + Google autocomplete, Nov 9, 2026'
            elif slug in november_9_reused:
                expected_source = 'Google search demand via OpenSEO, Nov 8, 2026'
            elif slug in november_8b:
                expected_source = 'Google search demand via OpenSEO + Google autocomplete, Nov 8, 2026'
            elif slug in november_8:
                expected_source = 'Google search demand via OpenSEO, Nov 8, 2026'
            elif slug in november_7:
                expected_source = 'Google search demand via OpenSEO, Nov 7, 2026'
            elif slug in november_6 or slug in november_7_reused:
                expected_source = 'Google search demand via OpenSEO, Nov 6, 2026'
            elif slug in november_5:
                expected_source = 'Google search demand via OpenSEO, Nov 5, 2026'
            elif slug in november_4:
                expected_source = 'Google search demand via OpenSEO, Nov 4, 2026'
            elif slug in november_3:
                expected_source = 'Google search demand via OpenSEO, Nov 3, 2026'
            elif slug in november_2:
                expected_source = 'Google search demand via OpenSEO, Nov 2, 2026'
            elif slug in october_31:
                expected_source = 'Google search demand via OpenSEO, Oct 31, 2026'
            elif slug in october_30:
                expected_source = 'Google search demand via OpenSEO, Oct 30, 2026'
            elif slug in october_29:
                expected_source = 'Google search demand via OpenSEO, Oct 29, 2026'
            elif slug in october_28:
                expected_source = 'Google search demand via OpenSEO, Oct 28, 2026'
            elif slug in october_27:
                expected_source = 'Google search demand via OpenSEO, Oct 27, 2026'
            elif slug in october_26:
                expected_source = 'Google search demand via OpenSEO, Oct 26, 2026'
            elif slug in october_25:
                expected_source = 'Google search demand via OpenSEO, Oct 25, 2026'
            elif slug in october_24:
                expected_source = 'Google search demand via OpenSEO, Oct 24, 2026'
            elif slug in october_23:
                expected_source = 'Google search demand via OpenSEO, Oct 23, 2026'
            elif slug in october_22:
                expected_source = 'Google search demand via OpenSEO, Oct 22, 2026'
            elif slug in october_21:
                expected_source = 'Google search demand via OpenSEO, Oct 21, 2026'
            elif slug in october_20:
                expected_source = 'Google search demand via OpenSEO, Oct 20, 2026'
            elif slug in october_19:
                expected_source = 'Google search demand via OpenSEO, Oct 19, 2026'
            elif slug in october_13:
                expected_source = 'Google search demand via OpenSEO, Oct 13, 2026'
            elif slug in october_12:
                expected_source = 'Google search demand via OpenSEO, Oct 12, 2026'
            elif slug in october_11:
                expected_source = 'Google search demand via OpenSEO, Oct 11, 2026'
            elif slug in october_10:
                expected_source = 'Google search demand via OpenSEO, Oct 10, 2026'
            elif slug in october_9:
                expected_source = 'Google search demand via OpenSEO, Oct 9, 2026'
            else:
                expected_source = 'Google search demand via OpenSEO, Oct 8, 2026'
            self.assertEqual(faq['source'], expected_source)
            # Natasha's sister query was folded into the related answer.
            # Dominique and Monique stop at 9: the leftover queries are unconfirmed
            # relationships, pay, or measurements the sources do not list.
            # Kara's searchable facts are the death, her family, and a short WNBA career.
            # Deja Kelly has no regular-season average. The remaining queries are
            # unverified relationships, family names, or other people.
            # Han Xu's leftover queries are family, medical, pay, or other people.
            # Draft details are folded into the team answer.
            # Ta'Niya Latson's name searches are almost all other people. Only her
            # college, age, and high school queries are about her.
            # Oct 21: the rest of these players' searches are relationships, family,
            # pay, injuries, or other people, so their sets stop below 10.
            # Oct 22: same for these players; Tina Charles's name searches are
            # mostly the singer, and Brianna Turner's include other people.
            # Oct 23: same; Rebecca Allen's name searches are mostly other people,
            # and Raegan Beers's leftovers are family, pay, or NIL.
            # Oct 24: same; Tayler Hill and Cheyenne Parker-Tyus have few searches
            # about them that are not relationships, pay, or other people.
            # Oct 25: same; Monique Akoa Makani's and Natasha Mack's other searches
            # are relationships or pay, and Leonie Fiebich's are mostly relationships.
            # Oct 26: same; these players' other searches are relationships, family,
            # pay, injuries, other people, or facts no official source confirms.
            # Oct 27: same; Tiffany Mitchell's and Monica Wright's name searches are
            # mostly other people, and the rest are relationships, family, or pay.
            # Oct 28: same; Maria Conde's name searches are mostly other people, and
            # most of the rest for this batch are relationships, family, pay, or injuries.
            # Oct 29: same; most dropped searches are relationships, family, net worth,
            # pay, or other people who share the name.
            # Oct 30: same; Lauren Jackson's name searches are mostly other people,
            # and unconfirmed family links (Coulibaly, Kosu) were dropped.
            # Oct 31: same; Katie Smith's and Jordan Harrison's name searches are
            # mostly other people, and Candice Dupree's are mostly relationships.
            # Nov 2: same; Stephanie Jones was skipped because her name searches are
            # other people, and most dropped searches here are relationships or family.
            # Nov 4: same; Jasmine Thomas was skipped because her name searches are
            # mostly other people, and Frieda Buhner has only three searches.
            # Nov 5: alexis jones and ashley walker skipped (mostly other people).
            # Nov 6: kathleen doyle, megan walker and peyton williams deferred (name
            # searches mostly other people); Maria Kliundikova has few non-personal searches.
            # Nov 7: kathleen doyle, megan walker and peyton williams reused (only their
            # player searches kept; most of their name searches are other people). Lindsay
            # Allen's name searches are mostly other people too.
            # Nov 8: asia taylor has only two searches about her, and most dropped
            # searches are relationships or pay.
            # Nov 8b: roneeka hodges and amber harris backfilled. Low-volume player
            # searches count. Family, relationship, salary, net worth, the Omaha case,
            # and other-person queries were dropped, so Hodges stops at 2 and Harris at 3.
            # Nov 9: most of these players' name searches are other people (Danielle
            # Adams, Michelle Campbell) or relationships and family (Karima
            # Christmas-Kelly, Janel McCarville), so only the player searches remain.
            # Nov 10: Alex Montgomery and Allison Hightower name searches are mostly
            # other people (Allison Hightower is also a House of the Dragon character).
            # Nov 11: Deanna Nolan's dunk and height searches were dropped (no solid
            # source / sources disagree); Tan White's questions come from autocomplete.
            if slug in {'deanna-nolan', 'dulcy-fankam-mendjiadeu', 'erica-mccall', 'latoya-sanders',
                        'tan-white', 'crystal-bradford'}:
                minimum = 3
            elif slug in {'carolyn-swords', 'li-meng', 'marquesha-davis'}:
                minimum = 4
            elif slug in {'chelsea-dungee'}:
                minimum = 6
            elif slug in {'alex-montgomery', 'allison-hightower'}:
                minimum = 1
            elif slug in {'nicole-powell'}:
                minimum = 3
            elif slug in {'danielle-robinson', 'emese-hof', 'morgan-tuck'}:
                minimum = 4
            elif slug in {'sam-thomas', 'delisha-milton-jones', 'mariella-fasoula'}:
                minimum = 5
            elif slug in {'natalie-achonwa'}:
                minimum = 7
            elif slug in {'karima-christmas-kelly', 'michelle-campbell'}:
                minimum = 1
            elif slug in {'danielle-adams', 'quionche-carter'}:
                minimum = 2
            elif slug in {'jihyun-park'}:
                minimum = 3
            elif slug in {'camryn-taylor'}:
                minimum = 4
            elif slug in {'janel-mccarville'}:
                minimum = 5
            elif slug in {'imani-mcgee-stafford', 'kristy-wallace'}:
                minimum = 6
            elif slug in {'christyn-williams'}:
                minimum = 7
            elif slug in {'asia-taylor', 'roneeka-hodges'}:
                minimum = 2
            elif slug == 'amber-harris':
                minimum = 3
            elif slug in {'shannon-bobbitt', 'candice-wiggins', 'kitija-laksa'}:
                minimum = 5
            elif slug in {'sevgi-uzun', 'destanni-henderson', 'tanisha-wright'}:
                minimum = 6
            elif slug in {'ruth-riley', 'moriah-jefferson'}:
                minimum = 7
            elif slug in {'victoria-vivians'}:
                minimum = 8
            elif slug in {'kathleen-doyle'}:
                minimum = 2
            elif slug in {'costanza-verona', 'jaelyn-brown'}:
                minimum = 3
            elif slug in {'peyton-williams', 'courtney-paris', 'lindsay-allen'}:
                minimum = 4
            elif slug in {'kyara-linskens'}:
                minimum = 6
            elif slug in {'megan-walker'}:
                minimum = 7
            elif slug in {'celeste-taylor'}:
                minimum = 8
            elif slug in {'alana-beard'}:
                minimum = 9
            elif slug in {'maria-kliundikova'}:
                minimum = 4
            elif slug in {'valeriane-ayayi'}:
                minimum = 5
            elif slug in {'taylor-thierry', 'liatu-king'}:
                minimum = 6
            elif slug in {'crystal-dangerfield', 'didi-richards', 'ticha-penicheiro'}:
                minimum = 7
            elif slug in {'ashten-prechtel', 'rayah-marshall'}:
                minimum = 8
            elif slug in {'shoni-schimmel'}:
                minimum = 9
            elif slug in {'tonie-morgan'}:
                minimum = 4
            elif slug in {'briann-january'}:
                minimum = 5
            elif slug in {'amy-okonkwo', 'bria-hartley', 'charli-collier', 'ivory-latta', 'tamera-young'}:
                minimum = 6
            elif slug in {'cappie-pondexter', 'kristi-toliver', 'shyanne-sellers'}:
                minimum = 7
            elif slug in {'frieda-buhner'}:
                minimum = 2
            elif slug in {'laura-juskaite'}:
                minimum = 3
            elif slug in {'teja-oblak'}:
                minimum = 4
            elif slug in {'antonia-delaere', 'juste-jocyte', 'rebekkah-brunson'}:
                minimum = 5
            elif slug in {'diamond-deshields', 'ndjakalenga-mwenentanda'}:
                minimum = 6
            elif slug in {'jaylyn-sherrod'}:
                minimum = 7
            elif slug in {'allie-quigley'}:
                minimum = 8
            # Nov 3: same; Jolene Anderson was skipped because her name searches are
            # mostly an actress, and Sika Kone has only three searches, one of them salary.
            elif slug in {'sika-kone'}:
                minimum = 2
            elif slug in {'kiana-williams'}:
                minimum = 3
            elif slug in {'nell-angloma'}:
                minimum = 4
            elif slug in {'kara-dunn', 'lindsey-harding'}:
                minimum = 5
            elif slug in {'jj-quinerly', 'julie-vanloo', 'theresa-plaisance'}:
                minimum = 6
            elif slug in {'iliana-rupert', 'shey-peddy'}:
                minimum = 7
            elif slug in {'noemie-brochant'}:
                minimum = 2
            elif slug in {'nyadiew-puoch', 'raquel-carrera'}:
                minimum = 4
            elif slug in {'rebekah-gardner', 'taina-mair'}:
                minimum = 5
            elif slug in {'teaira-mccowan', 'elizabeth-kitley', 'grace-berger'}:
                minimum = 6
            elif slug in {'sania-feagin'}:
                minimum = 7
            elif slug in {'emma-meesseman'}:
                minimum = 8
            elif slug in {'marine-fauthoux'}:
                minimum = 3
            elif slug in {'emma-cechova', 'katie-smith'}:
                minimum = 4
            elif slug in {'indya-nivar', 'isobel-borlase'}:
                minimum = 5
            elif slug in {'aubrey-griffin', 'candice-dupree', 'jordan-harrison', 'jordan-horston'}:
                minimum = 6
            elif slug in {'laeticia-amihere'}:
                minimum = 7
            elif slug in {'anastasiia-olairi-kosu'}:
                minimum = 2
            elif slug in {'aicha-coulibaly'}:
                minimum = 4
            elif slug in {'kennedy-burke', 'miela-sowah', 'sug-sutton'}:
                minimum = 5
            elif slug in {'lauren-jackson', 'mackenzie-holmes', 'noelle-quinn', 'teonni-key'}:
                minimum = 6
            elif slug in {'seimone-augustus'}:
                minimum = 9
            elif slug in {'cheryl-ford'}:
                minimum = 4
            elif slug in {'stephanie-talbot'}:
                minimum = 5
            elif slug in {'tea-cooper', 'tina-thompson', 'aari-mcdonald', 'angel-mccoughtry', 'ashlon-jackson', 'cassandre-prosper'}:
                minimum = 6
            elif slug in {'kathryn-westbeld'}:
                minimum = 8
            elif slug in {'sylvia-fowles'}:
                minimum = 10
            elif slug in {'maria-conde'}:
                minimum = 2
            elif slug in {'leila-lacan', 'maya-caldwell'}:
                minimum = 4
            elif slug in {'holly-winterburn'}:
                minimum = 5
            elif slug in {'shatori-walker-kimbrough', 'shay-ciezki'}:
                minimum = 6
            elif slug in {'azura-stevens', 'dorka-juhasz', 'karlie-samuelson', 'lindsay-whalen'}:
                minimum = 8
            elif slug in {'tiffany-mitchell'}:
                minimum = 3
            elif slug in {'mai-yamamoto', 'mercedes-russell', 'monica-wright', 'anneli-maley'}:
                minimum = 5
            elif slug in {'lexi-held', 'temi-fagbenle'}:
                minimum = 6
            elif slug in {'kierstan-bell', 'lucy-olsen'}:
                minimum = 8
            elif slug in {'sami-whitcomb'}:
                minimum = 9
            elif slug in {'betnijah-laney-hamilton', 'chance-gray', 'kaila-charles'}:
                minimum = 5
            elif slug in {'aziaha-james', 'haley-jones', 'jovana-nogic'}:
                minimum = 6
            elif slug in {'te-hina-paopao', 'ezi-magbegor'}:
                minimum = 7
            elif slug in {'aerial-powers'}:
                minimum = 8
            elif slug in {'chamique-holdsclaw'}:
                minimum = 9
            elif slug == 'taniya-latson':
                minimum = 3
            elif slug in {'monique-akoa-makani', 'natasha-mack'}:
                minimum = 5
            elif slug in {'leonie-fiebich', 'saylor-poffenbarger'}:
                minimum = 7
            elif slug in {'marta-xargay', 'stefanie-dolson'}:
                minimum = 8
            elif slug in {'penny-taylor'}:
                minimum = 9
            elif slug in {'cheyenne-parker-tyus'}:
                minimum = 3
            elif slug in {'tayler-hill'}:
                minimum = 4
            elif slug in {'damiris-dantas'}:
                minimum = 5
            elif slug in {'zia-cooke', 'alissa-pili', 'julie-allemand'}:
                minimum = 8
            elif slug in {'serah-williams', 'jade-melbourne'}:
                minimum = 9
            elif slug in {'raegan-beers', 'rebecca-allen'}:
                minimum = 6
            elif slug in {'brionna-jones', 'cecilia-zandalasini'}:
                minimum = 7
            elif slug in {'glory-johnson'}:
                minimum = 8
            elif slug in {'kalani-brown', 'kiah-stokes'}:
                minimum = 9
            elif slug in {'brianna-turner'}:
                minimum = 6
            elif slug in {'angela-dugalic', 'grace-vanslooten'}:
                minimum = 7
            elif slug in {'charlisse-leger-walker', 'olivia-nelson-ododa', 'ariel-atkins'}:
                minimum = 8
            elif slug in {'awak-kuier', 'sydney-colson', 'tina-charles'}:
                minimum = 9
            elif slug in {'saniya-rivers'}:
                minimum = 7
            elif slug in {'tiffany-hayes'}:
                minimum = 8
            elif slug in {'layshia-clarendon', 'li-yueru', 'maddy-westbeld', 'naz-hillmon', 'nyara-sabally'}:
                minimum = 9
            elif slug in {'kara-braxton', 'deja-kelly'}:
                minimum = 5
            elif slug == 'han-xu':
                minimum = 8
            elif slug in {'natasha-howard', 'dominique-malonga', 'monique-billings'}:
                minimum = 9
            else:
                minimum = 10
            self.assertGreaterEqual(len(faq['items']), minimum, slug)
            self.assertLessEqual(len(faq['items']), 15, slug)
            raw = faq_path.read_text(encoding='utf-8')
            self.assertNotIn('\u2014', raw, slug)
            self.assertNotIn('\u2013', raw, slug)
            self.assertNotIn('balldontlie', raw.casefold(), slug)
            questions = [item['question'] for item in faq['items']]
            self.assertNotIn('net worth', ' '.join(questions).casefold(), slug)
            profile = json.loads((root / 'data/wnba/players' / f'{slug}.json').read_text(encoding='utf-8'))
            html_text, entity = b.faq_section(profile, root)
            self.assertIn('Player FAQ', html_text, slug)
            self.assertIn('Frequently asked questions', html_text, slug)
            self.assertNotIn('Related searches', html_text, slug)
            self.assertEqual([node['name'] for node in entity['mainEntity']], questions, slug)
            visible = re.findall(r'<div class="faq-item"><h3>(.*?)</h3><p>(.*?)</p></div>', html_text)
            for (question, answer), node in zip(visible, entity['mainEntity']):
                self.assertEqual(html.unescape(question), node['name'], slug)
                self.assertEqual(html.unescape(answer), node['acceptedAnswer']['text'], slug)
            joined = ' '.join(node['acceptedAnswer']['text'] for node in entity['mainEntity'])
            self.assertNotIn('balldontlie', joined.casefold(), slug)
            self.assertIsNone(b._NOT_WIDELY_RE.search(joined), slug)
            self.assertNotIn('highlighted in the regular-season table', joined, slug)
            file_answers = {item['question']: item['answer'] for item in faq['items']}
            for node in entity['mainEntity']:
                self.assertEqual(file_answers[node['name']], node['acceptedAnswer']['text'], slug)
        plum = json.loads((root / 'data/wnba/players/kelsey-plum.json').read_text(encoding='utf-8'))
        _html, entity = b.faq_section(plum, root)
        answers = {node['name']: node['acceptedAnswer']['text'] for node in entity['mainEntity']}
        self.assertEqual(
            answers["What are Kelsey Plum's stats?"],
            "Kelsey Plum's latest season is listed by team, not as one combined average.",
        )
        self.assertNotIn('23.9', answers["What are Kelsey Plum's stats?"])
        self.assertIn('23.9 points', answers['What did Kelsey Plum average for each team in 2026?'])
        self.assertIn('15.8 points', answers['What did Kelsey Plum average for each team in 2026?'])
        self.assertIn('No current partner has been publicly confirmed.', answers['Is Kelsey Plum married?'])
        self.assertNotIn('opened for this page', answers['Is Kelsey Plum married?'])
        azzi = json.loads((root / 'data/wnba/players/azzi-fudd.json').read_text(encoding='utf-8'))
        _html, azzi_entity = b.faq_section(azzi, root)
        azzi_age = next(node['acceptedAnswer']['text'] for node in azzi_entity['mainEntity'] if node['name'].startswith('How old'))
        self.assertEqual(azzi_age, 'Azzi Fudd was born November 11, 2002.')
        october_birthdays = (
            'lauren-betts', 'sue-bird', 'brittney-griner', 'paige-bueckers',
            'chelsea-gray', 'sonia-citron',
        )
        for slug in october_birthdays:
            profile = json.loads((root / 'data/wnba/players' / f'{slug}.json').read_text(encoding='utf-8'))
            _html, entity = b.faq_section(profile, root)
            age = next(node['acceptedAnswer']['text'] for node in entity['mainEntity'] if node['name'].startswith('How old'))
            self.assertNotIn('As of October', age, slug)
            self.assertNotRegex(age, r'\bshe is \d+', slug)
        for slug in ('sue-bird', 'candace-parker', 'becky-hammon', 'liz-cambage', 'diana-taurasi', 'chennedy-carter'):
            profile = json.loads((root / 'data/wnba/players' / f'{slug}.json').read_text(encoding='utf-8'))
            page = b.profile_page(profile, root, menu=[])
            self.assertIn('Inactive player', page, slug)
            self.assertIn('id="faq"', page, slug)
            self.assertEqual(page.count('id="faq"'), 1, slug)
        bonner = json.loads((root / 'data/wnba/players/dewanna-bonner.json').read_text(encoding='utf-8'))
        _html, bonner_entity = b.faq_section(bonner, root)
        bonner_answers = {node['name']: node['acceptedAnswer']['text'] for node in bonner_entity['mainEntity']}
        self.assertEqual(
            bonner_answers["What are DeWanna Bonner's stats?"],
            "DeWanna Bonner's latest season is listed by team, not as one combined average.",
        )
        self.assertIn('10.6 points', bonner_answers['What did DeWanna Bonner average for each team in 2026?'])
        self.assertIn('8.6 points', bonner_answers['What did DeWanna Bonner average for each team in 2026?'])
        self.assertIn('Alyssa Thomas', bonner_answers['Is DeWanna Bonner married?'])
        self.assertIn('engagement', bonner_answers['Is DeWanna Bonner married?'])
        self.assertIn('have not publicly announced a wedding', bonner_answers['Is DeWanna Bonner married?'])
        self.assertNotIn('wife', bonner_answers['Is DeWanna Bonner married?'].casefold())
        taurasi = json.loads((root / 'data/wnba/players/diana-taurasi.json').read_text(encoding='utf-8'))
        _html, taurasi_entity = b.faq_section(taurasi, root)
        taurasi_answers = {node['name']: node['acceptedAnswer']['text'] for node in taurasi_entity['mainEntity']}
        self.assertIn('Penny Taylor', taurasi_answers['Is Diana Taurasi married?'])
        self.assertIn('married', taurasi_answers['Is Diana Taurasi married?'].casefold())
        carter = json.loads((root / 'data/wnba/players/chennedy-carter.json').read_text(encoding='utf-8'))
        _html, carter_entity = b.faq_section(carter, root)
        carter_age = next(node['acceptedAnswer']['text'] for node in carter_entity['mainEntity'] if node['name'].startswith('How old'))
        self.assertEqual(carter_age, 'Chennedy Carter was born November 14, 1998.')

    def test_plum_and_clark_answers_come_from_page_data(self):
        root = ROOT.parent
        plum = json.loads((root / 'data/wnba/players/kelsey-plum.json').read_text())
        self.assertEqual(
            b.answer_related_query(plum, "What was Kelsey Plum's rookie year?", root),
            'The first regular-season row for Kelsey Plum is 2017. She played 31 games in that row.',
        )
        self.assertEqual(
            b.answer_related_query(plum, 'Which teams has Kelsey Plum played for?', root),
            'Kelsey Plum has played for the San Antonio Stars, Las Vegas Aces, Los Angeles Sparks and Phoenix Mercury.',
        )
        self.assertNotIn('table', b.teams_faq_answer(plum, 'Kelsey Plum').casefold())
        page = b.profile_page(plum, root)
        self.assertIn('<tr class="rookie-year" data-season="2017">', page)
        self.assertIn('How tall is Kelsey Plum?', page)
        self.assertIn('What was Kelsey Plum&#x27;s rookie year?', page)
        self.assertNotIn('kelly plum', page.casefold())
        self.assertNotIn('kelswy', page.casefold())
        self.assertNotIn('kelsea plum', page.casefold())
        self.assertIn('FAQPage', page)
        clark = json.loads((root / 'data/wnba/players/caitlin-clark.json').read_text())
        clark_faq = json.loads((root / 'data/wnba/faq/caitlin-clark.json').read_text())
        clark_html, clark_entity = b.faq_section(clark, root)
        self.assertEqual(
            [node['name'] for node in clark_entity['mainEntity']],
            [item['question'] for item in clark_faq['items']],
        )
        self.assertIn("What are Caitlin Clark's stats?", [node['name'] for node in clark_entity['mainEntity']])
        self.assertIn("How tall is Caitlin Clark?", [node['name'] for node in clark_entity['mainEntity']])
        self.assertGreaterEqual(len(clark_entity['mainEntity']), 10)
        self.assertIn('What are Caitlin Clark&#x27;s stats?', clark_html)
        self.assertEqual(
            b.answer_related_query(clark, "What is Caitlin Clark's three-point percentage?", root),
            "In the 2026 regular season, Caitlin Clark's three-point percentage is 36.1.",
        )
        self.assertEqual(
            b.answer_related_query(clark, 'How many years has Caitlin Clark been in the WNBA?', root),
            'Caitlin Clark has 3 regular seasons: 2024, 2025, and 2026.',
        )

    def test_joined_season_labels_are_not_listed_with_a_second_and(self):
        root = ROOT.parent
        cases = {
            'aneesah-morrow': 'Aneesah Morrow has played for the Connecticut Sun and Toronto Tempo.',
            'alysha-clark': (
                'Alysha Clark has played for the Seattle Storm, Washington Mystics, '
                'Las Vegas Aces and Dallas Wings.'
            ),
            'nalyssa-smith': 'NaLyssa Smith has played for the Indiana Fever, Dallas Wings and Las Vegas Aces.',
        }
        for slug, expected in cases.items():
            profile = json.loads((root / 'data/wnba/players' / f'{slug}.json').read_text(encoding='utf-8'))
            answer = b.teams_faq_answer(profile, b.player_name(profile))
            self.assertEqual(answer, expected, slug)
            self.assertNotRegex(answer, r' and .+ and ')

    def test_build_publishes_related_searches_not_the_template(self):
        items = [{'question': f'Q{i}?', 'answer': f'There is no widely reported answer {i}.'} for i in range(12)]
        queries = [
            {'query': "What are Example Player's stats?", 'clicks': 3, 'impressions': 30, 'question_like': True},
            {'query': 'Does Example Player have kids?', 'clicks': 2, 'impressions': 20, 'question_like': True},
        ]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            setup(root)
            self._write_faq(root, 'example-player', items)
            self._write_related(root, 'example-player', queries)
            self.assertEqual(b.build(root), 1)
            page = (root / 'wnba/example-player/index.html').read_text()
            self.assertEqual(page.count('class="faq-item"'), 1)
            self.assertEqual(page.count('"@type": "Question"'), 1)
            self.assertIn("What are Example Player&#x27;s stats?", page)
            self.assertNotIn('have kids', page.casefold())
            self.assertNotIn('no widely', page.casefold())
            sources = page.find('id="sources"')
            faq = page.find('id="faq"')
            archive = page.find('archive-band')
            self.assertGreater(sources, faq)
            self.assertGreater(archive, sources)

    def test_answer_summary_uses_only_real_numbers(self):
        text = b.answer_summary(P)
        self.assertEqual(
            text,
            'Example Player is a guard for the Example Team. In the 2026 season she averaged 12.3 points, 4.5 rebounds and 6.7 assists in 10 games.',
        )
        self.assertNotIn('\u2014', text)
        self.assertNotIn('\u2013', text)
        for banned in ('dataset', 'feed', 'imported', 'provider', 'snapshot', 'api'):
            self.assertNotIn(banned, text.lower())
        missing = copy.deepcopy(P)
        missing['season_stats'][0]['pts'] = None
        missing['season_stats'][0]['reb'] = None
        partial = b.answer_summary(missing)
        self.assertIn('6.7 assists', partial)
        self.assertIn('in 10 games', partial)
        self.assertNotIn('points', partial)
        self.assertNotIn('rebounds', partial)
        self.assertNotIn('0.0', partial)
        self.assertNotIn('0 assists', partial)
        self.assertNotIn('\u2014', partial)
        empty = copy.deepcopy(P)
        empty['season_stats'] = []
        empty['active_in_provider_feed'] = False
        empty['current_team'] = {'id': 9, 'full_name': 'Old Team'}
        archive = b.answer_summary(empty)
        self.assertEqual(archive, 'No WNBA season is available for Example Player, a guard.')
        self.assertNotIn('averaged', archive)
        self.assertNotIn('is not on a current roster', archive)
        held_stats = copy.deepcopy(P)
        held_stats['active_in_provider_feed'] = False
        named = b.answer_summary(held_stats)
        self.assertIn('Example Player, a guard', named)
        self.assertIn('Example Team', named)
        self.assertIn('2026', named)
        self.assertNotIn('is not on a current roster', named)
        self.assertNotIn('Old Team', archive)
        self.assertNotIn('retired', archive.lower())
        self.assertNotIn('\u2014', archive)
        split = copy.deepcopy(P)
        other = copy.deepcopy(split['season_stats'][0])
        other['team'] = {'id': 2, 'full_name': 'Other Team'}
        other['pts'] = 99
        other['games_played'] = 1
        split['season_stats'].append(other)
        combined = b.answer_summary(split)
        # 123 points in 10 games plus 99 in 1 game is 222 points in 11 games, 20.2 a game.
        # The mean of the two averages would be 55.7. The sentence uses the counting totals.
        self.assertIn('averaged 20.2 points', combined)
        self.assertIn('in 11 games with the Example Team and the Other Team', combined)
        self.assertNotIn('55.7', combined)
        self.assertNotIn('99', combined)
        page = b.profile_page(P)
        self.assertIn('</h1><p class="answer-summary">', page)
        self.assertIn('Stats updated September 15, 2026.', page)
        self.assertIn('Full Court Buckets gathers its own game data and verifies it.', page)
        self.assertNotIn('balldontlie', page.casefold())
        self.assertIn('"dateModified": "2026-09-15"', page)
        self.assertNotIn('\u2014', page[page.find('class="answer-summary"'):page.find('class="hero-meta"')])
        head, body = page.split('</head>', 1)
        visible = body.split('<script', 1)[0]
        self.assertIn('<td>12.3</td>', visible)
        self.assertLess(visible.find('<table>'), visible.find('</table>'))
        self.assertIn('<td>12.3</td>', visible[visible.find('<table>'):visible.find('</table>')])
        held = copy.deepcopy(P)
        held['checked_at'] = '2026-09-29T00:02:44+00:00'
        held['stats_updated_at'] = '2026-08-02T18:00:00+00:00'
        dated = b.profile_page(held)
        lead = dated[dated.find('class="stats-updated"'):dated.find('class="hero-meta"')]
        self.assertIn('Stats updated August 2, 2026.', lead)
        self.assertNotIn('September 28, 2026', lead)
        self.assertIn('"dateModified": "2026-08-02"', dated)


    def test_directory_search_is_above_teams_and_skips_couples(self):
        index={'checked_at':'2026-10-01T07:31:00+00:00','players':[{'id':1,'slug':'example-player','name':'Example Player','current_team':{'id':1,'full_name':'Example Team'},'active_in_provider_feed':True}]}
        linking={'by_id':{1:{'id':1,'slug':'example-team','full_name':'Example Team','players':[]}}}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            couples=root/'wnba'/'couples'
            couples.mkdir(parents=True)
            (couples/'index.html').write_text('<p>couples</p>', encoding='utf-8')
            page=b.directory_page(index, linking, include_standings=False, root=root)
        profiles=page.find('profiles. Available statistics from 2008 onward.')
        search=page.find('id="player-search"')
        show=page.find('id="active-filter"')
        updated=page.find('class="muted small directory-updated"')
        grid=page.find('class="player-grid"')
        teams=page.find('id="teams"')
        main=page.split('<main', 1)[1].split('</main>', 1)[0]
        self.assertNotIn('/wnba/couples/', main)
        self.assertNotIn('Confirmed WNBA relationships', main)
        self.assertTrue(0 <= profiles < search < show < grid < teams < updated)
        self.assertLess(page.find('</h1>'), search)
        self.assertNotIn('Current rosters', page)
        self.assertIn('Find a player', page)
        self.assertIn('>Inactive players</option>', page)
        self.assertIn('An inactive player is not on a current roster.', page)
        self.assertNotIn('Archive profile', page)
        self.assertNotIn('Archive profiles', page)
        self.assertIn('hub-links', page)
        self.assertNotIn('\u2014', page[profiles:updated])
        self.assertIn('class="player-row"', page)
        self.assertIn('class="az-jump"', page)
        self.assertIn('value="true" selected', page)
        self.assertIn('Example Player · Example Team', page)
        self.assertNotIn('Historical player records', page)

    def test_directory_skips_profiles_with_no_season_stats(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            data = root / 'data' / 'wnba' / 'players'
            data.mkdir(parents=True)
            thin = {
                'slug': 'thin-player',
                'player': {'id': 2, 'first_name': 'Thin', 'last_name': 'Player'},
                'season_stats': [],
                'active_in_provider_feed': True,
            }
            (data / 'thin-player.json').write_text(json.dumps(thin), encoding='utf-8')
            (data / 'example-player.json').write_text(json.dumps(P), encoding='utf-8')
            index = {'checked_at': '2026-10-01T07:31:00+00:00', 'players': [
                {'id': 2, 'slug': 'thin-player', 'name': 'Thin Player', 'active_in_provider_feed': True, 'current_team': {'full_name': 'Example Team'}},
                {'id': 1, 'slug': 'example-player', 'name': 'Example Player', 'active_in_provider_feed': True, 'current_team': {'id': 1, 'full_name': 'Example Team'}},
            ]}
            page = b.directory_page(index, None, include_standings=False, root=root)
        self.assertNotIn('/wnba/thin-player/', page)
        self.assertIn('href="/wnba/example-player/"', page)
        self.assertIn('1 profiles. Available statistics from 2008 onward.', page)
        self.assertIn('Example Player · Example Team · 12.3 PPG', page)
        self.assertLess(page.find('id="featured-players"'), 0)

    def test_player_name_has_a_space_between_the_spans(self):
        page = b.profile_page(P)
        self.assertIn('<h1 id="player-name"><span>Example</span> <b class="gradient">Player</b></h1>', page)
        heading = page.split('id="player-name">', 1)[1].split('</h1>', 1)[0]
        import html as html_lib
        import re
        self.assertEqual(re.sub(r'<[^>]+>', '', html_lib.unescape(heading)), 'Example Player')

    def test_faq_numbers_come_from_the_stats_table_including_playoffs(self):
        profile = copy.deepcopy(P)
        profile['season_stats'][0]['pts'] = 16.4
        profile['season_stats'][0]['reb'] = 12.12
        profile['season_stats'][0]['ast'] = 2.79
        profile['season_stats'][0]['games_played'] = 43
        profile['recent_completed_games'] = [
            {
                'player_id': 1, 'date': '2026-09-21T02:00:00+00:00', 'postseason': False,
                'team': {'id': 1, 'full_name': 'Example Team'},
                'home_team': {'id': 2, 'full_name': 'Other Team'},
                'visitor_team': {'id': 1, 'full_name': 'Example Team'},
                'home_score': 80, 'away_score': 90,
                'pts': 18, 'reb': 10, 'ast': 2,
            },
            {
                'player_id': 1, 'date': '2026-09-30T23:00:00+00:00', 'postseason': True,
                'team': {'id': 1, 'full_name': 'Example Team'},
                'home_team': {'id': 2, 'full_name': 'Other Team'},
                'visitor_team': {'id': 1, 'full_name': 'Example Team'},
                'home_score': 75, 'away_score': 93,
                'pts': 15, 'reb': 7, 'ast': 2,
            },
        ]
        queries = [
            {'query': "What are Example Player's stats / points per game?", 'clicks': 8, 'impressions': 80, 'question_like': True},
            {'query': 'What did Example Player score in her last game?', 'clicks': 4, 'impressions': 40, 'question_like': True},
            {'query': 'How tall is Example Player?', 'clicks': 2, 'impressions': 20, 'question_like': True},
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = self._write_related(Path(folder), 'example-player', queries)
            html, entity = b.faq_section(profile, root)
        answers = [node['acceptedAnswer']['text'] for node in entity['mainEntity']]
        self.assertIn('16.4 points', answers[0])
        self.assertIn('12.1 rebounds', answers[0])
        self.assertIn('2.8 assists', answers[0])
        self.assertIn('in 43 games', answers[0])
        self.assertNotIn('16.6', answers[0])
        self.assertNotIn('42 games', answers[0])
        self.assertIn('Sep 30, 2026', answers[1])
        self.assertIn('Playoffs', answers[1])
        self.assertIn('15 points', answers[1])
        self.assertNotIn('September 21', answers[1])
        self.assertEqual(answers[2], 'Example Player is listed at 6\' 0".')
        self.assertEqual(entity['mainEntity'][0]['acceptedAnswer']['text'], answers[0])
        self.assertIn('16.4 points', html)
        self.assertIn('Sep 30, 2026', html)
        with self.assertRaises(b.BuildError):
            b.assert_faq_matches_tables(profile, [(queries[0]['query'], 'She averaged 16.6 points in 42 games.')])

    def test_one_tracked_game_is_singular_and_empty_stats_stay_noindex(self):
        profile = copy.deepcopy(P)
        profile['season_stats'] = []
        profile['recent_completed_games'] = [{
            'player_id': 1, 'date': '2026-09-01T03:00:00+00:00', 'postseason': False,
            'team': {'id': 1, 'full_name': 'Example Team'},
            'home_team': {'id': 1, 'full_name': 'Example Team'},
            'visitor_team': {'id': 2, 'full_name': 'Other Team'},
            'home_score': 70, 'away_score': 60,
            'pts': 4, 'reb': 1, 'ast': 0,
        }]
        queries = [{
            'query': "What are Example Player's stats / points per game?",
            'clicks': 1, 'impressions': 4, 'question_like': True,
        }]
        with tempfile.TemporaryDirectory() as folder:
            root = self._write_related(Path(folder), 'example-player', queries)
            _html, entity = b.faq_section(profile, root)
            self.assertFalse(b.player_indexable(profile, root))
        answer = entity['mainEntity'][0]['acceptedAnswer']['text']
        self.assertIn('1 tracked game', answer)
        self.assertNotIn('1 tracked games', answer)
        self.assertIn('4.0 points', answer)

    def test_archive_record_keeps_stored_facts_and_drops_filler(self):
        profile = copy.deepcopy(P)
        profile['active_in_provider_feed'] = False
        profile['current_team'] = None
        profile['player']['college'] = None
        profile['player']['weight'] = 'Iowa'
        items = [
            {'question': 'Does Example Player have kids?', 'answer': 'There is no widely reported public information that Example Player has children.'},
            {'question': "What is Example Player's nationality?", 'answer': 'No widely reported nationality is listed.'},
            {'question': 'Who is Example Player?', 'answer': 'Example Player is a former professional with a long untold story.'},
        ]
        queries = [
            {'query': 'Does Example Player have kids?', 'clicks': 3, 'impressions': 12, 'question_like': True},
            {'query': "What is Example Player's nationality?", 'clicks': 2, 'impressions': 8, 'question_like': True},
            {'query': 'How old is Example Player?', 'clicks': 1, 'impressions': 4, 'question_like': True},
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = self._write_faq(Path(folder), 'example-player', items)
            self._write_related(root, 'example-player', queries)
            html, entity = b.faq_section(profile, root)
            self.assertEqual(html, '')
            self.assertIsNone(entity)
            page = b.profile_page(profile, root)
        self.assertIn('Inactive player', page)
        self.assertNotIn('Archive profile', page)
        self.assertIn('id="career"', page)
        self.assertNotIn('Example Player is a guard and is not on a current roster.', page)
        self.assertNotIn('In the 2026 season she averaged 12.3 points, 4.5 rebounds and 6.7 assists in 10 games.', page)
        self.assertIn('12.3 points, 4.5 rebounds and 6.7 assists in 10 games', page)
        self.assertIn('Example Team in 2026', page)
        self.assertIn('<td>12.3</td>', page)
        self.assertIn('>2026</strong><span>Example Team</span>', page)
        self.assertIn('<dt>Years on record</dt><dd>2026</dd>', page)
        self.assertIn('content="index,follow,max-image-preview:large"', page)
        self.assertEqual(page.count('Full Court Buckets gathers its own game data and verifies it.'), 1)
        self.assertEqual(page.count('<h1 '), 1)
        for dropped in (
            'id="faq"', 'FAQPage', 'have kids', 'nationality', 'no widely reported',
            'untold story', 'id="sources"', 'About these numbers', 'class="ai-note"',
            'class="archive-band"', 'does not call that retirement',
            'This is not every roster move', 'Statistics since 2008',
            'not a full career total', 'The number artwork is a design element',
            'Iowa', 'balldontlie',
        ):
            self.assertNotIn(dropped, page, dropped)
        active = b.profile_page(P)
        self.assertIn('Statistics since 2008', active)
        self.assertIn('id="sources"', active)
        self.assertIn('class="ai-note"', active)
        self.assertIn('class="archive-band"', active)

    def test_published_faq_matches_angel_reese_caitlin_clark_and_yvonne_turner(self):
        root = ROOT.parent
        for slug in ('angel-reese', 'caitlin-clark'):
            profile = json.loads((root / 'data/wnba/players' / f'{slug}.json').read_text())
            html_text, entity = b.faq_section(profile, root)
            faq = json.loads((root / 'data/wnba/faq' / f'{slug}.json').read_text())
            self.assertEqual(
                [node['name'] for node in entity['mainEntity']],
                [item['question'] for item in faq['items']],
            )
            self.assertIn('Player FAQ', html_text)
            if slug == 'caitlin-clark':
                self.assertIn('22.3 points', html_text)
            else:
                self.assertIn('16.4 points', html_text)
                self.assertIn('Wendell Carter Jr.', html_text)
                self.assertIn('dating Wendell Carter Jr.', html_text)
            name = b.player_name(profile)
            season = b.answer_related_query(profile, f"What are {name}'s stats / points per game?", root)
            row = b.headline(profile)
            points = f"{b.value(row.get('pts'))} points"
            games = f"in {b.value(row.get('games_played'), True)} games"
            self.assertIn(points, season, slug)
            self.assertIn(games, season, slug)
            # The old Angel Reese FAQ said 16.6 points in 42 games. That copy must not return.
            self.assertNotIn('16.6', season)
            self.assertNotIn('in 42 games', season)
            last = b.answer_related_query(profile, f'What did {name} score in her last game?', root)
            game = b.latest_completed_game(profile)
            if last and game:
                shown = b.game_display(game)
                self.assertNotIn(shown['date'], ('', 'Not listed'), slug)
                self.assertIn(shown['date'], last, slug)
                if shown['kind'] not in ('', 'Not listed'):
                    self.assertIn(shown['kind'], last, slug)
            b.assert_faq_matches_tables(profile, [
                (f"What are {name}'s stats / points per game?", season),
                (f'What did {name} score in her last game?', last),
            ])
        turner = json.loads((root / 'data/wnba/players/yvonne-turner.json').read_text())
        html_text, entity = b.faq_section(turner, root)
        self.assertEqual(html_text, '')
        self.assertIsNone(entity)
        page = b.profile_page(turner, root, menu=[])
        self.assertNotIn('id="faq"', page)
        self.assertNotIn('FAQPage', page)
        self.assertNotIn('no widely reported', page.casefold())
        self.assertIn('Inactive player', page)
        self.assertNotIn('Archive profile', page)

    def test_build_blocks_a_season_or_games_mismatch(self):
        profile = copy.deepcopy(P)
        profile['active_in_provider_feed'] = False
        profile['current_team'] = None
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data/wnba').mkdir(parents=True)
            table = {'players': {'1': {'status': 'ok', 'stints': [
                {'season': 2026, 'season_type': 2, 'games_played': 30, 'team_slug': 'example'},
            ]}}}
            (root / 'data/wnba/season-teams.json').write_text(json.dumps(table), encoding='utf-8')
            b._SEASON_TABLES.clear()
            page = b.profile_page(profile, root, menu=[])
            with self.assertRaises(b.BuildError):
                b.require_flagged_season_gap(profile, page, root)
            self.assertIn('This record is partial.', page)
            table['players']['1']['stints'][0]['games_played'] = 10
            (root / 'data/wnba/season-teams.json').write_text(json.dumps(table), encoding='utf-8')
            b._SEASON_TABLES.clear()
            page = b.profile_page(profile, root, menu=[])
            b.require_flagged_season_gap(profile, page, root)

    def test_build_blocks_one_club_on_every_season(self):
        profile = copy.deepcopy(P)
        profile['slug'] = 'example-player'
        profile['active_in_provider_feed'] = False
        profile['current_team'] = None
        storm = {'id': 9, 'full_name': 'Seattle Storm', 'abbreviation': 'SEA', 'city': 'Seattle', 'name': 'Storm'}
        sparks = {'id': 12, 'full_name': 'Los Angeles Sparks', 'abbreviation': 'LA', 'city': 'Los Angeles', 'name': 'Sparks'}
        profile['season_stats'] = [
            {'player_id': 1, 'season': 2022, 'season_type': 2, 'team': dict(storm), 'games_played': 34, 'pts': 7.2},
            {'player_id': 1, 'season': 2026, 'season_type': 2, 'team': dict(storm), 'games_played': 10, 'pts': 3.8},
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data/wnba').mkdir(parents=True)
            table = {
                'current_teams': {'seattle-storm': storm, 'los-angeles-sparks': sparks},
                'players': {'1': {'status': 'ok', 'stints': [
                    {'season': 2022, 'season_type': 2, 'games_played': 34, 'team_slug': 'los-angeles-sparks'},
                    {'season': 2026, 'season_type': 2, 'games_played': 10, 'team_slug': 'seattle-storm'},
                ]}},
            }
            (root / 'data/wnba/season-teams.json').write_text(json.dumps(table), encoding='utf-8')
            b._SEASON_TABLES.clear()
            check = b.season_cross_check(profile, root)
            self.assertEqual(check['teams'], [2022])
            self.assertEqual(check['missing'], [])
            page = '<html></html>'
            with self.assertRaises(b.BuildError):
                b.require_flagged_season_gap(profile, page, root)

    def test_abby_bishop_shows_every_seattle_season(self):
        root = ROOT.parent
        profile = json.loads((root / 'data/wnba/players/abby-bishop.json').read_text())
        check = b.season_cross_check(profile, root)
        self.assertEqual(check['missing'], [])
        self.assertEqual(check['games'], [])
        self.assertEqual(check['extra'], [])
        self.assertTrue(check['checked'])
        regular = [row for row in profile['season_stats'] if row['season_type'] == 2]
        self.assertEqual(
            [(row['season'], row['games_played'], row['team']['full_name']) for row in sorted(regular, key=lambda row: row['season'])],
            [(2010, 16, 'Seattle Storm'), (2015, 26, 'Seattle Storm'), (2016, 13, 'Seattle Storm')],
        )
        self.assertFalse(any(row['season_type'] == 3 and row['season'] == 2015 for row in profile['season_stats']))
        page = b.profile_page(profile, root, menu=[])
        b.require_flagged_season_gap(profile, page, root)
        self.assertNotIn('This record is partial.', page)
        self.assertIn('<dt>Years on record</dt><dd>2010, 2015, 2016</dd>', page)
        self.assertNotIn('2010–2016', page)
        self.assertNotIn('2010 to 2016', b.player_description(profile, root))
        self.assertIn('Seasons on record: 2010, 2015, 2016.', b.player_description(profile, root))
        for year, games in ((2010, 16), (2015, 26), (2016, 13)):
            self.assertIn(f'data-season="{year}"', page)
            self.assertIn(f'<td>{games}</td>', page)
        self.assertIn('Seattle Storm', page)
        self.assertNotIn('data-competition="3"', page)
        self.assertNotIn('>Playoffs</', page)
        self.assertNotIn('balldontlie', page.casefold())
        self.assertNotIn('espn', page.casefold())
        self.assertEqual(page.count('Full Court Buckets gathers its own game data and verifies it.'), 1)

    def test_a_matching_season_is_not_called_partial(self):
        profile = copy.deepcopy(P)
        profile['active_in_provider_feed'] = False
        profile['current_team'] = None
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            table = {
                'players': {
                    '1': {
                        'name': 'Example Player',
                        'status': 'ok',
                        'stints': [{'season': 2026, 'season_type': 2, 'games_played': 10, 'team_slug': 'example'}],
                    }
                }
            }
            (root / 'data/wnba').mkdir(parents=True)
            (root / 'data/wnba/season-teams.json').write_text(json.dumps(table), encoding='utf-8')
            self.assertEqual(b.season_cross_check(profile, root)['missing'], [])
            self.assertEqual(b.season_cross_check(profile, root)['games'], [])
            page = b.profile_page(profile, root, menu=[])
            self.assertNotIn('This record is partial.', page)
            self.assertIn('Years on record', page)
            table['players']['1']['stints'].append(
                {'season': 2010, 'season_type': 2, 'games_played': 16, 'team_slug': 'example'}
            )
            (root / 'data/wnba/season-teams.json').write_text(json.dumps(table), encoding='utf-8')
            b._SEASON_TABLES.clear()
            page = b.profile_page(profile, root, menu=[])
            self.assertIn('do not include 2010.', page)
            self.assertNotIn('Years on record', page)
            table['players']['1']['stints'] = [
                {'season': 2026, 'season_type': 2, 'games_played': 99, 'team_slug': 'example'}
            ]
            (root / 'data/wnba/season-teams.json').write_text(json.dumps(table), encoding='utf-8')
            b._SEASON_TABLES.clear()
            disagreed = b.season_cross_check(profile, root)
            self.assertEqual(disagreed['games'], [2026])
            self.assertIn('could not be confirmed', b.partial_record_html(profile, root))

    def test_published_pages_flag_season_and_game_disagreements(self):
        root = ROOT.parent
        index = json.loads((root / 'data/wnba/players-index.json').read_text())
        problems = []
        for entry in index['players']:
            slug = entry.get('slug') or ''
            path = root / 'wnba' / slug / 'index.html'
            profile_path = root / 'data/wnba/players' / f'{slug}.json'
            if not path.is_file() or not profile_path.is_file():
                continue
            page = path.read_text(encoding='utf-8')
            if 'http-equiv="refresh"' in page:
                continue
            profile = json.loads(profile_path.read_text(encoding='utf-8'))
            check = b.season_cross_check(profile, root)
            if check['missing'] or check['games'] or check['extra'] or check['teams']:
                problems.append(slug)
            elif check['checked']:
                conflicts = b.career_summary_team_conflicts(profile, root, check.get('team_years') or {})
                if conflicts:
                    problems.append(slug + ' summary ' + ', '.join(conflicts))
            if 'This record is partial.' in page or 'class="partial-record"' in page:
                problems.append(slug + ' partial')
        self.assertEqual(problems, [])

    def test_normalized_questions_do_not_repeat_and_answers_are_not_filler(self):
        self.assertEqual(
            b.normalize_question("How old is A'ja Wilson?", "A'ja Wilson"),
            b.normalize_question('How old is Caitlin Clark?', 'Caitlin Clark'),
        )
        root = ROOT.parent
        index = json.loads((root / 'data/wnba/players-index.json').read_text())
        counts = {}
        for entry in index['players']:
            slug = entry.get('slug') or ''
            path = root / 'wnba' / slug / 'index.html'
            if not path.is_file():
                continue
            page = path.read_text(encoding='utf-8')
            if 'http-equiv="refresh"' in page:
                continue
            self.assertNotIn('balldontlie', page.casefold(), slug)
            if 'id="faq"' not in page:
                self.assertNotIn('FAQPage', page, slug)
                continue
            for question, answer in re.findall(r'<div class="faq-item"><h3>(.*?)</h3><p>(.*?)</p></div>', page):
                plain_q = html.unescape(question)
                plain_a = html.unescape(re.sub(r'<[^>]+>', '', answer))
                self.assertIsNone(b._NOT_WIDELY_RE.search(plain_a), slug)
                self.assertIsNone(b._NOT_WIDELY_RE.search(plain_q), slug)
                if slug in b.CURATED_FAQ_SLUGS:
                    continue
                key = b.normalize_question(plain_q, entry.get('name') or '')
                counts.setdefault(key, []).append(slug)
        repeats = {key: slugs for key, slugs in counts.items() if len(slugs) >= 3}
        self.assertEqual(repeats, {})

    def test_meta_mentions_playoffs_only_when_the_profile_has_them(self):
        regular = copy.deepcopy(P)
        self.assertNotIn('playoff', b.player_description(regular).casefold())
        playoffs = copy.deepcopy(P)
        playoffs['season_stats'].append({
            'player_id': 1, 'season': 2026, 'season_type': 3,
            'team': {'id': 1, 'full_name': 'Example Team'},
            'games_played': 3, 'pts': 10, 'reb': 4, 'ast': 2,
        })
        self.assertIn('regular-season and playoff records', b.player_description(playoffs))
        with tempfile.TemporaryDirectory() as folder:
            page = b.profile_page(regular, Path(folder), menu=[])
        title = html.unescape(re.search(r'<title>(.*?)</title>', page).group(1))
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1))
        webpage = next(node for node in data['@graph'] if node.get('@type') == 'WebPage')
        self.assertEqual(webpage['name'], title)
        self.assertEqual(webpage['name'], b.player_title('Example Player'))
        self.assertNotIn('Stats & Player Profile', webpage['name'])

    def test_published_descriptions_match_playoff_rows_and_titles(self):
        root = ROOT.parent
        mismatches = []
        for path in (root / 'data/wnba/players').glob('*.json'):
            profile = json.loads(path.read_text())
            slug = profile.get('slug') or path.stem
            page_path = root / 'wnba' / slug / 'index.html'
            if not page_path.is_file():
                continue
            text = page_path.read_text(encoding='utf-8')
            if 'http-equiv="refresh"' in text:
                continue
            description = html.unescape(re.search(r'name="description" content="([^"]*)"', text).group(1))
            mentions = 'playoff' in description.casefold()
            if mentions != b.player_has_playoff_stats(profile):
                mismatches.append(slug)
            title = html.unescape(re.search(r'<title>(.*?)</title>', text).group(1))
            data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', text).group(1))
            webpage = next(node for node in data['@graph'] if node.get('@type') == 'WebPage')
            if webpage.get('name') != title:
                mismatches.append(slug + ' schema name')
            if 'Stats & Player Profile' in webpage.get('name', ''):
                mismatches.append(slug + ' old schema name')
        self.assertEqual(mismatches, [])


if __name__=='__main__':unittest.main()
