"""The Publish articles job must not undo optimize_images.py.

Root cause of the 2026-12-13 regression: images_ready() compared the shrunk page copy with the
full-size content photo, never matched, and write_images() copied the original (2 to 4 MB, JPEG
bytes inside photo.webp) over the optimized file on every run.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'automation'))
import publish_articles as pa  # noqa: E402

from PIL import Image  # noqa: E402


def _article(tmp: Path, sha: str, source_name: str = 'photo.webp') -> dict:
    base = tmp / 'images' / 'articles' / 's'
    base.mkdir(parents=True)
    for name in (source_name, 'hero-1200.webp', 'og-1200.jpg'):
        (base / name).write_bytes(b'optimized')
    return {
        'imageSource': f'/images/articles/s/{source_name}',
        'imageHero': '/images/articles/s/hero-1200.webp',
        'imageOg': '/images/articles/s/og-1200.jpg',
        'imageSourceSha': sha,
    }


class PublishKeepsOptimizedImages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._root = pa.ROOT
        pa.ROOT = self.root

    def tearDown(self):
        pa.ROOT = self._root
        self.tmp.cleanup()

    def test_shrunk_copy_counts_as_ready_when_the_recorded_sha_matches(self):
        photo = b'full size original bytes'
        article = _article(self.root, pa.photo_sha(photo))
        self.assertTrue(pa.images_ready(article, photo))

    def test_changed_content_photo_is_rebuilt(self):
        article = _article(self.root, pa.photo_sha(b'old'))
        self.assertFalse(pa.images_ready(article, b'new'))

    def test_dropped_jpg_with_a_webp_beside_it_is_still_ready(self):
        photo = b'x'
        article = _article(self.root, pa.photo_sha(photo), 'photo.webp')
        article['imageSource'] = '/images/articles/s/photo.jpg'
        self.assertTrue(pa.images_ready(article, photo))

    def test_legacy_record_without_a_sha_keeps_the_byte_comparison(self):
        article = _article(self.root, '')
        article.pop('imageSourceSha')
        self.assertFalse(pa.images_ready(article, b'something else'))
        self.assertTrue(pa.images_ready(article, b'optimized'))

    def test_page_copy_is_display_size_and_real_webp(self):
        src = self.root / 'photo.jpg'
        Image.new('RGB', (4500, 2531), (90, 120, 160)).save(src, 'JPEG', quality=95)
        for name in ('photo.webp', 'photo.jpg'):
            dest = self.root / 'images' / 'articles' / 's' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            pa.write_source_image(src, dest)
            with Image.open(dest) as im:
                self.assertEqual(im.format, 'WEBP' if name.endswith('.webp') else 'JPEG')
                self.assertLessEqual(im.size[0], 1688)
            self.assertLess(dest.stat().st_size, 120_000)

    def test_every_record_with_a_content_photo_has_its_sha(self):
        records = json.loads((ROOT / 'articles.json').read_text(encoding='utf-8'))
        missing = [
            r['slug'] for r in records
            if (ROOT / 'content' / 'articles' / r['slug'] / 'photo.jpg').is_file() and not r.get('imageSourceSha')
        ]
        self.assertEqual(missing, [], 'run python automation/publish_articles.py to stamp imageSourceSha')


if __name__ == '__main__':
    unittest.main()
