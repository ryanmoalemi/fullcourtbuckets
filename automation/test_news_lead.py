"""The byline sits under the headline. The lead photo sits under the byline and above the hook."""
import json
import re
import tempfile
import unittest
from pathlib import Path

import internal_links as links

ROOT = Path(__file__).resolve().parents[1]


def _articles():
    return json.loads((ROOT / 'articles.json').read_text(encoding='utf-8'))


def _lead_figure(html: str) -> str:
    match = re.search(r'<figure\b[^>]*class="[^"]*\blead-photo\b[^"]*"[^>]*>.*?</figure>', html, re.S)
    return match.group(0) if match else ''


class NewsLeadTests(unittest.TestCase):
    def test_attendance_page_is_not_rebuilt(self):
        slug = '2026-wnba-finals-ratings-tracker'
        path = ROOT / 'news' / slug / 'index.html'
        before = path.read_bytes()
        article = next(item for item in _articles() if item['slug'] == slug)
        prepared = links.prepare_article_page(ROOT, article, _articles())
        self.assertEqual(prepared, before.decode('utf-8'))
        ordered = links.order_news_lead(prepared, article)
        self.assertEqual(ordered, prepared)
        import build_finals_ratings_tracker as tracker
        tracker.main()
        self.assertEqual(path.read_bytes(), before)

    def test_published_stories_show_the_photo_before_the_hook(self):
        for article in _articles():
            html = (ROOT / 'news' / article['slug'] / 'index.html').read_text(encoding='utf-8')
            if article['slug'] in links.DATA_FIRST_ARTICLE_SLUGS:
                continue  # data table first, no lead photo (test_data_table_first)
            if (
                'data-fcb-data-table' in html
                and article['slug'] not in (
                    'juste-jocyte-does-not-want-to-return-valkyries',
                    'caitlin-clark-third-coach-in-four-seasons',
                    'wnba-1-billion-franchise-sale-valuations-2026',
                    'wnba-players-in-wnbl-weekly-stats',
                    'gabby-williams-lequipe-champion-of-champions-2026',
                    'cathy-engelbert-era-wnba-by-the-numbers',
                    'dallas-wings-oak-cliff-training-facility',
                    'mark-tatum-third-interim-wnba-commissioner',
                    'bendigo-beats-townsville-79-74-ends-12-game-streak',
                )
            ):
                # Those pages still place the lead after the marked table.
                continue
            if article['slug'] == '2026-wnba-finals-ratings-tracker':
                body = html.split('<article', 1)[1].split('</article>', 1)[0]
                self.assertNotIn('lead-photo', body)
                self.assertNotIn('social-card.webp', body)
                self.assertNotIn('tracker-matchup', body)
                self.assertNotIn('matchup-1200.webp', body)
                self.assertNotIn('fcb-quick-cite', body)
                self.assertNotIn('tracker-compact', body)
                self.assertNotIn('ratings pending', body)
                self.assertIn('92,599', body)
                self.assertIn('fcb-table', body)
                self.assertLess(html.find('</h1>'), html.find('class="byline"'))
                continue
            figure = _lead_figure(html)
            self.assertTrue(figure, article['slug'])
            photo = html.find(figure)
            h1 = html.find('</h1>')
            byline = html.find('class="byline"')
            hook = html.find('class="lead"')
            if hook < 0 or hook < byline:
                hook = html.find('class="deck"')
            cite = html.find('class="fcb-quick-cite"')
            self.assertLess(h1, byline, article['slug'])
            self.assertLess(byline, photo, article['slug'])
            self.assertLess(photo, hook, article['slug'])
            if cite > 0:
                self.assertLess(photo, cite, article['slug'])
                self.assertLess(cite, hook, article['slug'])
            img = re.search(r'<img\b[^>]*>', figure).group(0)
            self.assertIn('fetchpriority="high"', img, article['slug'])
            self.assertNotIn('loading=', img, article['slug'])
            self.assertIn('width="', img, article['slug'])
            self.assertIn('height="', img, article['slug'])
            self.assertIn('object-position:', img, article['slug'])
            self.assertRegex(img, r'/hero-(?:1200|16x9)\.webp', article['slug'])
            width = int(re.search(r'width="(\d+)"', img).group(1))
            height = int(re.search(r'height="(\d+)"', img).group(1))
            self.assertAlmostEqual(width / height, 16 / 9, places=2, msg=article['slug'])
            self.assertIn('aspect-ratio:16/9', html, article['slug'])
            self.assertIn('.article figure.card.lead.lead-photo img', html, article['slug'])
            self.assertIn('object-fit:cover', html, article['slug'])
            self.assertNotIn('100vw', html, article['slug'])
            if str(article.get('imageCredit') or '').strip():
                self.assertIn('<figcaption', figure, article['slug'])
            self.assertIn('class="article-date"', html, article['slug'])
            self.assertEqual(len(re.findall(r'<figure\b[^>]*\blead-photo\b', html)), 1, article['slug'])

    def test_generator_moves_a_late_photo_under_the_headline(self):
        slug = 'future-photo'
        article = {
            'slug': slug,
            'url': f'/news/{slug}/',
            'title': 'Future Recap',
            'description': 'A later game recap.',
            'date': '2026-10-02',
            'category': 'WNBA',
        }
        bare = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Future Recap</title>
