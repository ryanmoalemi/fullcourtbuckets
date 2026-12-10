"""News openings: positive lead, matching hero, no pointer to an unseen table."""
import unittest
from pathlib import Path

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

    def test_override_skips_a_page(self):
        reason = opening_check.override_reason(ROOT, 'not-a-real-slug')
        self.assertEqual(reason, '')

    def test_published_news_openings(self):
        failures = opening_check.audit_news(ROOT)
        self.assertEqual(failures, [], 'news openings:\n' + '\n'.join(failures))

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
