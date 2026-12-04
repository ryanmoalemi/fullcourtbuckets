import unittest

import publish_articles as pa


class VideoEmbedTest(unittest.TestCase):
    def test_renders_responsive_nocookie_iframe(self):
        md = 'Intro.\n\n!video: o5xInpA--LM | A WNBA dunk video | The league\'s [clip](/x/).\n\nAfter.'
        out = pa.body_html(md)
        self.assertIn('<figure class="video-embed"><div class="video-frame">', out)
        self.assertIn('src="https://www.youtube-nocookie.com/embed/o5xInpA--LM?rel=0"', out)
        self.assertIn('title="A WNBA dunk video"', out)
        self.assertIn('loading="lazy"', out)
        self.assertIn('href="https://www.youtube.com/watch?v=o5xInpA--LM"', out)
        self.assertIn('aspect-ratio:16/9', out)
        self.assertIn('<p>After.</p>', out)

    def test_css_is_emitted_once(self):
        md = '!video: o5xInpA--LM | One | Cap one.\n\n!video: ZGIkivDcG3g | Two | Cap two.'
        out = pa.body_html(md)
        self.assertEqual(out.count('class="video-css"'), 1)
        self.assertEqual(out.count('<iframe'), 2)

    def test_bad_id_or_missing_title_stops_the_build(self):
        with self.assertRaises(SystemExit):
            pa.body_html('!video: short | Title | Caption')
        with self.assertRaises(SystemExit):
            pa.body_html('!video: o5xInpA--LM')


if __name__ == '__main__':
    unittest.main()
