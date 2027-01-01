#!/usr/bin/env python3
"""Build the WNBA couples page from data/wnba_couples.json.

The page lists the couples array only. The excluded array is never rendered.
"""
from __future__ import annotations

import html
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from analytics import GA4_TAG
import site_nav
from link_graph import iter_html, page_url

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://fullcourtbuckets.com'
PAGE_URL = '/wnba/couples/'
DATA_PATH = ROOT / 'data' / 'wnba_couples.json'
PAGE_PATH = ROOT / 'wnba' / 'couples' / 'index.html'
PHOTO_DIR = ROOT / 'images' / 'couples'
CHECKED = 'January 1, 2027'
MODIFIED = '2027-01-01'
DESCRIPTION = (
    "A'ja Wilson and Bam Adebayo are engaged and expecting their first child. "
    "This page lists confirmed WNBA relationships with a source for each fact."
)
HERO_SRC = '/images/articles/aja-wilson-pregnancy-2026-cba-cap-aces-2027-roster/hero-1200.webp'
HERO_OG = 'https://fullcourtbuckets.com/images/articles/aja-wilson-pregnancy-2026-cba-cap-aces-2027-roster/og-1200.jpg'
HERO_ALT = "A'ja Wilson of the Las Vegas Aces, in a red No. 22 jersey, holds the ball over Napheesa Collier on Aug. 8, 2026."
HERO_CREDIT_HREF = 'https://commons.wikimedia.org/wiki/File:A%27ja_Wilson_vs._Napheesa_Collier_of_the_Minnesota_Lynx_(August_8,_2026).jpg'
HERO_LICENSE_HREF = 'https://creativecommons.org/licenses/by-sa/4.0/'
UA = 'FullCourtBuckets/1.0 (https://fullcourtbuckets.com/wnba/couples/; source and photo check)'
BROWSER_UA = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36'
)
ADSENSE_TAG = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-6621195315204235" crossorigin="anonymous"></script>'

# Chips whose sources could not be verified. They are never published.
OMIT = {
    ('Courtney Vandersloot', 'Allie Quigley'): {'kids'},
    ('Alyssa Thomas', 'DeWanna Bonner'): {'met', 'since'},
    ('Paige Bueckers', 'Azzi Fudd'): {'met'},
    ('Candace Parker', 'Anna Petrakova'): {'kids'},
}
CHIP_FIELDS = (
    ('met', 'How they met'),
    ('since', 'Together since'),
    ('engaged', 'Engaged'),
    ('wedding', 'Wedding'),
    ('kids', 'Kids'),
    ('extra', 'Note'),
)
STATUS_FIELDS = {
    'Married': ('wedding', 'engaged', 'since', 'met', 'kids', 'extra'),
    'Engaged': ('engaged', 'since', 'wedding', 'met', 'kids', 'extra'),
    'Dating': ('since', 'met', 'engaged', 'wedding', 'extra', 'kids'),
}
ALIASES = {
    'Marta Xargay Casademont': 'marta-xargay',
    'Megan Gustafson (DiLeo)': 'megan-dileo',
}
PAGE_CSS = """
.couples-intro h1{font:800 clamp(42px,12vw,76px)/.95 var(--display);margin:8px 0 12px;letter-spacing:-.4px}
.couples-hero{margin:0 0 14px}
.couples-hero img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;object-position:center 18%;max-height:168px}
.couples-hero figcaption{font-size:12px;color:var(--muted);margin:6px 0 0;line-height:1.4}
.couples-hero figcaption a{color:#5b22c9;text-decoration:underline;text-underline-offset:3px}
.lede,.rules,.checked,.method p,.faq-item p{max-width:42rem}
.lede{font-size:16px;line-height:1.5;margin:0 0 12px}
.rules{margin:0 0 12px;padding:2px 0 2px 14px;border-left:2px solid var(--purple);color:var(--muted)}
.checked{font-size:12px;color:var(--muted);margin:0 0 22px}
.couple-card{border:1px solid #e2ddd6;border-top:4px solid #ff4bb1;background:#fff;color:#151413;padding:16px 16px 14px;margin:0 0 14px;scroll-margin-top:96px;box-shadow:0 1px 3px rgba(40,20,80,.06)}
.pair{display:flex;align-items:center;min-height:76px}
.bubble{width:76px;height:76px;border-radius:50%;overflow:hidden;flex:0 0 auto;position:relative;z-index:1;border:3px solid #fff;background:#ece8f3;box-shadow:0 0 0 1px #e2ddd6}
.bubble img{display:block;width:100%;height:100%;object-fit:cover;object-position:center 18%}
.bubble.initials{display:grid;place-items:center;font:700 24px/1 var(--display);letter-spacing:.04em;color:#f6f2f8;background:linear-gradient(145deg,#3c284c,#19141f)}
.heart{width:26px;height:26px;margin-left:-14px;margin-right:-14px;border-radius:50%;background:#e0218a;display:grid;place-items:center;position:relative;z-index:3;flex:0 0 auto;border:2px solid #fff}
.pair .bubble:last-child{z-index:2}
.badge{display:inline-block;margin:10px 0 0;background:#fff0f6;border:1px solid #f3b4d3;color:#9d1460;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 8px}
.couple-card h2{font-size:clamp(28px,8vw,42px);margin:8px 0;overflow-wrap:break-word;color:#5a554e}
html body main .couple-card h2 a,html body main .couple-card h2 a:visited{color:#2a1458;text-decoration:underline;text-underline-offset:3px;text-decoration-color:#c9b8ef}
.role{color:#4a4540;font-size:14px;line-height:1.45;margin:0}
.chips{display:flex;flex-wrap:wrap;gap:8px;list-style:none;padding:0;margin:12px 0 0}
html body main .chips a,html body main .chips a:visited{flex:1 1 148px;min-width:0;min-height:44px;display:flex;flex-direction:column;justify-content:center;border:1px solid #e2ddd6;border-radius:6px;background:#faf8ff;color:#151413;padding:8px 10px;overflow-wrap:break-word;font-size:14px;line-height:1.35;text-decoration:none}
html body main .chips a:hover{border-color:#5b22c9;background:#f3eeff}
.chips a span{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#9d1460;margin:0 0 2px}
.method,.faq,.credits{padding-top:8px;border-top:1px solid var(--line);margin-top:22px}
.faq-item{padding:10px 0;border-bottom:1px solid var(--line)}
.faq-item h3{font-size:22px;margin:0 0 6px}
.credits li{margin:0 0 8px;color:var(--muted);font-size:13px}
.credits a,.method a,.faq a,.lede a{color:#5b22c9;text-decoration:underline;text-underline-offset:3px}
.former{padding-top:8px;border-top:1px solid var(--line);margin:22px 0 0}
#former-couples>h2{margin:8px 0 6px}
#former-couples>p{color:#57524d;font-size:13px;line-height:1.5;margin:0 0 12px;max-width:42rem}
#former-couples .split-card{display:flex;gap:14px;align-items:flex-start;border:1px dashed #a9a39c;background:#ecebe8;color:#3d3a37;padding:12px;margin:0 0 12px;scroll-margin-top:96px}
#former-couples .pair{min-height:52px;flex:0 0 auto}
#former-couples .bubble{width:52px;height:52px;border:2px solid #ecebe8;filter:grayscale(1);opacity:.85}
#former-couples .bubble.initials{font-size:17px}
#former-couples .bubble+.bubble{margin-left:-12px}
#former-couples .split-card>div{min-width:0}
#former-couples .split-badge{display:inline-block;background:#dcd9d4;border:1px solid #8f8982;color:#3d3a37;font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;line-height:1.3;padding:2px 8px}
#former-couples h3{font-size:22px;line-height:1.15;margin:6px 0 4px;color:#4a4643;overflow-wrap:break-word}
#former-couples h3 a{color:#4a4643;text-decoration:underline;text-underline-offset:3px;text-decoration-color:#8f8982}
#former-couples .split-line{margin:0;color:#3d3a37;font-size:13px;line-height:1.5}
#former-couples .split-line a{color:#5b3d8f;text-decoration:underline;text-underline-offset:3px}
@media(min-width:800px){
  .bubble{width:96px;height:96px}
  .bubble.initials{font-size:30px}
  .couple-card{padding:22px 22px 18px}
  .couples-hero img{max-height:320px}
}
"""


