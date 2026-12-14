"""The International block of /sitemap/ survives the data refresh, and "Perth Lynx" is not a Minnesota link."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'automation'))
import build_players as bp  # noqa: E402
import internal_links as links  # noqa: E402


class SitemapInternational(unittest.TestCase):
    def test_builder_groups_overseas_then_national_teams_with_hubs_first(self):
        html = bp.international_section_html([
            '/news/x/', '/national-teams/usa/', '/overseas/turkey/', '/national-teams/', '/overseas/',
        ])
        self.assertIn('id="sitemap-international"', html)
        self.assertIn('<h2>International</h2>', html)
        hrefs = re.findall(r'href="([^"]+)"', html)
        self.assertEqual(hrefs, ['/overseas/', '/overseas/turkey/', '/national-teams/', '/national-teams/usa/'])

    def test_no_international_pages_means_no_empty_block(self):
        self.assertEqual(bp.international_section_html(['/news/x/']), '')

    def test_committed_sitemap_has_the_block_and_every_international_url_once(self):
        text = (ROOT / 'sitemap' / 'index.html').read_text(encoding='utf-8')
        self.assertEqual(text.count('id="sitemap-international"'), 1)
        block = re.search(r'<section class="section" id="sitemap-international">.*?</section>', text, re.S).group(0)
        xml = (ROOT / 'pages-sitemap.xml').read_text(encoding='utf-8')
        urls = [u for u in re.findall(r'<loc>https://fullcourtbuckets.com(/[^<]*)</loc>', xml)
                if u.startswith(bp.INTERNATIONAL_PREFIXES)]
        self.assertGreaterEqual(len(urls), 10)
        for url in urls:
            self.assertEqual(block.count(f'href="{url}"'), 1, url)
            self.assertEqual(text.count(f'href="{url}"'), 1, f'{url} also appears outside the block')


class PerthLynx(unittest.TestCase):
    def test_perth_lynx_story_does_not_link_the_bare_nickname_to_minnesota(self):
        compiled = [
            ('/wnba/teams/minnesota-lynx/', re.compile('(?<![A-Za-z0-9])Minnesota Lynx(?![A-Za-z0-9])')),
            ('/wnba/teams/minnesota-lynx/', re.compile('(?<![A-Za-z0-9])Lynx(?![A-Za-z0-9])')),
        ]
        wnbl = '<article><p>Tasmania Jewels 78, Perth Lynx 71. Lynx coach Ryan Petrik spoke.</p></article>'
        self.assertNotIn('minnesota-lynx', links.link_copy(wnbl, compiled))
        wnba = '<article><p>The Lynx won 71-60 and Minnesota Lynx fans cheered.</p></article>'
        self.assertIn('minnesota-lynx', links.link_copy(wnba, compiled))


if __name__ == '__main__':
    unittest.main()
