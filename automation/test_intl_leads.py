"""The opening line is the most striking fact, and a duller update does not replace it."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import intl_leads


class LeadPicker(unittest.TestCase):
    def test_newer_duller_fact_does_not_take_the_lead(self):
        facts = [
            {'id': 'cup', 'date': '2026-12-09', 'interest': 96, 'text': 'Cup'},
            {'id': 'note', 'date': '2026-12-11', 'interest': 40, 'text': 'A quiet note'},
        ]
        self.assertEqual(intl_leads.pick(facts)['id'], 'cup')

    def test_newer_more_striking_fact_takes_the_lead(self):
        facts = [
            {'id': 'cup', 'date': '2026-12-09', 'interest': 96, 'text': 'Cup'},
            {'id': 'final', 'date': '2026-12-16', 'interest': 99, 'text': 'A bigger night'},
        ]
        self.assertEqual(intl_leads.pick(facts)['id'], 'final')

    def test_same_strength_newer_fact_wins(self):
        facts = [
            {'id': 'old', 'date': '2026-12-01', 'interest': 80, 'text': 'Old'},
            {'id': 'new', 'date': '2026-12-10', 'interest': 80, 'text': 'New'},
        ]
        self.assertEqual(intl_leads.pick(facts)['id'], 'new')

    def test_refresh_rewrites_the_active_file_when_a_better_fact_is_added(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / 'data' / 'international'
            data.mkdir(parents=True)
            facts = {
                'overseas': [
                    {'id': 'cup', 'date': '2026-12-09', 'interest': 96, 'text': 'Fenerbahçe won the Cup.'},
                ]
            }
            (data / 'lead-facts.json').write_text(json.dumps(facts), encoding='utf-8')
            first = intl_leads.refresh(root)
            self.assertEqual(first['overseas']['id'], 'cup')
            facts['overseas'].append(
                {'id': 'title', 'date': '2026-12-18', 'interest': 99, 'text': 'Fenerbahçe won the title.'}
            )
            (data / 'lead-facts.json').write_text(json.dumps(facts), encoding='utf-8')
            second = intl_leads.refresh(root)
            self.assertEqual(second['overseas']['text'], 'Fenerbahçe won the title.')
            stored = json.loads((data / 'active-leads.json').read_text(encoding='utf-8'))
            self.assertEqual(stored['overseas']['id'], 'title')


if __name__ == '__main__':
    unittest.main()