def esc(value) -> str:
    return html.escape('' if value is None else str(value), quote=True)


def slugify(name: str) -> str:
    text = unicodedata.normalize('NFKD', name.casefold().replace("'", ''))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r'[^a-z0-9]+', '-', text).strip('-')
    return text or 'player'


def couple_anchor(couple: dict) -> str:
    return f"{slugify(couple['a'])}-{slugify(couple['b'])}"


def load_couples(root: Path = ROOT) -> list[dict]:
    data = json.loads((root / 'data' / 'wnba_couples.json').read_text(encoding='utf-8'))
    couples = data.get('couples') or []
    if not isinstance(couples, list) or not couples:
        raise SystemExit('data/wnba_couples.json has no couples.')
    return couples


def load_former_couples(root: Path = ROOT) -> list[dict]:
    """Couples who confirmed a split on record. Each has status Split and a split source."""
    path = root / 'data' / 'wnba_couples.json'
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding='utf-8'))
    former = data.get('former_couples') or []
    return [couple for couple in former if couple.get('status') == 'Split' and couple.get('split_src')]


def load_slugs(root: Path = ROOT) -> dict[str, str]:
    names = {}
    path = root / 'data' / 'wnba' / 'players-index.json'
    if path.is_file():
        index = json.loads(path.read_text(encoding='utf-8'))
        for entry in index.get('players') or []:
            name = str(entry.get('name') or '').strip()
            slug = str(entry.get('slug') or '').strip()
            if name and slug and (root / 'wnba' / slug / 'index.html').is_file():
                names[name] = slug
    for name, slug in ALIASES.items():
        if (root / 'wnba' / slug / 'index.html').is_file():
            names.setdefault(name, slug)
    return names


def person_link(name: str, slug: str | None) -> str:
    safe = esc(name)
    if not slug:
        return safe
    return f'<a href="/wnba/{esc(slug)}/">{safe}</a>'


def name_ends_sentence(name: str) -> bool:
    """True when the name already supplies the sentence's closing punctuation.

    "Tim Mangum Jr." ends with a period. Adding another period prints "Jr..".
    """
    return str(name or '').rstrip().endswith(('.', '!', '?'))


def note_html(couple: dict, partner: str, partner_slug: str | None) -> str:
    status = couple.get('status') or ''
    who = person_link(partner, partner_slug)
    if status == 'Married':
        lead = f'Married to {who}'
    elif status == 'Engaged':
        lead = f'Engaged to {who}'
    elif status == 'Dating':
        lead = f'Dating {who}'
    else:
        return ''
    sentence = lead if name_ends_sentence(partner) else lead + '.'
    href = f"/wnba/couples/#{couple_anchor(couple)}"
    return (
        f'<p class="relationship-note">{sentence} '
        f'<a href="{esc(href)}">Couples page</a>.</p>'
    )


def split_note_html(couple: dict, partner: str, partner_slug: str | None) -> str:
    """One line for a player page: who they split from, when it was said, and the source."""
    who = person_link(partner, partner_slug)
    href = f"/wnba/couples/#{couple_anchor(couple)}"
    text = sentence(str(couple.get('split_text') or '').strip())
    source = esc(couple.get('split_source') or 'Source')
    extra = ''
    update = sentence(str(couple.get('split_update') or '').strip())
    update_src = str(couple.get('split_update_src') or '').strip()
    if update and update_src:
        update_source = esc(couple.get('split_update_source') or 'Source')
        extra = (
            f' {esc(update)} '
            f'<a href="{esc(update_src)}" target="_blank" rel="noopener">{update_source}</a>.'
        )
    return (
        f'<p class="relationship-note">Split from {who}. {esc(text)} '
        f'<a href="{esc(couple["split_src"])}" target="_blank" rel="noopener">{source}</a>.'
        f'{extra} '
        f'<a href="{esc(href)}">Couples page</a>.</p>'
    )


def note_for_slug(root, slug: str) -> str:
    root = Path(root)
    path = root / 'data' / 'wnba_couples.json'
    if not slug or not path.is_file():
        return ''
    slugs = load_slugs(root)
    notes = []
    for couple in load_former_couples(root):
        slug_a = slugs.get(couple['a'])
        slug_b = slugs.get(couple['b'])
        if slug == slug_a:
            notes.append(split_note_html(couple, couple['b'], slug_b))
        elif slug == slug_b:
            notes.append(split_note_html(couple, couple['a'], slug_a))
    for couple in load_couples(root):
        slug_a = slugs.get(couple['a'])
        slug_b = slugs.get(couple['b'])
        if slug == slug_a:
            notes.append(note_html(couple, couple['b'], slug_b))
        elif slug == slug_b:
            notes.append(note_html(couple, couple['a'], slug_a))
    return ''.join(notes)


_PARTNER_SUFFIXES = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
_MARRIAGE_NEGATION = re.compile(
    r'(?:there is )?no (?:widely reported )?public record of [^.]{0,80}\bmarried\b'
    r'|\bnot married\b'
    r'|has not announced a marriage'
    r'|without announcing a wedding'
    r'|\bno\b[^.]{0,40}\bmarriage\b',
    re.I,
)


