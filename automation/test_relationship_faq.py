"""Dating and married FAQs must agree with the Couples list."""
import html
import json
import re
import unittest
from pathlib import Path

import build_couples
import build_players

ROOT = Path(__file__).resolve().parents[1]
FAQ_ITEM = re.compile(r'<div class="faq-item"><h3>(.*?)</h3><p>(.*?)</p></div>', re.S)

ALLISHA_DATING = (
    'Allisha Gray is engaged to Tim Mangum Jr. The engagement was a surprise proposal '
    'at a staged magazine shoot on March 29, 2025.'
)
ALLISHA_MARRIED = 'No. Allisha Gray is not married. She is engaged to Tim Mangum Jr.'


def _faq_json(slug: str) -> dict:
    return json.loads((ROOT / 'data' / 'wnba' / 'faq' / f'{slug}.json').read_text(encoding='utf-8'))


def _schema_faq(page: str) -> dict[str, str]:
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', page)
    if not match:
        return {}
    data = json.loads(match.group(1))
    found = {}
    for node in data.get('@graph') or []:
        if isinstance(node, dict) and node.get('@type') == 'FAQPage':
            for item in node.get('mainEntity') or []:
                found[item['name']] = item['acceptedAnswer']['text']
    return found


class RelationshipFaqTests(unittest.TestCase):
    def test_name_period_is_not_followed_by_another_period(self):
        plain = build_couples.note_html(
            {'a': 'Allisha Gray', 'b': 'Tim Mangum Jr.', 'status': 'Engaged'},
            'Tim Mangum Jr.',
            None,
        )
        self.assertEqual(
            plain,
            '<p class="relationship-note">Engaged to Tim Mangum Jr. '
            '<a href="/wnba/couples/#allisha-gray-tim-mangum-jr">Couples page</a>.</p>',
        )
        self.assertNotIn('Jr..', plain)
        linked = build_couples.note_html(
            {'a': 'Pat Player', 'b': 'Sam Suffix Jr.', 'status': 'Married'},
            'Sam Suffix Jr.',
            'sam-suffix',
        )
        self.assertIn('Married to <a href="/wnba/sam-suffix/">Sam Suffix Jr.</a> ', linked)
        self.assertNotIn('Jr..', linked)
        self.assertIn(
            'Dating Bam Adebayo. ',
            build_couples.note_html(
                {'a': 'A', 'b': 'Bam Adebayo', 'status': 'Dating'},
                'Bam Adebayo',
                None,
            ),
        )
        listed = build_couples.sentence('These marriages are confirmed on this page: Alex Example and Tim Mangum Jr.')
        self.assertEqual(listed, 'These marriages are confirmed on this page: Alex Example and Tim Mangum Jr.')
        self.assertNotIn('Jr..', listed)

    def test_denial_contradicts_a_couples_entry(self):
        reason = build_couples.relationship_faq_conflict(
            'Engaged',
            'Tim Mangum Jr.',
            'Who is Allisha Gray dating?',
            'As of late 2026, Allisha Gray has not widely publicized a confirmed dating relationship in major profiles.',
        )
        self.assertIn('Tim Mangum Jr.', reason)
        self.assertIn('engaged', reason)
        married = build_couples.relationship_faq_conflict(
            'Engaged',
            'Tim Mangum Jr.',
            'Is Allisha Gray married?',
            'There is no widely reported public record of Allisha Gray being married as of late 2026.',
        )
        self.assertIn('engaged', married)
        self.assertEqual(
            build_couples.relationship_faq_conflict(
                'Engaged', 'Tim Mangum Jr.', 'Who is Allisha Gray dating?', ALLISHA_DATING,
            ),
            '',
        )
        self.assertEqual(
            build_couples.relationship_faq_conflict(
                'Engaged', 'Tim Mangum Jr.', 'Is Allisha Gray married?', ALLISHA_MARRIED,
            ),
            '',
        )
        self.assertIn(
            'calls an engagement a marriage',
            build_couples.relationship_faq_conflict(
                'Engaged',
                'Tim Mangum Jr.',
                'Is Allisha Gray married?',
                'Yes. Allisha Gray is married to Tim Mangum Jr.',
            ),
        )

    def test_every_couples_player_faq_agrees_with_the_list(self):
        mapped = build_couples.couples_by_slug(ROOT)
        self.assertGreaterEqual(len(mapped), 15)
        problems = []
        for slug, (partner, couple) in sorted(mapped.items()):
            faq_path = ROOT / 'data' / 'wnba' / 'faq' / f'{slug}.json'
            page_path = ROOT / 'wnba' / slug / 'index.html'
            note = build_couples.note_for_slug(ROOT, slug)
            page = page_path.read_text(encoding='utf-8')
            self.assertIn(note, page, slug)
            self.assertNotIn('Jr..', page, slug)
            self.assertNotIn('Sr..', page, slug)
            if not faq_path.is_file():
                continue
            data = _faq_json(slug)
            visible = {html.unescape(q): html.unescape(a) for q, a in FAQ_ITEM.findall(page)}
            schema = _schema_faq(page)
            for item in data['items']:
                question = item['question']
                answer = item['answer']
                reason = build_couples.relationship_faq_conflict(
                    couple.get('status') or '', partner, question, answer,
                )
                if reason:
                    problems.append(f'{slug}: {question}: {reason}')
                if build_couples.relationship_question_kind(question):
                    self.assertNotIn('Jr..', answer, slug)
                    if slug in build_players.CURATED_FAQ_SLUGS:
                        self.assertEqual(visible.get(question), schema.get(question))
                        self.assertIn(question, visible, slug)
                    else:
                        self.assertNotIn(question, visible, slug)
                        self.assertNotIn(question, schema, slug)
        self.assertEqual(problems, [])

    def test_allisha_gray_page_says_engaged_not_married(self):
        profile = json.loads((ROOT / 'data' / 'wnba' / 'players' / 'allisha-gray.json').read_text(encoding='utf-8'))
        html_text, entity = build_players.faq_section(profile, ROOT)
        answers = {node['name']: node['acceptedAnswer']['text'] for node in entity['mainEntity']}
        married = answers['Is Allisha Gray married?']
        self.assertIn('announced their engagement on March 29, 2025', married)
        self.assertIn('Tim Mangum Jr.', married)
        self.assertNotIn('is married', married.casefold())
        self.assertNotIn(ALLISHA_DATING, html_text)
        self.assertNotIn(ALLISHA_MARRIED, html_text)
        self.assertEqual(
            build_players.answer_related_query(profile, 'Who is Allisha Gray dating?', ROOT),
            'Allisha Gray is engaged to Tim Mangum Jr.',
        )
        self.assertEqual(
            build_players.answer_related_query(profile, 'Is Allisha Gray married?', ROOT),
            'Allisha Gray is engaged to Tim Mangum Jr.',
        )
        page = (ROOT / 'wnba' / 'allisha-gray' / 'index.html').read_text(encoding='utf-8')
        self.assertNotIn(ALLISHA_DATING, page)
        self.assertNotIn(ALLISHA_MARRIED, page)
        self.assertIn('Engaged to Tim Mangum Jr. ', page)
        self.assertNotIn('Jr..', page)
        self.assertNotIn('not widely publicized a confirmed dating relationship', page)
        self.assertNotIn('no widely reported public record of Allisha Gray being married', page)

    def test_players_without_a_couples_entry_keep_their_wording(self):
        mapped = build_couples.couples_by_slug(ROOT)
        self.assertIn('angel-reese', mapped)
        self.assertNotIn('aaliyah-edwards', mapped)
        angel = _faq_json('angel-reese')
        angel_answers = {item['question']: item['answer'] for item in angel['items']}
        self.assertIn('Who is Angel Reese dating?', angel_answers)
        self.assertIn('Wendell Carter Jr.', angel_answers['Who is Angel Reese dating?'])
        self.assertEqual(
            build_couples.relationship_faq_conflict(
                'Dating', 'Wendell Carter Jr.',
                'Who is Angel Reese dating?', angel_answers['Who is Angel Reese dating?'],
            ),
            '',
        )
        edwards = _faq_json('aaliyah-edwards')
        # Without a Couples entry, the FAQ either leaves relationship questions out
        # or keeps the cautious no-public-record wording. It never names a partner.
        answers = {item['question']: item['answer'] for item in edwards['items']}
        dating = answers.get('Who is Aaliyah Edwards dating?')
        married = answers.get('Is Aaliyah Edwards married?')
        if dating is not None:
            self.assertIn('has not widely publicized a confirmed dating relationship', dating)
        if married is not None:
            self.assertIn('no widely reported public record', married)
        for question, answer in answers.items():
            if not build_couples.relationship_question_kind(question):
                continue
            self.assertTrue(
                'not widely publicized' in answer or 'no widely reported public record' in answer,
                question,
            )
        megan = _faq_json('megan-dileo')
        questions = [item['question'] for item in megan['items']]
        self.assertFalse(any(build_couples.relationship_question_kind(question) for question in questions))

    def test_built_output_has_no_doubled_name_period(self):
        hits = []
        for path in (ROOT / 'wnba').rglob('*.html'):
            text = path.read_text(encoding='utf-8', errors='replace')
            if 'Jr..' in text or 'Sr..' in text:
                hits.append(path.relative_to(ROOT).as_posix())
        for path in (ROOT / 'data' / 'wnba' / 'faq').glob('*.json'):
            text = path.read_text(encoding='utf-8')
            if 'Jr..' in text or 'Sr..' in text:
                hits.append(path.relative_to(ROOT).as_posix())
        self.assertEqual(hits, [])


if __name__ == '__main__':
    unittest.main()
