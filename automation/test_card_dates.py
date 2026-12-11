"""Homepage cards must show a real day when articles.json stores a timestamp.

The old formatter split the whole ISO string on "-". For
2026-12-10T12:00:00-08:00 the day part was "10T12:00:00", Date.UTC returned
NaN, and the card read "Invalid Date".
"""
import json
import subprocess
import unittest
from pathlib import Path

import internal_links as links
import publish_articles as pub

ROOT = Path(__file__).resolve().parents[1]
STAMP = '2026-12-10T12:00:00-08:00'
OLD_FORMAT_DATE = '''function formatDate(iso) {
  var p = String(iso).split("-");
  return new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])).toLocaleDateString("en-US", {month: "long", day: "numeric", year: "numeric", timeZone: "UTC"});
}'''


def _node_format(function_source: str, dates: list[str]) -> list[str]:
    script = (
        function_source
        + '\nconst dates = ' + json.dumps(dates) + ';'
        + '\nprocess.stdout.write(JSON.stringify(dates.map(formatDate)));'
    )
    result = subprocess.run(['node', '-e', script], check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def _homepage_format_date() -> str:
    home = (ROOT / 'index.html').read_text(encoding='utf-8')
    start = home.index('function formatDate')
    end = home.index('function articlePath')
    return home[start:end].strip()


class CardDateTests(unittest.TestCase):
    def test_old_formatter_is_invalid_on_a_timestamp(self):
        self.assertEqual(_node_format(OLD_FORMAT_DATE, [STAMP]), ['Invalid Date'])
        self.assertEqual(_node_format(OLD_FORMAT_DATE, ['2026-12-10']), ['December 10, 2026'])

    def test_homepage_script_uses_the_calendar_day(self):
        function_source = _homepage_format_date()
        self.assertIn('String(iso).slice(0, 10).split("-")', function_source)
        self.assertNotIn('String(iso).split("-")', function_source)
        articles = json.loads((ROOT / 'articles.json').read_text(encoding='utf-8'))
        dates = [str(article.get('date') or '') for article in articles]
        shown = _node_format(function_source, [STAMP, '2026-12-10', *dates])
        self.assertEqual(shown[0], 'December 10, 2026')
        self.assertEqual(shown[1], 'December 10, 2026')
        for article, label in zip(articles, shown[2:]):
            slug = article.get('slug')
            raw = str(article.get('date') or '')
            self.assertNotEqual(label, 'Invalid Date', slug)
            self.assertNotIn('Invalid', label, slug)
            if 'T' in raw:
                self.assertEqual(label, links._format_date(raw), slug)
                self.assertEqual(label, links._format_date(raw[:10]), slug)

    def test_homepage_rebuild_repairs_the_old_formatter(self):
        broken = (
            '<section id="latest"></section><div id="older-stories"></div><script>\n'
            + OLD_FORMAT_DATE + '\n</script>'
        )
        repaired = links.apply_homepage(broken, [])
        self.assertIn('String(iso).slice(0, 10).split("-")', repaired)
        self.assertNotIn('String(iso).split("-")', repaired)
        again = links.repair_card_date_script(repaired)
        self.assertEqual(again, repaired)

    def test_writer_and_news_card_keep_the_timestamp(self):
        meta = {'slug': 'wnba-general-managers-2027', 'title': 'Nikki Fargas', 'date': STAMP}
        record = pub.record_for(meta, Path('wnba-general-managers-2027'), None)
        self.assertEqual(record['date'], STAMP)
        item = links._news_list_item({
            'slug': 'wnba-general-managers-2027',
            'url': '/news/wnba-general-managers-2027/',
            'title': 'Nikki Fargas',
            'description': 'Aces boss',
            'date': STAMP,
        })
        self.assertIn(f'datetime="{STAMP}"', item)
        self.assertIn('>December 10, 2026</time>', item)
        self.assertNotIn('Invalid Date', item)
        card = links._story_card({
            'slug': 'wnba-general-managers-2027',
            'url': '/news/wnba-general-managers-2027/',
            'title': 'Nikki Fargas',
            'description': 'Aces boss',
            'date': STAMP,
            'category': 'news',
        })
        self.assertIn('>December 10, 2026</div>', card)
        self.assertNotIn('Invalid Date', card)