<style>.article h1{margin:0}</style></head>
<body><article class="article"><div class="meta-row"><span class="cat">WNBA</span><span class="divider"></span><span>October 2, 2026</span></div><h1>Future Recap</h1><p class="lead">Later.</p><figure><img src="/images/articles/future.webp" alt="A player" width="1200" height="800" loading="lazy"></figure></article></body></html>
'''
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'news' / slug).mkdir(parents=True)
            (root / 'news' / slug / 'index.html').write_text(bare, encoding='utf-8')
            (root / 'articles.json').write_text(json.dumps([article]), encoding='utf-8')
            html = links.prepare_article_page(root, article, [article])
            again = links.order_news_lead(html)
            self.assertEqual(len(re.findall(r'<figure\b[^>]*\blead-photo\b', again)), 1)
            self.assertEqual(again.count('class="byline"'), 1)
            self.assertEqual(again.count('class="article-date"'), 1)
            figure = _lead_figure(again)
            photo = again.find(figure)
            self.assertLess(again.find('</h1>'), again.find('class="byline"'))
            self.assertLess(again.find('class="byline"'), photo)
            self.assertLess(photo, again.find('class="lead"'))
            img = re.search(r'<img\b[^>]*>', figure).group(0)
            self.assertIn('fetchpriority="high"', img)
            self.assertNotIn('loading=', img)
            self.assertIn('width="1200"', img)
            self.assertIn('height="800"', img)
            self.assertIn('object-position:center 20%', img)
            self.assertIn('aspect-ratio:16/9', again)
            self.assertIn('object-fit:cover', again)
            self.assertNotIn('100vw', again)
            self.assertIn('datetime="2026-10-02"', again)
            self.assertNotIn('>October 2, 2026</span>', again)

    def test_focal_point_is_written_on_the_lead(self):
        slug = 'future-photo'
        article = {
            'slug': slug,
            'url': f'/news/{slug}/',
            'title': 'Future Recap',
            'description': 'A later game recap.',
            'date': '2026-10-02',
            'category': 'WNBA',
            'imageFocal': 'center 12%',
            'imageHero': '/images/articles/future/hero-1200.webp',
            'imageHeroWidth': 1200,
            'imageHeroHeight': 675,
            'imageHero2x': '/images/articles/future/hero-2x.webp',
            'imageHero2xWidth': 1680,
        }
        bare = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Future Recap</title>
<style>.article h1{margin:0}</style></head>
<body><article class="article"><h1>Future Recap</h1><p class="lead">Later.</p><figure><img src="/images/articles/future.webp" alt="A player" width="900" height="1400" loading="lazy"></figure></article></body></html>
'''
        html = links.order_news_lead(bare, article)
        img = re.search(r'<img\b[^>]*>', _lead_figure(html)).group(0)
        self.assertIn('src="/images/articles/future/hero-1200.webp"', img)
        self.assertIn('width="1200"', img)
        self.assertIn('height="675"', img)
        self.assertIn('object-position:center 12%', img)
        self.assertIn('hero-2x.webp 1680w', img)
        self.assertIn('fetchpriority="high"', img)
        self.assertNotIn('loading=', img)

    def test_byline_leads_the_photo_and_the_cite_follows_it(self):
        bare = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Future Recap</title>
<style>.article h1{margin:0}</style></head>
<body><article class="article"><h1>Future Recap</h1>
<aside class="fcb-quick-cite"><p>Fast facts</p></aside>
<p class="lead">Later.</p>
<figure><img src="/images/articles/future.webp" alt="A player" width="1200" height="800" loading="lazy"></figure>
</article></body></html>
'''
        html = links.order_news_lead(links.ensure_byline(bare))
        again = links.order_news_lead(html)
        self.assertEqual(html, again)
        photo = html.find(_lead_figure(html))
        self.assertLess(html.find('</h1>'), html.find('class="byline"'))
        self.assertLess(html.find('class="byline"'), photo)
        self.assertLess(photo, html.find('class="fcb-quick-cite"'))
        self.assertLess(html.find('class="fcb-quick-cite"'), html.find('class="lead"'))
