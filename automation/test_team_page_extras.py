import unittest
from pathlib import Path
import build_players
import team_page_extras as tx

ROOT = Path(__file__).resolve().parents[1]


class TeamPageExtrasTests(unittest.TestCase):
    def test_traded_player_uses_line_with_this_team(self):
        profile = {'season_stats': [
            {'season': 2026, 'season_type': 2, 'team': {'id': 1}, 'pts': 5},
            {'season': 2026, 'season_type': 2, 'team': {'id': 2}, 'pts': 1},
        ]}
        self.assertEqual(build_players._season_line_2026(profile, 2)['pts'], 1)
        self.assertIsNone(build_players._season_line_2026(profile))

    def test_facts_cover_every_team_and_credit_wnba_com(self):
        facts = tx.load_facts(ROOT)
        self.assertGreaterEqual(len(facts.get('teams', facts)), 15)
        self.assertNotIn('ESPN', (ROOT / 'automation/team_page_extras.py').read_text())

    def test_faq_schema_matches_visible_questions(self):
        items = [('Who leads in points?', 'A, 20.0 per game.')]
        node = tx.faq_schema(items, 'https://fullcourtbuckets.com/wnba/teams/x/')
        self.assertEqual(node['@type'], 'FAQPage')
        self.assertEqual(node['mainEntity'][0]['name'], items[0][0])
        html = tx.faq_html(items, '2026-10-27')
        self.assertIn('data-fcb-dynamic="team-faq"', html)
        self.assertIn('Who leads in points?', html)

    def test_built_team_page_puts_roster_first_and_offers_cc0_csv(self):
        slot = {'id': 1611661313, 'slug': 'new-york-liberty', 'full_name': 'New York Liberty',
                'conference': 'Eastern', 'players': [
                    {'id': 1, 'slug': 'anneli-maley', 'name': 'Anneli Maley'},
                    {'id': 2, 'slug': 'breanna-stewart', 'name': 'Breanna Stewart'}]}
        page = build_players.team_page(slot, include_standings=True, menu=[], root=ROOT)
        body = page[page.find('<main'):]
        self.assertLess(body.find('id="roster"'), body.find('id="faq"'))
        self.assertLess(body.find('team-lead'), body.find('id="roster"'))
        self.assertIn('CC0', body)
        self.assertIn('Cite this', body)
        self.assertIn('BreadcrumbList', page)
        self.assertIn('FAQPage', page)
        self.assertIn('class="breadcrumbs"', page)


    def test_sun_header_notes_the_houston_move(self):
        fact = tx.key_fact_html({'slug': 'connecticut-sun'})
        self.assertIn('Houston Comets', fact)
        self.assertIn(tx.SUN_SALE_URL, fact)
        self.assertNotIn('\u2014', fact)
        self.assertEqual(tx.key_fact_html({'slug': 'new-york-liberty'}), '')
        stub = (
            '<main><section class="directory-header"><h1>Connecticut Sun</h1>'
            '<p class="team-lead">Lead.</p></section>'
            '<section id="roster"></section></main>'
        )
        updated = tx.apply_key_fact(stub, {'slug': 'connecticut-sun'})
        self.assertIn('class="team-key-fact"', updated)
        self.assertLess(updated.find('team-key-fact'), updated.find('id="roster"'))
        self.assertEqual(updated.count('class="team-key-fact"'), 1)
        self.assertEqual(tx.apply_key_fact(updated, {'slug': 'connecticut-sun'}).count('class="team-key-fact"'), 1)
        published = (ROOT / 'wnba' / 'teams' / 'connecticut-sun' / 'index.html').read_text(encoding='utf-8')
        start = published.find('<section class="directory-header">')
        end = published.find('</section>', start)
        header = published[start:end]
        self.assertIn('class="team-key-fact"', header)
        self.assertIn(tx.SUN_SALE_URL, header)
        self.assertLess(published.find('team-key-fact'), published.find('id="roster"'))
        self.assertNotIn('\u2014', header)

