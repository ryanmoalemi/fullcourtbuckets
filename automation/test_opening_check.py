"""News openings: positive lead, matching hero, no pointer to an unseen table."""
import unittest
from pathlib import Path

import own_name_links
import opening_check

ROOT = Path(__file__).resolve().parents[1]


class OpeningCheckTests(unittest.TestCase):
    def test_weekly_lead_matches_the_hero(self):
        html = (ROOT / 'news' / 'wnba-players-in-wnbl-weekly-stats' / 'index.html').read_text(encoding='utf-8')
        problems = opening_check.audit_page(html, 'wnba-players-in-wnbl-weekly-stats')
        self.assertEqual(problems, [])
        intro = opening_check.intro_text(html)
        self.assertIn('Isobel Borlase', opening_check.first_sentence(intro))
        self.assertIn('Borlase', opening_check.hero_fields(html))

    def test_slump_and_pointer_are_caught(self):
        html = (
            '<figure class="lead-photo"><img alt="Someone else" src="/x/photo.jpg"></figure>'
            '<p class="lead">Georgia Amoore scored 2 points and did not return. See the table below.</p>'
            '<h2>Next</h2>'
        )
        problems = opening_check.audit_page(html, 'example')
        self.assertTrue(any('slump' in item for item in problems))
        self.assertTrue(any('unseen' in item for item in problems))
        self.assertTrue(any('Amoore' in item for item in problems))

    def test_team_logo_matches_a_lead_that_names_that_team(self):
        pages = [
            (
                'italy',
                "Italy women's national basketball team logo",
                '/images/international/italy-fip-hero.jpg',
                'Italy is 3-0 and first in its EuroBasket qualifier group.',
            ),
            (
                'slovenia',
                "Slovenia women's national basketball team logo",
                '/images/international/slovenia-kzs-hero.jpg',
                'Slovenia is 2-1 and still in a EuroBasket qualifying spot.',
            ),
            (
                'kenya',
                "Kenya women's national basketball team logo",
                '/images/international/kenya-kbf-hero.jpg',
                'Kenya is qualified for AfroBasket 2027.',
            ),
            (
                'americup',
                "FIBA Women's AmeriCup logo",
                '/images/international/americup-logo-hero.jpg',
                'Canada is qualified for AmeriCup 2027 in San Salvador.',
            ),
        ]
        for slug, alt, src, lead in pages:
            html = (
                f'<figure class="lead-photo"><img alt="{alt}" src="{src}"></figure>'
                f'<p class="lead">{lead}</p><h2>Next</h2>'
            )
            self.assertEqual(opening_check.audit_page(html, slug), [], slug)

    def test_team_logo_does_not_cover_a_different_team_or_player(self):
        html = (
            '<figure class="lead-photo"><img alt="Kenya women\'s national basketball team logo" '
            'src="/images/international/kenya-kbf-hero.jpg"></figure>'
            '<p class="lead">Italy is 3-0 and first in its EuroBasket qualifier group.</p>'
            '<h2>Next</h2>'
        )
        problems = opening_check.audit_page(html, 'kenya')
        self.assertTrue(any('italy' in item.lower() or 'team logo' in item for item in problems))
        html = (
            '<figure class="lead-photo"><img alt="Italy women\'s national basketball team logo" '
            'src="/images/international/italy-fip-hero.jpg"></figure>'
            '<p class="lead">Lauren Betts is averaging 13 points for a club in Italy.</p>'
            '<h2>Next</h2>'
        )
        problems = opening_check.audit_page(html, 'italy')
        self.assertTrue(any('Betts' in item for item in problems))

    def test_override_skips_a_page(self):
        reason = opening_check.override_reason(ROOT, 'not-a-real-slug')
        self.assertEqual(reason, '')

    def test_published_news_openings(self):
        failures = opening_check.audit_news(ROOT)
        self.assertEqual(failures, [], 'news openings:\n' + '\n'.join(failures))

    def test_own_name_link_stays_on_our_page(self):
        sample = (
            '<article><p><a href="https://www.basketball-reference.com/wnba/players/b/borlais01w.html">'
            'Isobel Borlase</a> scored.</p></article>'
        )
        paths = {'isobel borlase': '/wnba/isobel-borlase/'}
        problems = own_name_links.audit_html(sample, paths, '/news/example/')
        self.assertEqual(len(problems), 1)
        self.assertIn('/wnba/isobel-borlase/', problems[0])
        fixed = own_name_links.retarget_html(sample, paths)
        self.assertIn('href="/wnba/isobel-borlase/"', fixed)
        self.assertEqual(own_name_links.audit_html(fixed, paths, '/news/example/'), [])
        source = (
            '<article><p><a href="https://www.wnbl.com.au/game?id=1">33 pts vs Perth</a> '
            'by Isobel Borlase.</p></article>'
        )
        self.assertEqual(own_name_links.audit_html(source, paths, '/news/example/'), [])
        self.assertIn('wnbl.com.au', own_name_links.retarget_html(source, paths))

    def test_published_name_links_stay_internal(self):
        failures = own_name_links.audit_news(ROOT)
        self.assertEqual(failures, [], 'external name links:\n' + '\n'.join(failures))

    def test_international_openings(self):
        failures = []
        for folder in ('overseas', 'national-teams'):
            for path in sorted((ROOT / folder).rglob('index.html')):
                html = path.read_text(encoding='utf-8')
                slug = path.parent.name
                failures.extend(opening_check.audit_page(html, slug))
        self.assertEqual(failures, [], 'international openings:\n' + '\n'.join(failures))


if __name__ == '__main__':
    unittest.main()