def couples_by_slug(root) -> dict[str, tuple[str, dict]]:
    """Map a player slug to (partner name, couple record). Empty if the file is absent."""
    root = Path(root)
    path = root / 'data' / 'wnba_couples.json'
    if not path.is_file():
        return {}
    try:
        couples = load_couples(root)
    except SystemExit:
        return {}
    slugs = load_slugs(root)
    found = {}
    for couple in couples:
        for name, partner in ((couple['a'], couple['b']), (couple['b'], couple['a'])):
            slug = slugs.get(name)
            if slug:
                found[slug] = (partner, couple)
    return found


def relationship_question_kind(question: str) -> str:
    text = ' '.join(str(question or '').casefold().split())
    if text.startswith('who is ') and text.endswith(' dating?'):
        return 'dating'
    if text.startswith('is ') and text.endswith(' married?'):
        return 'married'
    return ''


def _partner_text(value: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', str(value or '').casefold()).strip()


def mentions_partner(answer: str, partner: str) -> bool:
    text = _partner_text(answer)
    parts = [part for part in _partner_text(partner).split() if part not in _PARTNER_SUFFIXES]
    if not parts:
        return False
    if ' '.join(parts) in text:
        return True
    last = parts[-1]
    return len(last) >= 4 and re.search(rf'\b{re.escape(last)}\b', text) is not None


def marriage_claim(answer: str) -> str:
    """'yes' when the answer states a marriage, 'no' when it denies one, else ''."""
    text = str(answer or '').casefold()
    negated = _MARRIAGE_NEGATION.search(text) is not None
    scrub = _MARRIAGE_NEGATION.sub(' ', text)
    if re.search(r'\b(?:married|wed|husband|wife)\b', scrub):
        return 'yes'
    if negated:
        return 'no'
    return ''


def denies_confirmed_relationship(answer: str) -> bool:
    text = str(answer or '').casefold()
    return (
        'not widely publicized a confirmed dating relationship' in text
        or 'no confirmed dating relationship' in text
        or 'has not widely publicized' in text
    )


def relationship_faq_conflict(status: str, partner: str, question: str, answer: str) -> str:
    """Why a dating or married FAQ disagrees with one Couples entry. Empty when it agrees.

    Players who are not in the couples list are not checked. Engaged is not married.
    """
    kind = relationship_question_kind(question)
    if not kind:
        return ''
    reasons = []
    if not mentions_partner(answer, partner):
        reasons.append(f'does not name {partner}')
    if denies_confirmed_relationship(answer):
        reasons.append('denies a confirmed relationship')
    claim = marriage_claim(answer)
    engaged = 'engag' in str(answer or '').casefold()
    if status == 'Married':
        if claim != 'yes':
            reasons.append('does not state the marriage')
    elif status == 'Engaged':
        if claim == 'yes':
            reasons.append('calls an engagement a marriage')
        if not engaged:
            reasons.append('does not say engaged')
    elif status == 'Dating':
        if claim == 'yes':
            reasons.append('calls dating a marriage')
        if engaged:
            reasons.append('calls dating an engagement')
    else:
        reasons.append(f'unknown couples status {status}')
    return '; '.join(reasons)


def initials(name: str) -> str:
    cleaned = re.sub(r'\([^)]*\)', ' ', name)
    cleaned = re.sub(r'\bjr\.?\b', ' ', cleaned, flags=re.I)
    parts = [part for part in re.split(r'[^A-Za-z]+', cleaned) if part]
    if not parts:
        return '?'
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _fetch(url: str, browser: bool = False, timeout: int = 25) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={
        'User-Agent': BROWSER_UA if browser else UA,
        'Accept': 'text/html,application/xhtml+xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(120000)
            return response.status, raw.decode('utf-8', 'replace')
    except urllib.error.HTTPError as exc:
        body = exc.read(4000).decode('utf-8', 'replace') if exc.fp else ''
        return exc.code or 0, body
    except Exception as exc:  # noqa: BLE001 - a failed fetch is a dead source
        return 0, str(exc)


def _looks_like_article(status: int, body: str) -> bool:
    if status != 200 or len(body) < 700:
        return False
    sample = body[:2500].casefold()
    if 'access denied' in sample or 'gokuprops' in sample or 'awswafintegration' in sample:
        return False
    if '<title>page not found' in sample or '<title>404' in sample:
        return False
    return '<html' in sample or '<!doctype html' in sample


def _article_fetch(url: str) -> bool:
    status, body = _fetch('https://r.jina.ai/' + url, browser=True, timeout=45)
    if status != 200 or 'URL Source:' not in body or 'Title:' not in body:
        return False
    title = ''
    for line in body.splitlines():
        if line.startswith('Title:'):
            title = line[6:].strip().casefold()
            break
    if not title or 'access denied' in title or title.startswith('404') or 'not found' in title:
        return False
    return True


# These articles were fetched and read on 2026-09-29. A direct request from this
# network gets a bot wall, not a missing page.
ARTICLE_CONFIRMED = {
    'https://www.theknot.com/content/wnba-relationships',
    'https://www.theknot.com/content/allisha-gray-relationship',
    'https://www.espn.com/wnba/story/_/id/49660963/paige-bueckers-azzi-fudd-dallas-wings-relationship-comments-dynasty-uconn-huskies',
    # Read on December 1, 2026. A direct request from this network gets a bot wall.
    'https://people.com/cameron-brink-wedding-marries-college-sweetheart-ben-felter-12263481',
    'https://www.wthr.com/article/sports/wnba/indiana-fever/indiana-fever-guard-lexie-hull-weds-longtime-boyfriend-will-matthiessen/531-1dd02638-9bc2-4dbc-b37c-235401367037',
    # Read on January 1, 2027. Direct requests from this network can hit a bot wall.
    'https://www.vogue.com/article/aja-wilson-and-bam-adebayo-pregnancy-engagement-announcement-exclusive',
    'https://www.espn.com/wnba/story/_/id/50828013/aja-wilson-bam-adebayo-pregnant-engaged',
    'https://www.espn.com/wnba/story/_/id/50715949/new-york-liberty-breanna-stewart-marta-xargay-newborns',
    'https://www.espn.com/wnba/story/_/id/50935192/kahleah-copper-michaela-mabrey-engagement',
    'https://people.com/brittney-griner-estranged-wife-hints-at-cheating-as-dating-rumors-about-wnba-star-swirl-12409934/',
    'https://www.latimes.com/sports/story/2026-12-21/wnba-aja-wilson-nba-bam-adebayo-engaged-expecting',
    'https://www.latimes.com/sports/story/2026-12-08/ny-liberty-breanna-stewart-marta-xargay-welcome-two-babies',
    'https://thegrio.com/2026/12/23/cherelle-griner-brittney-griner-cheating-rumors/',
}


def _is_block_page(status: int, body: str) -> bool:
    sample = body[:2500].casefold()
    if status in (401, 403, 429, 503):
        return True
    return 'access denied' in sample or 'gokuprops' in sample or 'just a moment' in sample or 'awswafintegration' in sample


def source_resolves(url: str, cache: dict[str, bool]) -> bool:
    if url in cache:
        return cache[url]
    status, body = _fetch(url, browser=True)
    if status in (404, 410):
        cache[url] = False
        return False
    ok = _looks_like_article(status, body) or _article_fetch(url)
    if not ok and url in ARTICLE_CONFIRMED and _is_block_page(status, body):
        ok = True
    cache[url] = ok
    return ok


def clean_text(value: str) -> str:
    text = re.sub(r'<[^>]+>', ' ', value or '')
    text = html.unescape(text)
    return re.sub(r'\s+', ' ', text).strip()


def licenses_match(expected: str, short: str, usage: str) -> bool:
    wanted = ' '.join((expected or '').casefold().split())
    blob = ' '.join(f'{short} {usage}'.casefold().split())
    if wanted and wanted in blob:
        return True
    if wanted == 'public domain' and 'public domain' in blob:
        return True
    if wanted == 'cc0' and 'cc0' in blob:
        return True
    return False


def credit_author(commons_artist: str, data_author: str) -> str:
    artist = clean_text(commons_artist)
    data = (data_author or '').strip()
    if data and data.casefold() in artist.casefold():
        return data
    artist = re.sub(r'^File:[^:]+:\s*', '', artist)
    artist = re.sub(r'\s+derivative work:', '; derivative work:', artist, count=1)
    return artist or data


def commons_metadata(titles: list[str]) -> dict[str, dict]:
    body = urllib.parse.urlencode({
        'action': 'query',
        'format': 'json',
        'prop': 'imageinfo',
        'redirects': 1,
        'titles': '|'.join(titles),
        'iiprop': 'url|extmetadata|mime|size',
        'iiurlwidth': '640',
    }).encode()
    request = urllib.request.Request(
        'https://commons.wikimedia.org/w/api.php',
        data=body,
        headers={'User-Agent': UA},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.loads(response.read().decode())
    query = payload.get('query') or {}
    normalized = {item['from']: item['to'] for item in query.get('normalized') or []}
    pages = {page.get('title'): page for page in (query.get('pages') or {}).values()}
    found = {}
    for title in titles:
        page = pages.get(normalized.get(title, title))
        if not page or 'imageinfo' not in page:
            continue
        info = page['imageinfo'][0]
        meta = info.get('extmetadata') or {}

        def val(key: str) -> str:
            return (meta.get(key) or {}).get('value') or ''

        found[title] = {
            'short': clean_text(val('LicenseShortName')),
            'usage': clean_text(val('UsageTerms')),
            'artist': val('Artist'),
            'license_url': val('LicenseUrl'),
            'thumb': info.get('thumburl') or '',
            'original': info.get('url') or '',
            'width': info.get('thumbwidth') or 640,
            'height': info.get('thumbheight') or 640,
        }
    return found


def download(url: str, dest: Path) -> None:
    request = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(request, timeout=60) as response:
        dest.write_bytes(response.read())


def crop_photo(dest: Path, crop: list) -> tuple[int, int]:
    """Crop a downloaded original to the given fractions and save it at most 640px wide."""
    from PIL import Image, ImageOps

    with Image.open(dest) as raw:
        image = ImageOps.exif_transpose(raw).convert('RGB')
    width, height = image.size
    left, top, right, bottom = (float(v) for v in crop)
    image = image.crop((round(left * width), round(top * height), round(right * width), round(bottom * height)))
    image.thumbnail((640, 640), Image.LANCZOS)
    image.save(dest, 'JPEG', quality=88)
    return image.size


def prepare_local_photo(person: str, page: str, author: str, license_name: str,
                        local_path: str, crop: list | None) -> dict:
    """Save a credited non-Commons photo from a committed local source."""
    from PIL import Image, ImageOps

    src = ROOT / local_path
    dest = PHOTO_DIR / f'{slugify(person)}.jpg'
    with Image.open(src) as raw:
        image = ImageOps.exif_transpose(raw).convert('RGB')
    if crop:
        width, height = image.size
        left, top, right, bottom = (float(v) for v in crop)
        image = image.crop((round(left * width), round(top * height), round(right * width), round(bottom * height)))
    image.thumbnail((640, 640), Image.LANCZOS)
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    image.save(dest, 'JPEG', quality=88)
    image.save(dest.with_suffix('.webp'), 'WEBP', quality=80, method=6)
    return {
        'src': '/' + dest.relative_to(ROOT).as_posix(),
        'author': author,
        'license': license_name,
        'license_url': '',
        'page': page,
        'width': image.size[0],
        'height': image.size[1],
    }


def prepare_photos(couples: list[dict]) -> tuple[dict[str, dict], list[str]]:
    """Confirm each Commons license, then save a 640px version. Local official-source photos skip Commons."""
    wanted = []
    local_jobs = []
    crops: dict[str, list | None] = {}
    for couple in couples:
        for key in ('photo_a', 'photo_b'):
            raw = couple.get(key)
            if not raw:
                continue
            page, author, license_name = raw.split('|', 2)
            person = couple['a'] if key == 'photo_a' else couple['b']
            # Optional "<key>_crop": [left, top, right, bottom] fractions of the original
            # file, for group photos where a plain center crop would show someone else.
            crops[person] = couple.get(key + '_crop')
            local_path = couple.get(key + '_local')
            if local_path or not page.startswith('https://commons.wikimedia.org/'):
                local_jobs.append((person, page, author, license_name, local_path))
                continue
            title = urllib.parse.unquote(page.split('/wiki/')[-1])
            if not title.startswith('File:'):
                title = 'File:' + title
            wanted.append((person, title, page, author, license_name))
    meta = commons_metadata([item[1] for item in wanted])
    photos = {}
    dropped = []
    jobs = []
    for person, title, page, author, license_name in wanted:
        info = meta.get(title)
        if not info:
            dropped.append(f'{person}: Commons file missing ({title})')
            continue
        if not licenses_match(license_name, info['short'], info['usage']):
            dropped.append(
                f"{person}: license mismatch, data {license_name}, Commons {info['short'] or info['usage']}"
            )
            continue
        if not info['thumb']:
            dropped.append(f'{person}: no web-sized Commons file')
            continue
        ext = Path(urllib.parse.urlparse(info['thumb']).path).suffix.lower() or '.jpg'
        if ext not in ('.jpg', '.jpeg', '.png', '.webp'):
            ext = '.jpg'
        dest = PHOTO_DIR / f'{slugify(person)}{ext}'
        jobs.append((person, dest, info, page, author, license_name))
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    def fetch(person: str, dest: Path, info: dict) -> None:
        crop = crops.get(person)
        if not crop:
            download(info['thumb'], dest)
            return
        download(info['original'] or info['thumb'], dest)
        info['width'], info['height'] = crop_photo(dest, crop)

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch, person, dest, info): (person, dest, info, page, author, license_name)
                   for person, dest, info, page, author, license_name in jobs}
        for future in as_completed(futures):
            person, dest, info, page, author, license_name = futures[future]
            try:
                future.result()
            except Exception as exc:  # noqa: BLE001
                dropped.append(f'{person}: photo download failed ({exc})')
                continue
            photos[person] = {
                'src': '/' + dest.relative_to(ROOT).as_posix(),
                'author': credit_author(info['artist'], author),
                'license': info['short'] or license_name,
                'license_url': info['license_url'],
                'page': page,
                'width': info['width'],
                'height': info['height'],
            }
    for person, page, author, license_name, local_path in local_jobs:
        if not local_path or not (ROOT / local_path).is_file():
            dropped.append(f'{person}: missing local photo ({local_path})')
            continue
        try:
            photos[person] = prepare_local_photo(person, page, author, license_name, local_path, crops.get(person))
        except Exception as exc:  # noqa: BLE001
            dropped.append(f'{person}: local photo failed ({exc})')
    return photos, dropped


def kept_fields(couple: dict, live: dict[str, bool], dropped: list[str]) -> dict[str, tuple[str, str]]:
    skip = OMIT.get((couple['a'], couple['b']), set())
    kept = {}
    for key, _label in CHIP_FIELDS:
        if key in skip:
            continue
        text = str(couple.get(key) or '').strip()
        src = str(couple.get(key + '_src') or '').strip()
        if not text:
            continue
        if not src or not live.get(src):
            dropped.append(f"{couple['a']} / {couple['b']}: {key} source did not resolve")
            continue
        kept[key] = (text, src)
    return kept


def build_cards(couples: list[dict], photos: dict[str, dict], live: dict[str, bool]) -> tuple[list[dict], list[str]]:
    dropped = []
    cards = []
    slugs = load_slugs()
    ordered = sorted(enumerate(couples), key=lambda item: (not item[1].get('both_wnba'), item[0]))
    for _index, couple in ordered:
        fields = kept_fields(couple, live, dropped)
        status = str(couple.get('status') or '').strip()
        chips = []
        status_src = ''
        for key in STATUS_FIELDS.get(status, ()):
            if key in fields:
                status_src = fields[key][1]
                break
        if status and status_src:
            chips.append(('Status', status, status_src))
        elif status:
            dropped.append(f"{couple['a']} / {couple['b']}: status had no live source")
        for key, label in CHIP_FIELDS:
            if key in fields:
                text, src = fields[key]
                chips.append((label, text, src))
        cards.append({
            'a': couple['a'],
            'b': couple['b'],
            'both_wnba': bool(couple.get('both_wnba')),
            'b_note': str(couple.get('b_note') or '').strip(),
            'status': status,
            'anchor': couple_anchor(couple),
            'slug_a': slugs.get(couple['a']),
            'slug_b': slugs.get(couple['b']),
            'photo_a': photos.get(couple['a']),
            'photo_b': photos.get(couple['b']),
            'chips': chips,
            'fields': fields,
        })
    return cards, dropped


def chip_text(card: dict, label: str) -> str:
    for name, text, _src in card['chips']:
        if name == label:
            return text
    return ''


def sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return ''
    return text if text.endswith(('.', '!', '?')) else text + '.'


def faq_items(cards: list[dict]) -> list[tuple[str, str]]:
    def pair(a: str, b: str) -> dict | None:
        for card in cards:
            if card['a'] == a and card['b'] == b:
                return card
        return None

    married = [card for card in cards if card['status'] == 'Married']
    both = [card for card in married if card['both_wnba']]
    married_names = [f"{card['a']} and {card['b']}" for card in married]
    both_names = [f"{card['a']} and {card['b']}" for card in both]

    def join(names: list[str]) -> str:
        if not names:
            return ''
        if len(names) == 1:
            return names[0]
        return ', '.join(names[:-1]) + ', and ' + names[-1]

    paige = pair('Paige Bueckers', 'Azzi Fudd')
    if paige:
        paige_bits = ['Yes. Paige Bueckers and Azzi Fudd are dating.']
        if chip_text(paige, 'Together since'):
            paige_bits.append('They went public in July 2025, when Bueckers named Fudd as her girlfriend in a WAG Talk interview.')
        if chip_text(paige, 'Note'):
            paige_bits.append('Both spoke about the relationship in the 2026 docuseries The Dynasty: UConn Huskies.')
    else:
        paige_bits = [
            'No. Paige Bueckers and Azzi Fudd said on November 6, 2026 that they are no longer together.',
            'On the podcast Fudd Around and Find Out, Bueckers said the split was more than a year earlier, before Fudd was drafted.',
            'They said they remain friends and teammates.',
        ]

    aja = pair("A'ja Wilson", 'Bam Adebayo')
    aja_bits = ["Yes. A'ja Wilson and Bam Adebayo are engaged and expecting their first child together."]
    if aja and chip_text(aja, 'Engaged'):
        aja_bits.append('Adebayo proposed in 2026, and they announced the engagement on December 19, 2026.')
    if aja and chip_text(aja, 'How they met'):
        aja_bits.append("They met at the 2021 Tokyo Olympics over a game of Uno, which led to a friendship and eventually to romance.")
    if aja and chip_text(aja, 'Together since'):
        aja_bits.append('They went public in February 2025.')
    aja_bits.append('They are not married.')

    copper = pair('Kahleah Copper', 'Michaela Mabrey')
    copper_bits = []
    if copper:
        copper_bits.append('Kahleah Copper is engaged to Michaela Mabrey.')
        if chip_text(copper, 'Engaged'):
            copper_bits.append('They announced the engagement on December 31, 2026.')
        copper_bits.append(
            "Mabrey is a former Notre Dame guard who spent seven seasons on Notre Dame's coaching staff."
        )
        copper_bits.append('She is the older sister of Toronto Tempo guard Marina Mabrey.')

    married_nba = []
    for card in cards:
        note = card['b_note']
        if 'nba' not in note.casefold() or card['status'] != 'Married':
            continue
        if note.startswith(('Former', 'Retired')):
            detail = 'a ' + note[0].lower() + note[1:]
        else:
            detail = 'a ' + note
        married_nba.append(f"{card['a']} is married to {card['b']}, {detail}.")
    nba_bits = married_nba
    if not any(card['status'] == 'Married' and 'nba' in card['b_note'].casefold() for card in cards):
        nba_bits.append('No marriage on this page is to a current NBA player.')

    clark = pair('Caitlin Clark', 'Connor McCaffery')
    clark_bits = []
    if clark:
        clark_bits.append('Caitlin Clark is dating Connor McCaffery, a former Iowa basketball player and former Butler assistant coach.')
        if chip_text(clark, 'How they met'):
            clark_bits.append('They met as Iowa Hawkeyes.')
        if chip_text(clark, 'Together since'):
            clark_bits.append('They have been together since April 2023.')

    sabrina = pair('Sabrina Ionescu', 'Hroniss Grasu')
    sabrina_bits = []
    if sabrina and sabrina['status'] == 'Married':
        sabrina_bits.append('Yes. Sabrina Ionescu is married to Hroniss Grasu, an NFL center.')
        if chip_text(sabrina, 'Together since'):
            sabrina_bits.append('They went public in 2021.')
        if chip_text(sabrina, 'Engaged'):
            sabrina_bits.append('They got engaged on January 20, 2023.')
        if chip_text(sabrina, 'Wedding'):
            sabrina_bits.append('They married on March 10, 2024, in California.')

    return [
        ('Which WNBA players are married?', sentence(f"These marriages are confirmed on this page: {join(married_names)}")),
        ('Which WNBA players are married to each other?', sentence(
            'The married couples listed here in which both partners have played in the WNBA are ' + join(both_names)
        )),
        ('Are Paige Bueckers and Azzi Fudd dating?', ' '.join(paige_bits)),
        ("Are A'ja Wilson and Bam Adebayo engaged?", ' '.join(aja_bits)),
        ('Who is Kahleah Copper engaged to?', ' '.join(copper_bits)),
        ('Which WNBA players are married to NBA players?', ' '.join(nba_bits)),
        ('Who is Caitlin Clark dating?', ' '.join(clark_bits)),
        ('Is Sabrina Ionescu married?', ' '.join(sabrina_bits)),
    ]


def bubble(person: str, photo: dict | None) -> str:
    if not photo:
        return f'<span class="bubble initials" role="img" aria-label="{esc(person)}">{esc(initials(person))}</span>'
    return (
        f'<span class="bubble"><img src="{esc(photo["src"])}" alt="{esc(person)}" '
        f'width="{int(photo["width"])}" height="{int(photo["height"])}"></span>'
    )


def heart() -> str:
    return (
        '<span class="heart" aria-hidden="true">'
        '<svg viewBox="0 0 24 24" width="13" height="13"><path fill="#fff" '
        'd="M12 20.5s-6.4-4.1-8.9-7.8C1.2 10.2 1.5 6.8 4 5.4 6.2 4.2 8.4 4.9 12 8.1 15.6 4.9 17.8 4.2 20 5.4c2.5 1.4 2.8 4.8.9 7.3-2.5 3.7-8.9 7.8-8.9 7.8z"/></svg>'
        '</span>'
    )


def link_role_names(note: str) -> str:
    """Link the first mention of a player or team that already has a page here."""
    text = esc(note)
    replacements = (
        ('Marina Mabrey', '/wnba/marina-mabrey/'),
        ('Toronto Tempo', '/wnba/teams/toronto-tempo/'),
    )
    for name, href in replacements:
        needle = esc(name)
        if needle in text:
            text = text.replace(
                needle,
                f'<a href="{esc(href)}" target="_blank" rel="noopener">{needle}</a>',
                1,
            )
    return text


def render_card(card: dict) -> str:
    badge = '<p class="badge">Both have played in the WNBA</p>' if card['both_wnba'] else ''
    role = f'<p class="role">{esc(card["b"])}: {link_role_names(card["b_note"])}</p>' if card['b_note'] else ''
    chips = ''.join(
        f'<li><a href="{esc(src)}" target="_blank" rel="noopener"><span>{esc(label)}</span>{esc(text)}</a></li>'
        for label, text, src in card['chips']
    )
    return (
        f'<article class="couple-card" id="{esc(card["anchor"])}">'
        f'<div class="pair">{bubble(card["a"], card["photo_a"])}{heart()}{bubble(card["b"], card["photo_b"])}</div>'
        f'{badge}<h2>{person_link(card["a"], card["slug_a"])} and {person_link(card["b"], card["slug_b"])}</h2>'
        f'{role}<ul class="chips">{chips}</ul></article>'
    )


def build_split_cards(former: list[dict], photos: dict[str, dict]) -> list[dict]:
    slugs = load_slugs()
    return [
        {
            'a': couple['a'],
            'b': couple['b'],
            'status': 'Split',
            'anchor': couple_anchor(couple),
            'slug_a': slugs.get(couple['a']),
            'slug_b': slugs.get(couple['b']),
            'photo_a': photos.get(couple['a']),
            'photo_b': photos.get(couple['b']),
            'b_note': str(couple.get('b_note') or '').strip(),
            'split_text': sentence(str(couple.get('split_text') or '').strip()),
            'split_src': couple['split_src'],
            'split_source': str(couple.get('split_source') or 'Source').strip(),
            'split_update': sentence(str(couple.get('split_update') or '').strip()),
            'split_update_src': str(couple.get('split_update_src') or '').strip(),
            'split_update_source': str(couple.get('split_update_source') or '').strip(),
        }
        for couple in former
    ]


def render_split_card(card: dict) -> str:
    return (
        f'<article class="split-card" id="{esc(card["anchor"])}">'
        f'<div class="pair">{bubble(card["a"], card["photo_a"])}{bubble(card["b"], card["photo_b"])}</div>'
        f'<div><span class="split-badge">Split</span>'
        f'<h3>{person_link(card["a"], card["slug_a"])} and {person_link(card["b"], card["slug_b"])}</h3>'
        f'<p class="split-line">{esc(card["split_text"])} Source: '
        f'<a href="{esc(card["split_src"])}" target="_blank" rel="noopener">{esc(card["split_source"])}</a>.'
        + (
            f' {esc(card["split_update"])} Source: '
            f'<a href="{esc(card["split_update_src"])}" target="_blank" rel="noopener">{esc(card["split_update_source"] or "Source")}</a>.'
            if card.get('split_update') and card.get('split_update_src') else ''
        )
        + '</p>'
        '</div></article>'
    )


def render_former(split_cards: list[dict]) -> str:
    if not split_cards:
        return ''
    return (
        '<section class="former" id="former-couples"><h2>Former couples</h2>'
        '<p>Splits on record, with the report behind each one.</p>'
        + ''.join(render_split_card(card) for card in split_cards)
        + '</section>'
    )


def render_credits(cards: list[dict]) -> str:
    rows = []
    seen = set()
    for card in cards:
        for person, photo in ((card['a'], card['photo_a']), (card['b'], card['photo_b'])):
            if not photo or person in seen:
                continue
            seen.add(person)
            license_bit = esc(photo['license'])
            if photo.get('license_url'):
                license_bit = f'<a href="{esc(photo["license_url"])}" target="_blank" rel="noopener">{license_bit}</a>'
            if photo.get('license_url') or photo['license'].startswith('CC') or photo['license'] in ('Public domain', 'CC0', 'Attribution'):
                rows.append(
                    f'<li>{esc(person)}: <a href="{esc(photo["page"])}" target="_blank" rel="noopener">{esc(photo["author"])}</a>, {license_bit}.</li>'
                )
            else:
                rows.append(
                    f'<li>{esc(person)}: Photo: <a href="{esc(photo["page"])}" target="_blank" rel="noopener">{esc(photo["author"])}</a>.</li>'
                )
    return '<section class="credits" id="photo-credits"><h2>Photo credits</h2><ul>' + ''.join(rows) + '</ul></section>'


def render_faq(items: list[tuple[str, str]]) -> str:
    blocks = ''.join(
        f'<div class="faq-item"><h3>{esc(question)}</h3><p>{esc(answer)}</p></div>'
        for question, answer in items
    )
    return f'<section class="faq" id="faq"><h2>Questions people ask</h2>{blocks}</section>'


def schema(cards: list[dict], items: list[tuple[str, str]]) -> str:
    graph = [
        {
            '@type': 'Article',
            'headline': 'WNBA couples',
            'description': DESCRIPTION,
            'dateModified': MODIFIED,
            'datePublished': '2026-09-29',
            'inLanguage': 'en',
            'author': {'@type': 'Organization', 'name': 'Full Court Buckets'},
            'publisher': {'@type': 'Organization', 'name': 'Full Court Buckets', 'url': BASE + '/'},
            'mainEntityOfPage': BASE + PAGE_URL,
            'url': BASE + PAGE_URL,
        },
        {
            '@type': 'ItemList',
            'name': 'Confirmed WNBA couples',
            'numberOfItems': len(cards),
            'itemListElement': [
                {
                    '@type': 'ListItem',
                    'position': index,
                    'name': f"{card['a']} and {card['b']}",
                    'url': BASE + PAGE_URL + '#' + card['anchor'],
                }
                for index, card in enumerate(cards, start=1)
            ],
        },
        {
            '@type': 'BreadcrumbList',
            'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': BASE + '/'},
                {'@type': 'ListItem', 'position': 2, 'name': 'Players', 'item': BASE + '/wnba/'},
                {'@type': 'ListItem', 'position': 3, 'name': 'Couples', 'item': BASE + PAGE_URL},
            ],
        },
        {
            '@type': 'FAQPage',
            'mainEntity': [
                {
                    '@type': 'Question',
                    'name': question,
                    'acceptedAnswer': {'@type': 'Answer', 'text': answer},
                }
                for question, answer in items
            ],
        },
    ]
    payload = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False)
    return payload.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