class TeamPagePhaseTwoTests(unittest.TestCase):
    def test_fallback_avatar_uses_initials(self):
        html = tx.headshot_html(ROOT, 'no-such-player-slug', 'Matilde Villa')
        self.assertIn('roster-face-fallback', html)
        self.assertIn('>MV<', html)

    def test_approved_portrait_is_a_circle_image(self):
        slug, src = next(iter(tx.portraits(ROOT).items()))
        self.assertIn(src, tx.headshot_html(ROOT, slug, 'X'))

    def test_bio_cells_leave_unknowns_blank_and_trim(self):
        self.assertEqual(tx.bio_cells({}), ['', '', '', ''])
        self.assertEqual(tx.bio_cells({'height': '6-4', 'age': 30, 'experience': 'R', 'school': '  ', 'country': 'Australia'}),
                         ['6-4', '30', 'Rookie', 'Australia'])

    def test_sparks_head_coach_job_is_vacant(self):
        slot = {'full_name': 'Los Angeles Sparks', 'slug': 'los-angeles-sparks'}
        html = tx.franchise_html(ROOT, slot)
        self.assertIn('>Vacant. <a href="/wnba/coaching-tracker/">WNBA coaching tracker</a>', html)
        self.assertNotIn('Lynne Roberts', html)
        self.assertIn('Other franchise facts as listed on', html)
        items = tx.faq_items(ROOT, slot, None, {}, 14)
        answer = dict(items)['Who is the Los Angeles Sparks head coach?']
        self.assertEqual(answer, 'The Los Angeles Sparks head coach job is vacant.')
        faq = tx.faq_html(items, '2026-11-05')
        self.assertIn('href="/wnba/coaching-tracker/"', faq)
        self.assertNotIn('Lynne Roberts', faq)
        self.assertIn('Ariana Andonian', html)
        self.assertNotIn('Reagan Pebley', html)

    def test_liberty_head_coach_job_is_vacant_and_cup_includes_2026(self):
        slot = {'full_name': 'New York Liberty', 'slug': 'new-york-liberty'}
        html = tx.franchise_html(ROOT, slot)
        self.assertIn('>Vacant. <a href="/wnba/coaching-tracker/">WNBA coaching tracker</a>', html)
        self.assertNotIn('Chris DeMarco', html)
        self.assertIn("Commissioner's Cup", html)
        self.assertIn('>2023, 2026<', html)
        self.assertIn('>2024<', html)
        items = tx.faq_items(ROOT, slot, None, {}, 15)
        self.assertEqual(
            dict(items)['Who is the New York Liberty head coach?'],
            'The New York Liberty head coach job is vacant.',
        )

    def test_valkyries_list_the_2026_championship(self):
        html = tx.franchise_html(ROOT, {'full_name': 'Golden State Valkyries', 'slug': 'golden-state-valkyries'})
        self.assertIn('>2026<', html)
        self.assertNotIn('>None<', html)

    def test_fever_general_manager_follows_the_october_release(self):
        html = tx.franchise_html(ROOT, {'full_name': 'Indiana Fever', 'slug': 'indiana-fever'})
        self.assertIn('fever.wnba.com/news/pacers-sports-entertainment-names-becky-bonner-general-manager-of-indiana-fever', html)
        self.assertIn('Becky Bonner', html)
        self.assertNotIn('>Amber Cox<', html)
        self.assertIn('Stephanie White', html)

    def test_staff_list_without_a_head_coach_drops_a_stale_background_name(self):
        import json
        import fetch_team_facts as facts
        def page(coaches, background):
            payload = {'props': {'pageProps': {'team': {
                'city': 'Los Angeles', 'name': 'Sparks',
                'coaches': coaches, 'background': background,
            }}}}
            return '<script id="__NEXT_DATA__">' + json.dumps(payload) + '</script>'
        stale = facts.parse(page(
            [{'displayName': 'Ebony Hoffman', 'type': 'Assistant Coach'}],
            {'HEADCOACH': 'Lynne Roberts'},
        ), 1)
        self.assertIsNone(stale['head_coach'])
        named = facts.parse(page(
            [{'displayName': 'Becky Hammon', 'type': 'Head Coach'}],
            {'HEADCOACH': 'Becky Hammon'},
        ), 1)
        self.assertEqual(named['head_coach'], 'Becky Hammon')
        fallback = facts.parse(page([], {'HEADCOACH': 'Sandy Brondello'}), 1)
        self.assertEqual(fallback['head_coach'], 'Sandy Brondello')

    def test_franchise_section_credits_wnba_com_and_cites_capacity_source(self):
        html = tx.franchise_html(ROOT, {'full_name': 'New York Liberty', 'slug': 'new-york-liberty'})
        self.assertIn('WNBA.com', html)
        self.assertIn('capacity 17,553 for basketball, per <a href="https://www.barclayscenter.com/about-us"', html)
        self.assertNotIn('ESPN', html)
        self.assertEqual(tx.arena_capacity(None, 'X', {}), (None, {}))
        self.assertEqual(tx.arena_capacity(None, 'X', {'arena_capacity': '19060', 'source': 's'})[0], 19060)

    def test_draft_history_and_schedule_sections(self):
        self.assertEqual(tx.draft_text({'undrafted': True}), 'Undrafted')
        self.assertEqual(tx.draft_text({'year': 2020, 'round': 1, 'pick': 2}), '2020 R1, No. 2')
        self.assertEqual(tx.draft_text({}), '')
        self.assertEqual(tx.draft_text({'year': 2020, 'round': 1, 'pick': 2, 'drafted_by': 'Dallas Wings'}), '2020 R1, No. 2 (Dallas Wings)')
        self.assertEqual(tx.draft_fields({'year': 2020, 'round': 1, 'pick': 2, 'drafted_by': 'Dallas Wings'}), [2020, 1, 2, 'Dallas Wings', 'no'])
        slot = {'full_name': 'New York Liberty', 'slug': 'new-york-liberty'}
        hist = tx.history_html(ROOT, slot)
        self.assertIn('data-fcb-dynamic="team-history"', hist)
        self.assertIn('<td>1997</td>', hist)
        sched = tx.schedule_html(ROOT, slot)
        self.assertIn('data-fcb-dynamic="team-season-schedule"', sched)
        self.assertEqual(tx.schedule_csv(ROOT, slot).count('Regular season'), 44)
        for text in (hist, sched):
            self.assertNotIn('ESPN', text)
            self.assertNotIn('balldontlie', text.casefold())

    def test_playoff_section_is_dynamic_and_absent_for_non_playoff_team(self):
        dream = tx.playoff_html(ROOT, {'full_name': 'Atlanta Dream', 'slug': 'atlanta-dream'})
        self.assertIn('data-fcb-dynamic="team-schedule"', dream)
        self.assertEqual(dream.count('<td>2026-10-31</td>'), 1)
        self.assertNotIn('class="upcoming"', dream)
        self.assertIn('W 80-69', dream)
        self.assertIn('L 63-68', dream)
        self.assertIn('/news/valkyries-dream-finals-game-6-recap/', dream)
        self.assertIn('/wnba/finals/2026/game-7/play-by-play/', dream)
        self.assertNotIn('GSV leads 3-2', dream)
        self.assertEqual(tx.playoff_html(ROOT, {'full_name': 'Seattle Storm', 'slug': 'seattle-storm'}), '')
        gs = tx.schedule_csv(ROOT, {'full_name': 'Golden State Valkyries', 'slug': 'golden-state-valkyries'})
        self.assertIn('Playoffs: WNBA Finals Game 6,away,Atlanta Dream,L 69-80', gs)
        self.assertIn('Playoffs: WNBA Finals Game 7,home,Atlanta Dream,W 68-63', gs)
        self.assertIn('Golden State won 4-3', gs)
        self.assertEqual(gs.count('1042600307') if '1042600307' in gs else gs.count('WNBA Finals Game 7'), 1)
        self.assertNotIn('GSV leads 3-2', gs.split('WNBA Finals Game 6')[1])

    def test_pride_community_section_is_sky_only(self):
        sky = tx.pride_community_html(ROOT, {'full_name': 'Chicago Sky', 'slug': 'chicago-sky'})
        self.assertIn('id="pride-night"', sky)
        self.assertIn('Pride Night', sky)
        self.assertIn('Image: Full Court Buckets (AI-generated illustration)', sky)
        self.assertIn('sky.wnba.com/diversity-and-inclusion', sky)
        self.assertIn('lgbtq-pickup-basketball-rainbow-court', sky)
        self.assertIn('lgbtq-pickup-basketball-rainbow-court-640.webp 640w', sky)
        self.assertIn('sizes=', sky)
        self.assertIn('loading="lazy"', sky)
        self.assertIn('AI-generated', sky)
        self.assertNotIn('Photo:', sky)
        self.assertEqual(
            tx.pride_community_html(ROOT, {'full_name': 'Seattle Storm', 'slug': 'seattle-storm'}),
            '',
        )


if __name__ == '__main__':
    unittest.main()
