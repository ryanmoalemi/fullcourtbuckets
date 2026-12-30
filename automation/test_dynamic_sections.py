"""Time-sensitive text lives in data-fcb-dynamic sections and stays current."""
import tempfile
import re
import unittest
from pathlib import Path
from unittest import mock

import dynamic_sections as ds

ROOT = Path(__file__).resolve().parents[1]


class RepoIsCurrent(unittest.TestCase):
    def test_no_stale_sections_or_wording(self):
        self.assertEqual(ds.stale_problems(ROOT), [], 'run automation/dynamic_sections.py')

    def test_rendering_is_idempotent(self):
        s = ds.finals_series.series(ROOT)
        for path in ds.html_files(ROOT):
            text = path.read_text(encoding='utf-8')
            if 'data-fcb-dynamic' in text:
                rel = path.relative_to(ROOT).as_posix()
                self.assertEqual(ds.render_html(text, ROOT, s, rel), text, f'{path} is stale: run dynamic_sections.py')


class CheckCatchesStaleness(unittest.TestCase):
    def check(self, html: str, latest='2026-10-26'):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / 'x' / 'index.html'
            page.parent.mkdir()
            page.write_text(html, encoding='utf-8')
            with mock.patch.object(ds.finals_series, 'latest_day', return_value=latest):
                return ds.stale_problems(Path(tmp))

    def test_old_marked_section_fails(self):
        html = ('<p data-fcb-dynamic="series-status" data-fcb-source="data/games" '
                'data-fcb-updated="2026-10-24">old</p><!--/fcb-dynamic-->')
        self.assertTrue(self.check(html))

    def test_current_marked_section_passes(self):
        html = ('<p data-fcb-dynamic="series-status" data-fcb-source="data/games" '
                'data-fcb-updated="2026-10-26">Game 6 is Thursday</p><!--/fcb-dynamic-->')
        self.assertEqual(self.check(html), [])

    def test_unmarked_stale_wording_fails(self):
        for text in ('Game 5 is Monday.', 'Finals open Saturday', 'Game 1 · 0 games completed'):
            self.assertTrue(self.check(f'<p>{text}</p>'), text)


if __name__ == '__main__':
    unittest.main()


class TrackerSectionsTests(unittest.TestCase):
    def test_tracker_time_sensitive_lines_are_dynamic(self):
        text = (ROOT / 'news' / '2026-wnba-finals-ratings-tracker' / 'index.html').read_text(encoding='utf-8')
        for kind in ('tracker-updated', 'tracker-scope', 'tracker-schedule', 'tracker-sched-note',
                     'tracker-g6-venue', 'tracker-g6-cell', 'tracker-finals-row'):
            self.assertIn(f'data-fcb-dynamic="{kind}"', text, kind)
        unmarked = ds.SECTION.sub(' ', text)
        self.assertNotRegex(unmarked, r'Updated [A-Z][a-z]+\.? \d+, 20\d\d, PT')
        self.assertNotIn('through Game ', re.sub(r'<script\b.*?</script>', ' ', unmarked, flags=re.S))


class TrackerCountTests(unittest.TestCase):
    def test_printed_counts_match_database_rows(self):
        text = (ROOT / 'news' / '2026-wnba-finals-ratings-tracker' / 'index.html').read_text(encoding='utf-8')
        c = ds.tracker_counts(text)
        self.assertIsNotNone(c)
        self.assertEqual(ds.tracker_count_problems(text), [])
        self.assertIn(f'<span class="dyn-ng">{c["games"]}</span>', text)
        self.assertIn(f'<b id="st">{c["total"]:,}</b>', text)

    def test_sync_fixes_stale_counts(self):
        page = ('<span class="dyn-ng">1</span><span class="dyn-nk">1</span><b id="sg">1</b><b id="sk">1</b><b id="st">5</b><b id="sa">5</b>'
                '<table id="fdb"><tr id="g1" data-att="100"></tr><tr id="g2" data-att=""></tr><tr id="g3" data-att="300"></tr></table>')
        out = ds.sync_tracker_counts(page)
        for frag in ('dyn-ng">3<', 'dyn-nk">2<', 'id="sg">3<', 'id="sk">2<', 'id="st">400<', 'id="sa">200<'):
            self.assertIn(frag, out)

    def test_game_7_row_is_rebuilt_from_the_attendance_file(self):
        path = ROOT / 'news' / '2026-wnba-finals-ratings-tracker' / 'index.html'
        text = path.read_text(encoding='utf-8')
        self.assertIn('id="g2026-7"', text)
        self.assertIn('data-att="18064"', text)
        self.assertIn('data-date="2026-10-31"', text)
        self.assertIn('ATL @ <b>GSV</b>', text)
        self.assertIn('68\u201363', text)
        self.assertIn('Reg.', text)
        self.assertNotIn('Pending tip-off', text)
        self.assertNotIn('If necessary', text)
        stripped = text.replace(ds._tracker_game_row(
            next(row for row in __import__('json').loads(
                (ROOT / 'data' / 'finals-attendance.json').read_text(encoding='utf-8'))['finals']
                if row['season'] == '2026' and str(row['game']) == '7'),
        ), '')
        self.assertNotIn('id="g2026-7"', stripped)
        restored = ds.render_html(stripped, ROOT, ds.finals_series.series(ROOT))
        self.assertIn('id="g2026-7"', restored)
        self.assertEqual(ds.published_attendance_problems(ROOT), [])
        ratings = (ROOT / 'news' / '2026-wnba-finals-ratings-tracker' / 'finals-ratings.csv').read_text(encoding='utf-8')
        self.assertNotIn('Pending tip-off', ratings)
        self.assertNotIn('If necessary', ratings)
        self.assertIn('USA/CNBC/Peacock', ratings)
        self.assertIn('1,880,000', ratings)
        self.assertNotIn('Not yet released', ratings)
        self.assertIn('Updated Dec. 30, 2026, PT', text)
        self.assertNotIn('2026 playoffs: through semifinals', text)
        self.assertIn('2026 playoffs: complete through the Finals', text)
        self.assertNotIn('if the series goes', text)
        self.assertNotIn('to tie /', text)
        self.assertNotIn('Scenario, not a forecast', text)
