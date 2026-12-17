#!/usr/bin/env python3
"""Check the live homepage. Problems become one GitHub issue, not an email."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://fullcourtbuckets.com'
PT = ZoneInfo('America/Los_Angeles')
ISSUE_TITLE = 'Homepage freshness'
BAD_TEXT = ('Invalid Date', 'NaN', 'undefined', 'null')


def _get(url: str) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={'User-Agent': 'FullCourtBuckets freshness', 'Cache-Control': 'no-cache'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() if exc.fp else b''


def _day(value: str) -> dt.date | None:
    text = str(value or '').strip()
    if len(text) < 10:
        return None
    try:
        return dt.date.fromisoformat(text[:10])
    except ValueError:
        return None


def check(html: str, articles: list, ladder: dict | None, statuses: dict[str, int], runs: dict[str, str], now: dt.datetime | None = None) -> list[str]:
    """Return problem lines. Empty means the homepage is fresh."""
    clock = now or dt.datetime.now(PT)
    today = clock.astimezone(PT).date()
    problems = []
    dated = [article for article in articles if _day(article.get('date'))]
    newest = max(dated, key=lambda article: article.get('date') or '') if dated else None
    lead = ''
    marker = html.find('id="featured-story"')
    if marker >= 0:
        chunk = html[max(0, marker - 120):html.find('</a>', marker)]
        href = re.search(r'href="([^"]+)"', chunk)
        lead = href.group(1) if href else ''
    if newest is None or lead.rstrip('/') != str(newest.get('url') or '').rstrip('/'):
        problems.append('The lead is not the newest article.')
    lead_day = _day((newest or {}).get('date') or '')
    if lead_day is None or (today - lead_day).days > 7:
        problems.append('The lead is more than 7 days old.')
    older = ''
    if 'id="older-stories"' in html:
        older = html.split('id="older-stories"', 1)[1].split('<!-- fcb-stories:end -->', 1)[0]
    if lead and f'href="{lead}"' in older:
        problems.append('The lead appears again in More Stories.')
    bar = re.search(r'class="ticker fcb-now"[^>]*>.*?<a href="([^"]+)"', html, re.S)
    if not bar:
        problems.append('The NEW bar target is missing.')
    else:
        target = bar.group(1)
        code = statuses.get(SITE + target if target.startswith('/') else target)
        if code != 200:
            problems.append(f'The NEW bar target is not 200 ({target}, {code}).')
        stamp = re.search(r'data-item-date="([^"]*)"', html)
        bar_day = _day(stamp.group(1) if stamp else '')
        if bar_day is None or (today - bar_day).days > 7:
            problems.append('The NEW bar target is more than 7 days old.')
    visible = re.sub(r'<script\b.*?</script>', ' ', html, flags=re.S)
    for token in BAD_TEXT:
        if token in visible:
            problems.append(f'The page contains {token}.')
    for kind, attr in (('link', 'href'), ('image', 'src')):
        for match in re.findall(attr + r'="([^"]+)"', html):
            if match.startswith(('#', 'mailto:', 'javascript:')):
                continue
            url = match.split()[0]
            if url.startswith('//'):
                url = 'https:' + url
            elif url.startswith('/'):
                url = SITE + url
            elif not url.startswith('http'):
                continue
            if 'googletagmanager' in url or 'googlesyndication' in url or 'fonts.googleapis' in url or 'fonts.gstatic' in url:
                continue
            code = statuses.get(url)
            if code != 200:
                problems.append(f'Homepage {kind} is not 200: {url} ({code})')
    if ladder and _wnbl_season(today):
        updated = str(ladder.get('updated') or '')
        try:
            stamp = dt.datetime.fromisoformat(updated)
        except ValueError:
            stamp = None
        if stamp is None or (clock - stamp.astimezone(clock.tzinfo or PT)) > dt.timedelta(hours=36):
            problems.append('The WNBL ladder data is more than 36 hours old.')
    for name, conclusion in runs.items():
        if conclusion and conclusion != 'success':
            problems.append(f'The latest {name} run {conclusion}.')
    return problems


def _wnbl_season(day: dt.date) -> bool:
    """WNBL runs October through March."""
    return day.month >= 10 or day.month <= 3


def collect_status(html: str) -> dict[str, int]:
    urls = set()
    for match in re.findall(r'(?:href|src)="([^"]+)"', html):
        url = match.split()[0]
        if url.startswith(('#', 'mailto:', 'javascript:')):
            continue
        if url.startswith('/'):
            url = SITE + url
        if url.startswith('http') and 'google' not in url and 'gstatic' not in url:
            urls.add(url)
    bar = re.search(r'class="ticker fcb-now"[^>]*>.*?<a href="([^"]+)"', html, re.S)
    if bar:
        target = bar.group(1)
        urls.add(SITE + target if target.startswith('/') else target)
    out = {}
    for url in sorted(urls):
        code, _body = _get(url)
        out[url] = code
    return out


def latest_runs() -> dict[str, str]:
    repo = os.environ.get('GITHUB_REPOSITORY') or 'ryanmoalemi/fullcourtbuckets'
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN') or ''
    found = {}
    for name in ('fcb-wnba.yml', 'publish-articles.yml'):
        url = f'https://api.github.com/repos/{repo}/actions/workflows/{name}/runs?branch=main&per_page=1'
        request = urllib.request.Request(url, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'FullCourtBuckets'})
        if token:
            request.add_header('Authorization', f'Bearer {token}')
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = json.loads(response.read().decode())
        except Exception:
            found[name] = 'unknown'
            continue
        runs = payload.get('workflow_runs') or []
        found[name] = runs[0].get('conclusion') or runs[0].get('status') or 'unknown' if runs else 'missing'
    return found


def upsert_issue(problems: list[str]) -> None:
    repo = os.environ.get('GITHUB_REPOSITORY')
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not repo or not token:
        print('No GitHub token. Problems were not filed as an issue.')
        return
    headers = {
        'Accept': 'application/vnd.github+json',
        'Authorization': f'Bearer {token}',
        'User-Agent': 'FullCourtBuckets',
    }
    query = urllib.request.Request(
        f'https://api.github.com/repos/{repo}/issues?state=open&per_page=20',
        headers=headers,
    )
    with urllib.request.urlopen(query, timeout=20) as response:
        issues = json.loads(response.read().decode())
    existing = next((issue for issue in issues if issue.get('title') == ISSUE_TITLE), None)
    if not problems:
        if existing:
            request = urllib.request.Request(
                existing['url'],
                data=json.dumps({'state': 'closed'}).encode(),
                headers={**headers, 'Content-Type': 'application/json'},
                method='PATCH',
            )
            urllib.request.urlopen(request, timeout=20).close()
            print(f'Closed issue #{existing["number"]}.')
        return
    body = 'The live homepage failed a freshness check. This issue is the notice. No email is sent.\n\n' + '\n'.join(f'- {line}' for line in problems)
    if existing:
        request = urllib.request.Request(
            existing['url'],
            data=json.dumps({'body': body}).encode(),
            headers={**headers, 'Content-Type': 'application/json'},
            method='PATCH',
        )
        urllib.request.urlopen(request, timeout=20).close()
        print(f'Updated issue #{existing["number"]}.')
        return
    request = urllib.request.Request(
        f'https://api.github.com/repos/{repo}/issues',
        data=json.dumps({'title': ISSUE_TITLE, 'body': body}).encode(),
        headers={**headers, 'Content-Type': 'application/json'},
        method='POST',
    )
    created = json.loads(urllib.request.urlopen(request, timeout=20).read().decode())
    print(f'Opened issue #{created["number"]}.')


def main() -> int:
    code, raw = _get(SITE + '/')
    if code != 200:
        problems = [f'Homepage returned {code}.']
    else:
        html = raw.decode('utf-8', 'replace')
        articles_code, articles_raw = _get(SITE + '/articles.json')
        articles = json.loads(articles_raw.decode()) if articles_code == 200 else []
        ladder_code, ladder_raw = _get(SITE + '/data/wnbl/ladder.json')
        ladder = json.loads(ladder_raw.decode()) if ladder_code == 200 else None
        problems = check(html, articles, ladder, collect_status(html), latest_runs())
    if problems:
        print('\n'.join(problems))
    else:
        print('Homepage is fresh.')
    if os.environ.get('FRESHNESS_FILE_ISSUE') == '1':
        upsert_issue(problems)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
