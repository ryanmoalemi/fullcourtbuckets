"""Ryan Moalemi is the author of every news post, including ones generated later."""
import html
import json
import re
import tempfile
import unittest
from pathlib import Path

import internal_links as links
import site_nav

ROOT = Path(__file__).resolve().parents[1]
AUTHOR = {
    '@type': 'Person',
    'name': 'Ryan Moalemi',
    'url': 'https://fullcourtbuckets.com/authors/ryan-moalemi/',
    'sameAs': list(links.AUTHOR_SAME_AS),
}


def _articles():
    return json.loads((ROOT / 'articles.json').read_text(encoding='utf-8'))


def _ld_nodes(html: str):
    nodes = []
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        nodes.append(json.loads(raw))
    return nodes


def _person(nodes):
    found = []

    def walk(node):
        if isinstance(node, dict):
            kind = node.get('@type')
            names = kind if isinstance(kind, list) else [kind]
            if 'Person' in names:
                found.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for node in nodes:
        walk(node)
    return found


class AuthorPageTests(unittest.TestCase):
    def test_author_page_bio_list_and_sitemap(self):
        page = (ROOT / 'authors' / 'ryan-moalemi' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('<h1>Ryan Moalemi</h1>', page)
        self.assertIn('src="/images/authors/ryan-moalemi-photo.jpg', page)
        bio = page.split('<div class="bio">', 1)[1].split('class="collection-teaser"', 1)[0]
        visible_bio = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', html.unescape(bio)))
        self.assertIn(
            "Hi, I'm Ryan Moalemi. I've been writing internet content since 2001. "
            'I found the WNBA in 2026 because of Angel Reese, she is the reason I fell in love with the league. '
            'Now I enjoy watching a number of other players and teams. '
            "I support the WNBA and the positive effect the league is having on women's sports.",
            visible_bio,
        )
        self.assertIn(
            'My goal for Full Court Buckets is to cover the WNBA thoughtfully and fairly, '
            'with genuine respect for every player in the league. '
            'I hope our coverage highlights their talent, gives their stories the attention they deserve, '
            'and inspires more people to become fans.',
            visible_bio,
        )
        self.assertNotIn('uses AI tools to help draft them.', page)
        self.assertNotIn('and writes its game recaps and news.', page)
        self.assertIn('alt="Ryan Moalemi"', page)
        self.assertIn('width="320"', page)
        self.assertIn('height="320"', page)
        self.assertIn('writing internet content since 2001', page)
        self.assertIn('Angel Reese', page)
        self.assertIn('href="/wnba/angel-reese/">Angel Reese</a>', page)
        self.assertNotIn('href="/wnba/angel-reese/" target="_blank"', page)
        self.assertIn('positive effect the league is having on women', page)
        self.assertIn('thoughtfully and fairly', page)
        self.assertIn('class="author-links"', page)
        self.assertIn('href="https://www.linkedin.com/in/ryan-moalemi-552654446/" target="_blank" rel="noopener me">LinkedIn</a>', page)
        self.assertIn(
            '<p class="author-links"><a href="https://www.linkedin.com/in/ryan-moalemi-552654446/" target="_blank" rel="noopener me">LinkedIn</a></p>',
            page,
        )
        self.assertNotIn('lnk.bio', page.casefold())
        self.assertNotIn('sourcebottle', page.casefold())
        self.assertNotIn('qwoted', page.casefold())
        self.assertNotIn('TODO: add a LinkedIn sameAs link', page)
        bio_end = page.find('inspires more people to become fans.')
        tiktok_at = page.find('href="https://www.tiktok.com/@fullcourtbuckets" target="_blank" rel="noopener me"')
        self.assertGreater(bio_end, 0)
        self.assertGreater(tiktok_at, bio_end)
        self.assertNotIn('longer bio', page.casefold())
        self.assertNotIn('\u2014', page)
        self.assertIn('rel="canonical" href="https://fullcourtbuckets.com/authors/ryan-moalemi/"', page)
        self.assertIn('<meta name="author" content="Ryan Moalemi">', page)
        self.assertIn('>Home</a>', page)
        self.assertNotIn('>Authors</span>', page)
        visible = page.split('aria-label="Breadcrumb"', 1)[1].split('</nav>', 1)[0]
        self.assertIn('href="/">Home</a>', visible)
        self.assertIn('>Ryan Moalemi</span>', visible)
        self.assertNotIn('Authors', visible)
        crumbs = next(data for data in _ld_nodes(page) if data.get('@type') == 'BreadcrumbList')
        self.assertEqual(
            [(item['position'], item['name'], item['item']) for item in crumbs['itemListElement']],
            [
                (1, 'Home', 'https://fullcourtbuckets.com/'),
                (2, 'Ryan Moalemi', 'https://fullcourtbuckets.com/authors/ryan-moalemi/'),
            ],
        )
        self.assertIn('<h2>Stories</h2>', page)
        bio_link = 'href="/how-we-make-full-court-buckets/">How we make Full Court Buckets content</a>'
        link_at = page.find(bio_link)
        teaser_at = page.find('class="collection-teaser"')
        self.assertGreater(link_at, bio_end)
        self.assertGreater(teaser_at, link_at)
        self.assertLess(page.find(bio_link), tiktok_at)
        self.assertIn('href="/how-we-make-full-court-buckets/">How we make Full Court Buckets</a>', page)
        self.assertNotIn('href="/how-we-make-full-court-buckets/" target="_blank"', page)
        persons = _person(_ld_nodes(page))
        self.assertTrue(persons)
        profile = persons[0]
        self.assertEqual(profile['name'], 'Ryan Moalemi')
        self.assertEqual(profile['url'], AUTHOR['url'])
        self.assertEqual(profile['image'], links.AUTHOR_IMAGE_URL)
        self.assertIn(links.AUTHOR_PHOTO, profile['image'])
        self.assertEqual(profile['jobTitle'], 'Editor')
        self.assertIn('since 2001', profile['description'])
        self.assertIn('Full Court Buckets', profile['worksFor']['name'])
        self.assertEqual(profile['sameAs'], list(links.AUTHOR_SAME_AS))
        ordered = sorted(_articles(), key=lambda article: article.get('date') or '', reverse=True)
        stories = page.split('<h2>Stories</h2>', 1)[1].split('</ol>', 1)[0]
        positions = []
        for article in ordered:
            href = links.article_href(article)
            self.assertIn(f'href="{href}"', page)
            self.assertNotIn(f'href="{href}" target="_blank"', page)
            # Order is the story list. The Playoffs nav can point at an older story.
            positions.append(stories.find(href))
            self.assertGreaterEqual(positions[-1], 0, href)
        self.assertEqual(positions, sorted(positions))
        about = (ROOT / 'about' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('href="/authors/ryan-moalemi/"', about)
        self.assertNotIn('href="/authors/ryan-moalemi/" target="_blank"', about)
        self.assertIn('TODO: owner, add the editor', about)
        self.assertIn('runs Full Court Buckets. He comes up with the stories, edits every one, and uses AI tools to help draft them.', about)
        self.assertIn('href="/how-we-make-full-court-buckets/">Here\'s how that works.</a>', about)
        self.assertNotIn('writes the news and game recaps.', about)
        self.assertIn(
            'The site is independently funded by its founder, Ryan Moalemi. '
            'No advertiser or outside party has any say in which games, players, or teams we cover.',
            about,
        )
        self.assertNotIn('supported by advertising', about)
        contact = (ROOT / 'contact' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('independently funded by its founder, Ryan Moalemi', contact)
        self.assertNotIn('supported by advertising', contact)
        for path in ROOT.rglob('*.html'):
            if any(part in {'.git', 'node_modules'} for part in path.parts):
                continue
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('supported by advertising', text, path.relative_to(ROOT).as_posix())
        menu = site_nav.render(site_nav.build_menu(ROOT), '/__none__')
        self.assertNotIn('/authors/', menu)
        self.assertIn('<li><a href="/news/">News</a></li>', menu)
        self.assertNotIn('/wnba/couples/', menu)
        self.assertNotIn('>Couples</a>', menu)
        self.assertNotIn('site-nav-sub-news', menu)
        pages = (ROOT / 'pages-sitemap.xml').read_text(encoding='utf-8')
        index = (ROOT / 'sitemap.xml').read_text(encoding='utf-8')
        self.assertIn('https://fullcourtbuckets.com/authors/ryan-moalemi/', pages)
        self.assertIn('https://fullcourtbuckets.com/pages-sitemap.xml', index)
        self.assertNotIn('https://fullcourtbuckets.com/authors/ryan-moalemi/', index)
        photo = ROOT / 'images' / 'authors' / 'ryan-moalemi-photo.jpg'
        byline = ROOT / 'images' / 'authors' / 'ryan-moalemi-photo-byline.jpg'
        self.assertTrue(photo.is_file())
        self.assertGreater(photo.stat().st_size, 1000)
        self.assertTrue(byline.is_file())
        self.assertEqual(byline.read_bytes(), (ROOT / 'images' / 'authors' / 'ryan-moalemi-byline.jpg').read_bytes())
        self.assertEqual(photo.read_bytes(), (ROOT / 'images' / 'authors' / 'ryan-moalemi.jpg').read_bytes())

    def test_every_news_article_has_byline_and_person_author(self):
        articles = _articles()
        self.assertGreaterEqual(len(articles), 1)
        for article in articles:
            html = (ROOT / 'news' / article['slug'] / 'index.html').read_text(encoding='utf-8')
            self.assertIn(links.BYLINE_HTML, html, article['slug'])
            self.assertIn('<meta name="author" content="Ryan Moalemi">', html, article['slug'])
            self.assertNotIn('class="byline" href="/authors/ryan-moalemi/" target="_blank"', html, article['slug'])
            self.assertNotIn('\u2014', html, article['slug'])
            node = None
            for data in _ld_nodes(html):
                node = links._article_node(data)
                if node is not None:
                    break
            self.assertIsNotNone(node, article['slug'])
            self.assertEqual(node['author'], AUTHOR, article['slug'])
            self.assertEqual(node['publisher']['@type'], 'Organization', article['slug'])
            self.assertEqual(node['publisher']['name'], 'Full Court Buckets', article['slug'])
            expected = links.how_made_sentence(html, article)
            self.assertIn(expected, html, article['slug'])
            links.assert_disclosure_matches_sources(html)
            self.assertEqual(html.count('class="how-made"'), 1, article['slug'])

    def test_generator_adds_byline_to_a_new_post(self):
        slug = 'future-recap'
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
<body><article class="article"><h1>Future Recap</h1><p class="deck">Later.</p></article></body></html>
'''
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'news' / slug).mkdir(parents=True)
            (root / 'news' / slug / 'index.html').write_text(bare, encoding='utf-8')
            (root / 'articles.json').write_text(json.dumps([article]), encoding='utf-8')
            html = links.prepare_article_page(root, article, [article])
            self.assertIn(links.BYLINE_HTML, html)
            self.assertIn(links.HOW_MADE_OTHER_UNLINKED, html)
            self.assertNotIn('sources linked above', html)
            self.assertIn('<meta name="author" content="Ryan Moalemi">', html)
            node = links._article_node(_ld_nodes(html)[0])
            self.assertEqual(node['author'], AUTHOR)
            self.assertEqual(node['publisher']['name'], 'Full Court Buckets')
            again = links.ensure_byline(links.ensure_author_meta(html))
            self.assertEqual(again.count('class="byline"'), 1)
            self.assertEqual(again.count('name="author"'), 1)
            page = links.render_author_page([article])
            self.assertIn('<h1>Ryan Moalemi</h1>', page)
            self.assertNotIn('>Authors</span>', page)
            self.assertNotIn('"name": "Authors"', page)
            generated = next(data for data in _ld_nodes(page) if data.get('@type') == 'BreadcrumbList')
            self.assertEqual(
                [(item['position'], item['name'], item.get('item')) for item in generated['itemListElement']],
                [
                    (1, 'Home', 'https://fullcourtbuckets.com/'),
                    (2, 'Ryan Moalemi', 'https://fullcourtbuckets.com/authors/ryan-moalemi/'),
                ],
            )
            self.assertIn('href="/news/future-recap/"', page)
            self.assertIn('since 2001', page)
            self.assertIn('thoughtfully and fairly', page)
            self.assertIn(links.AUTHOR_HOW_LABEL, page)
            self.assertIn(links.AUTHOR_TIKTOK_HTML, page)
            self.assertEqual(links.author_person()['sameAs'], list(links.AUTHOR_SAME_AS))
            self.assertEqual(links.article_author()['sameAs'], list(links.AUTHOR_SAME_AS))
            self.assertEqual(links.AUTHOR_SAME_AS, (links.AUTHOR_LINKEDIN,))
            self.assertEqual(links.AUTHOR_PROFILE_LINKS, (('LinkedIn', links.AUTHOR_LINKEDIN),))
            self.assertIn(links.author_links_html(), page)
            self.assertNotIn('lnk.bio', page.casefold())
            self.assertNotIn('sourcebottle', page.casefold())
            self.assertNotIn('|', links.author_links_html())
            self.assertIn('class="author-links"', page)
            self.assertNotIn('\u2014', page)