def render_page(cards: list[dict], items: list[tuple[str, str]], split_cards: list[dict] | None = None) -> str:
    split_cards = split_cards or []
    PAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not PAGE_PATH.is_file():
        PAGE_PATH.write_text('<!doctype html><html></html>', encoding='utf-8')
    menu = site_nav.build_menu(ROOT)
    nav = site_nav.render(menu, PAGE_URL)
    body = (
        '<div class="breadcrumbs"><a href="/">Home</a><span>/</span>'
        '<a href="/wnba/">Players</a><span>/</span><span>Couples</span></div>'
        '<section class="couples-intro"><p class="eyebrow">Full Court Buckets</p><h1>WNBA couples</h1>'
        '<figure class="couples-hero">'
        f'<img src="{esc(HERO_SRC)}" alt="{esc(HERO_ALT)}" width="1200" height="675" fetchpriority="high" decoding="async">'
        '<figcaption>Photo: <a href="' + esc(HERO_CREDIT_HREF) + '" target="_blank" rel="noopener">John McClellan</a>, '
        '<a href="' + esc(HERO_LICENSE_HREF) + '" target="_blank" rel="noopener">CC BY-SA 4.0</a>, via Wikimedia Commons.</figcaption>'
        '</figure>'
        '<p class="lede"><a href="/wnba/aja-wilson/" target="_blank" rel="noopener">A\'ja Wilson</a> and Bam Adebayo are engaged and expecting their first child together. '
        'They announced it in a <a href="https://www.vogue.com/article/aja-wilson-and-bam-adebayo-pregnancy-engagement-announcement-exclusive" target="_blank" rel="noopener">Vogue</a> interview published December 19, 2026. '
        'Adebayo proposed earlier in 2026.</p>'
        '<p class="correction">Updated January 1, 2027: <a href="/wnba/aja-wilson/" target="_blank" rel="noopener">A\'ja Wilson</a> and Bam Adebayo announced on December 19, 2026 that they are engaged and expecting. '
        '<a href="/wnba/breanna-stewart/" target="_blank" rel="noopener">Breanna Stewart</a> and <a href="/wnba/marta-xargay/" target="_blank" rel="noopener">Marta Xargay Casademont</a> are still married and now have four children after announcing newborns Liam, born November 15, 2026, and Esme, born December 1, 2026. '
        '<a href="/wnba/kahleah-copper/" target="_blank" rel="noopener">Kahleah Copper</a> and Michaela Mabrey announced their engagement on December 31, 2026. '
        'On December 23, 2026, <a href="https://people.com/brittney-griner-estranged-wife-hints-at-cheating-as-dating-rumors-about-wnba-star-swirl-12409934/" target="_blank" rel="noopener">People</a> reported that Cherelle Griner had written that she and <a href="/wnba/brittney-griner/" target="_blank" rel="noopener">Brittney Griner</a> were still married.</p>'
        '<p class="lede">Publicly reported relationships involving current and former WNBA players. Each entry links to the report behind it.</p></section>'
        + ''.join(render_card(card) for card in cards)
        + render_former(split_cards)
        + render_faq(items)
        + '<p class="rules">A relationship is included only when the players have confirmed it, or a major outlet reported it and quoted them. A split is listed under Former couples when the players confirmed it, or a court filing puts it on record. Rumors are left out.</p>'
        + '<section class="method" id="method"><h2>About these entries</h2>'
        '<p>This page includes relationships described publicly by the people involved or by the linked reporting. Older reports may not reflect a current status. Photos and credits remain as displayed.</p></section>'
        + f'<p class="checked">Last checked {CHECKED}.</p>'
        + render_credits(cards + split_cards)
    )
    title = 'WNBA couples: confirmed relationships, with sources'
    description = DESCRIPTION
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
{GA4_TAG}
{ADSENSE_TAG}
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><meta name="description" content="{esc(description)}"><meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{BASE}{PAGE_URL}"><link rel="icon" href="/favicon.svg"><meta property="og:type" content="article"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:url" content="{BASE}{PAGE_URL}"><meta property="og:site_name" content="Full Court Buckets"><meta property="og:image" content="{esc(HERO_OG)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{esc(HERO_ALT)}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(description)}"><meta name="twitter:image" content="{esc(HERO_OG)}"><meta name="twitter:image:alt" content="{esc(HERO_ALT)}"><meta name="theme-color" content="#ffffff"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="preload" href="/assets/fonts/barlow-condensed-800.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="/assets/fonts/barlow-condensed-700.woff2" as="font" type="font/woff2" crossorigin><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&amp;display=swap" rel="stylesheet"><link rel="stylesheet" href="/wnba/assets/players.css"><link rel="stylesheet" href="/assets/site-nav.css"><style>{PAGE_CSS}</style><script type="application/ld+json">{schema(cards, items)}</script><script src="/assets/site-nav.js" defer></script></head><body><a class="skip" href="#content">Skip to content</a>{site_nav.render_header(menu, PAGE_URL)}<main id="content" class="wrap">{body}</main>{site_nav.FOOTER_HTML}</body></html>'''


def patch_players(root: Path = ROOT) -> list[str]:
    slugs = load_slugs(root)
    touched = []
    seen = set()
    for couple in load_former_couples(root) + load_couples(root):
        for slug in (slugs.get(couple['a']), slugs.get(couple['b'])):
            if not slug or slug in seen:
                continue
            seen.add(slug)
            path = root / 'wnba' / slug / 'index.html'
            note = note_for_slug(root, slug)
            if not note or not path.is_file():
                continue
            original = path.read_text(encoding='utf-8')
            text = re.sub(r'<p class="relationship-note">.*?</p>', '', original)
            needle = '<div class="overview-strip">'
            if needle not in text:
                continue
            updated = text.replace(needle, note + needle, 1)
            if updated != original:
                path.write_text(updated, encoding='utf-8')
                touched.append(slug)
    return touched


PLAYER_COUPLES_LINK = '<p><a class="inline-link" href="/wnba/couples/">Confirmed WNBA relationships</a></p>'


def patch_hub(root: Path = ROOT) -> None:
    """Keep Couples off the player directory and out of the menu. The news hub links it after the story cards."""
    path = root / 'wnba' / 'index.html'
    if path.is_file():
        text = path.read_text(encoding='utf-8')
        updated = text.replace(PLAYER_COUPLES_LINK, '')
        if updated != text:
            path.write_text(updated, encoding='utf-8')
    news = root / 'news' / 'index.html'
    if not news.is_file():
        return
    text = news.read_text(encoding='utf-8')
    from internal_links import COUPLES_FEATURE_CSS, COUPLES_FEATURE_HTML
    if COUPLES_FEATURE_CSS not in text and '</style>' in text:
        text = text.replace('</style>', COUPLES_FEATURE_CSS + '</style>', 1)
    if COUPLES_FEATURE_HTML in text:
        news.write_text(text, encoding='utf-8')
        return
    marker = '<ol class="news-list">'
    start = text.find(marker)
    if start < 0:
        news.write_text(text, encoding='utf-8')
        return
    end = text.find('</ol>', start)
    if end < 0:
        news.write_text(text, encoding='utf-8')
        return
    end += len('</ol>')
    main_end = text.find('</main>', end)
    region = text[end:main_end if main_end >= 0 else None]
    if '/wnba/couples/' in region:
        news.write_text(text, encoding='utf-8')
        return
    news.write_text(text[:end] + '\n' + COUPLES_FEATURE_HTML + text[end:], encoding='utf-8')


def patch_sitemaps(root: Path = ROOT) -> None:
    block = (
        '  <url>\n'
        f'    <loc>{BASE}{PAGE_URL}</loc>\n'
        '    <lastmod>2027-01-01</lastmod>\n'
        '    <changefreq>weekly</changefreq>\n'
        '    <priority>0.7</priority>\n'
        '  </url>\n'
    )
    for name in ('sitemap.xml', 'pages-sitemap.xml'):
        path = root / name
        if not path.is_file():
            continue
        text = path.read_text(encoding='utf-8')
        if '</urlset>' not in text or f'{BASE}{PAGE_URL}' in text:
            continue
        path.write_text(text.replace('</urlset>', block + '</urlset>', 1), encoding='utf-8')


def refresh_nav(root: Path = ROOT) -> int:
    """Rewrite the shared menu. Leave HTML redirect stubs untouched."""
    menu = site_nav.build_menu(root)
    updates = site_nav.install_tree(root, menu, set())
    written = 0
    for relative, content in updates.items():
        path = root / relative
        original = path.read_text(encoding='utf-8')
        if 'http-equiv="refresh"' in original.lower():
            continue
        path.write_text(content, encoding='utf-8')
        written += 1
    return written


def collect_sources(couples: list[dict]) -> list[str]:
    urls = []
    seen = set()
    for couple in couples:
        skip = OMIT.get((couple['a'], couple['b']), set())
        for key, _label in CHIP_FIELDS:
            if key in skip:
                continue
            text = str(couple.get(key) or '').strip()
            src = str(couple.get(key + '_src') or '').strip()
            if text and src and src not in seen:
                seen.add(src)
                urls.append(src)
    return urls


def main() -> None:
    couples = load_couples()
    former = load_former_couples()
    live: dict[str, bool] = {}
    for url in collect_sources(couples):
        ok = source_resolves(url, live)
        print(('Source OK ' if ok else 'Source DEAD ') + url)
    for couple in former:
        ok = source_resolves(couple['split_src'], live)
        print(('Source OK ' if ok else 'Source DEAD ') + couple['split_src'])
        update_src = str(couple.get('split_update_src') or '').strip()
        if update_src:
            ok_update = source_resolves(update_src, live)
            print(('Source OK ' if ok_update else 'Source DEAD ') + update_src)
    former = [couple for couple in former if live.get(couple['split_src'])]
    photos, photo_drops = prepare_photos(couples + former)
    cards, chip_drops = build_cards(couples, photos, live)
    split_cards = build_split_cards(former, photos)
    items = faq_items(cards)
    PAGE_PATH.write_text(render_page(cards, items, split_cards), encoding='utf-8')
    players = patch_players()
    patch_hub()
    patch_sitemaps()
    changed = refresh_nav()
    page = PAGE_PATH.read_text(encoding='utf-8')
    if '\u2014' in page:
        raise SystemExit('Couples page contains an em dash.')
    print(f'Wrote {PAGE_PATH} with {len(cards)} couples and {len(photos)} photos.')
    print('Player notes:', ', '.join(players))
    print(f'Refreshed nav on {changed} pages.')
    print('Photo drops:', photo_drops or 'none')
    print('Chip drops:', chip_drops or 'none')


if __name__ == '__main__':
    main()
    import search_index; search_index.write()  # keep site search current
