"""Weekly roundup layout, roster tags, and shooting-percent sort."""
import unittest
from datetime import date
from decimal import Decimal

import publish_articles
import wnbl_weekly as weekly


class SortPercentTests(unittest.TestCase):
    def test_percent_beats_makes(self):
        self.assertEqual(publish_articles.cell_sort_number('46-93, 49.5%'), 49.5)
        self.assertEqual(publish_articles.cell_sort_number('10-19'), 10.0)
        self.assertEqual(publish_articles.cell_sort_number('$1,400,000'), 1400000.0)
        self.assertEqual(publish_articles.cell_sort_number('\u221216'), -16.0)
        self.assertIsNone(publish_articles.cell_sort_number('Did not play'))

    def test_script_uses_the_same_percent_rule(self):
        script = publish_articles.sort_script()
        self.assertIn(r'(\d+(?:\.\d+)?)\s*%', script)
        self.assertIn('fcbSortTable', script)
        self.assertIn('mobile-sort', script)


class TagTests(unittest.TestCase):
    def test_bars(self):
        self.assertEqual(weekly.tag_for({'g': 44, 'mpg': 15.0}), 'Rotation')
        self.assertEqual(weekly.tag_for({'g': 44, 'mpg': 13.0}), 'Roster bubble')
        self.assertEqual(weekly.tag_for({'g': 8, 'mpg': 15.6}), 'Roster bubble')
        self.assertEqual(weekly.tag_for(None), 'Draft stash')

    def test_true_shooting(self):
        # 33 points on 19 FGA and 10 FTA: 33 / (2 * (19 + 4.4)) = 70.5 to one decimal.
        self.assertEqual(weekly.true_shooting(33, 19, 10), 70.5)


def _player(slug, name, team, ppg, tag='Roster bubble'):
    return {
        'slug': slug, 'wnba_slug': slug, 'name': name, 'team': team, 'group': 'wnba',
        'g': 6, 'minutes': 180.0, 'pts': 90, 'reb': 20, 'ast': 10, 'plus_minus': 4,
        'mpg': 30.0, 'ppg': ppg, 'rpg': 3.0, 'apg': 2.0,
        'fgm': 30, 'fga': 60, 'fg_pct': 50.0, 'fg3m': 10, 'fg3a': 20, 'fg3_pct': 50.0,
        'ftm': 10, 'fta': 12, 'ft_pct': 83.3, 'pts40': 20.0, 'fga40': 13.3, 'ts': 55.0,
        'tag': tag, 'wnba': {'team': 'ATL', 'g': 44, 'mpg': 13.0, 'ppg': 4.8, 'pts40': 14.8, 'ts': 52.0},
        'role': f'{tag}. 44 games, 13.0 minutes a game in 2026.',
        'round_games': [{
            'date': date(2026, 12, 8), 'opponent': 'Perth', 'won': True,
            'her_score': 96, 'opp_score': 82, 'pts': 33, 'reb': 8, 'ast': 6,
            'fgm': 11, 'fga': 19, 'fg3m': 2, 'fg3a': 4, 'ftm': 9, 'fta': 10, 'seconds': 2029,
            'url': 'https://www.wnbl.com.au/game?id=abc',
        }],
        'href': f'/wnba/{slug}/',
    }


class RenderTests(unittest.TestCase):
    def test_layout(self):
        players = [
            _player('isobel-borlase', 'Isobel Borlase', 'Bendigo', 22.5),
            _player('kate-martin', 'Kate Martin', 'Bendigo', 15.0),
            _player('georgia-amoore', 'Georgia Amoore', 'Perth', 17.9, 'Rotation'),
        ]
        prospect = _player('saffron-shiels', 'Saffron Shiels', 'Southside', 19.0, 'Draft stash')
        prospect['wnba_slug'] = None
        prospect['wnba'] = None
        prospect['group'] = 'prospect'
        prospect['href'] = ''
        prospect['role'] = 'Draft stash. No 2026 regular-season games.'
        state = {
            'round': 8, 'games': 47, 'last_game': date(2026, 12, 8),
            'next_round': 9, 'next_start': date(2026, 12, 11),
            'players': players, 'prospects': [prospect],
            'update_line': 'Through Round 8.',
            'updated_stamp': '2026-12-10T09:20:00+11:00',
            'stats_hash': 'abc123',
        }
        text = weekly.render(state)
        self.assertIn('title: "WNBA players in the WNBL, 2026-27"', text)
        self.assertIn('update_line: "Through Round 8."', text)
        self.assertIn('All 15 players who logged 2026 WNBA minutes and are playing in the WNBL, through Round 8.', text)
        lead = text.split('## The 15', 1)[0]
        self.assertIn('[Isobel Borlase](/wnba/isobel-borlase/) had 15 points, 7 rebounds and 6 assists as Bendigo won an eighth straight', lead)
        self.assertIn('hero_alt: "Isobel Borlase', text)
        self.assertNotIn('Georgia Amoore', lead)
        self.assertNotIn('The table is', text)
        self.assertNotIn('injur', lead.lower())
        self.assertNotIn('in the notes', text)
        self.assertIn('| Player | WNBL team | 2026 WNBA team | G | MPG | PPG | Tag | Round 8 game |', text)
        self.assertIn('Roster bubble', text)
        self.assertIn('not reported', text)
        self.assertIn('!scatter: /news/wnba-players-in-wnbl-weekly-stats/data/volume-efficiency.json', text)
        self.assertIn('mobile_sort: true', text)
        self.assertNotIn('\u2014', text)
        self.assertNotIn('balldontlie', text.lower())
        rows = weekly._csv_rows(state)
        self.assertIn('tag', rows[0])
        self.assertIn('wnba_2026_team', rows[0])
        self.assertEqual(weekly.per40(80, Decimal(40)), 80.0)


if __name__ == '__main__':
    unittest.main()
