"""Offseason homepage: fresh New bar, newest lead, hidden Playoffs, WNBL and Unrivaled rail."""
import datetime as dt
import json
import unittest
from pathlib import Path

import homepage_rail as rail
import internal_links as links
import site_nav

ROOT = Path(__file__).resolve().parents[1]
PT = rail.PT
TODAY = dt.datetime(2026, 12, 11, 12, tzinfo=PT)


class OffseasonHomeTests(unittest.TestCase):
    def test_new_bar_drops_a_story_older_than_seven_days(self):
        self.assertIsNone(links.load_new_bar_pin(ROOT))
        fresh = links.ticker_item_from_article({'title': 'Fresh', 'url': '/news/fresh/', 'date': '2026-12-08'})
        stale = links.ticker_item_from_article({'title': 'Stale', 'url': '/news/stale/', 'date': '2026-11-09'})
        self.assertTrue(site_nav._within_week(fresh, TODAY))
        self.assertFalse(site_nav._within_week(stale, TODAY))
        site_nav._BAR_CACHE['token'] = None
        item = site_nav.now_item()
        moment = links._publish_moment(item.get('date'))
        self.assertIsNotNone(moment)
        self.assertLessEqual((TODAY.date() - moment.astimezone(PT).date()).days, 7)

    def test_homepage_lead_is_the_newest_story_and_is_not_repeated(self):
        articles = links.load_articles(ROOT)
        newest = max(articles, key=lambda article: links._publish_moment(article.get('date')))
        home = (ROOT / 'index.html').read_text(encoding='utf-8')
        lead = home.split('id="featured-story"', 1)[1].split('</a>', 1)[0]
        older = home.split('id="older-stories"', 1)[1].split('<!-- fcb-stories:end -->', 1)[0]
        href = links.article_href(newest)
        self.assertIn(href, lead)
        self.assertNotIn(f'href="{href}"', older)
        self.assertIn('fetchpriority="high"', lead)
        self.assertIn('String(iso).slice(0, 10)', home)
        self.assertIn('existing[i].getAttribute("href") === featuredPath', home)

    def test_playoffs_nav_and_hub_copy_follow_the_date(self):
        labels = [item['label'] for item in site_nav.build_menu(ROOT, today=dt.date(2026, 12, 11))]
        self.assertNotIn('Playoffs', labels)
        october = [item['label'] for item in site_nav.build_menu(ROOT, today=dt.date(2026, 10, 2))]
        self.assertIn('Playoffs', october)
        self.assertIn('playoff race', links.standings_blurb(dt.date(2026, 10, 2)))
        winter = links.standings_blurb(dt.date(2026, 12, 11))
        self.assertNotIn('playoff race', winter)
        self.assertIn('season is over', winter)
        self.assertNotIn('\u2014', winter)

    def test_offseason_rail_is_wnbl_and_unrivaled(self):
        html_text = rail.render_rail([], [], {'teams': []}, now=TODAY, root=ROOT)
        self.assertIn('id="wnbl-ladder"', html_text)
        self.assertIn('Townsville Fire 10-2', html_text)
        self.assertIn('Southside Melbourne Flyers 2-10', html_text)
        self.assertIn('id="unrivaled-preview"', html_text)
        self.assertIn('Jan. 8, 2027', html_text)
        self.assertNotIn('>Final standings<', html_text)
        self.assertNotIn('\u2014', html_text)
        later = rail.render_rail([], [], {'teams': []}, now=dt.datetime(2027, 1, 9, 12, tzinfo=PT), root=ROOT)
        self.assertIn('id="unrivaled-standings"', later)
        self.assertNotIn('id="unrivaled-preview"', later)
        scored = {
            'games': [{
                'date': '2027-01-08', 'club_a': 'Phantom', 'club_b': 'Mist',
                'score_a': 70, 'score_b': 60,
            }]
        }
        path = ROOT / 'data' / 'unrivaled' / 'schedule.json'
        original = path.read_text(encoding='utf-8')
        try:
            path.write_text(json.dumps(scored), encoding='utf-8')
            standings = rail.render_unrivaled(ROOT, dt.datetime(2027, 1, 9, 12, tzinfo=PT))
        finally:
            path.write_text(original, encoding='utf-8')
        self.assertIn('Phantom 1-0', standings)
        self.assertIn('Mist 0-1', standings)

    def test_freshness_check_flags_invalid_date_and_a_stale_lead(self):
        import homepage_freshness as fresh
        html = '<a class="article-card" id="featured-story" href="/news/old/">Invalid Date</a><div id="older-stories"><a href="/news/old/">x</a><!-- fcb-stories:end -->'
        articles = [{'url': '/news/new/', 'date': '2026-12-10'}, {'url': '/news/old/', 'date': '2026-11-01'}]
        problems = fresh.check(html, articles, None, {}, {}, now=dt.datetime(2026, 12, 11, 12, tzinfo=PT))
        self.assertTrue(any('newest' in line for line in problems))
        self.assertTrue(any('Invalid Date' in line for line in problems))
        self.assertTrue(any('More Stories' in line for line in problems))

    def test_wnbl_page_has_a_ladder_section(self):
        page = (ROOT / 'wnbl' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="ladder"', page)
        ladder = json.loads((ROOT / 'data' / 'wnbl' / 'ladder.json').read_text(encoding='utf-8'))
        names = [team['name'] for team in ladder['teams']]
        self.assertEqual(names[0], 'Townsville Fire')
        self.assertEqual((ladder['teams'][0]['wins'], ladder['teams'][0]['losses']), (10, 2))
        self.assertEqual(names[-1], 'Southside Melbourne Flyers')
