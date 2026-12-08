"""Studio 2: scripts/check_rules.py, the five-rules check on a version's composition."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location('studio_check_rules', REPO_ROOT / 'scripts/check_rules.py')
check_rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_rules)

GOOD = """<!doctype html><html><head>
<link rel="stylesheet" href="fonts/fonts.css">
<style>
@font-face { font-family: 'Heebo'; font-style: italic; src: url(fonts/heebo.woff2); }
@font-face { font-family: 'Karantina'; src: url(fonts/k.woff2); }
.cap { font: 800 64px/1.2 'Heebo', sans-serif; }
.title { font-family: Heebo, sans-serif; font-weight: 900; }
#shot { width: 980px; border-radius: 0; }
#face { border-radius: 50%; }
</style></head><body>
<main data-composition-id="v" data-start="0" data-duration="10">
<video id="base" src="cut.mp4" muted></video>
<video id="face" data-role="presenter" src="cut.mp4"></video>
<img id="shot" class="screen" src="media/screen.png">
<div class="cap" style="font-weight: 900">שלום</div>
</main>
<script src="gsap.min.js"></script>
<script>
const tl = gsap.timeline({paused: true});
tl.fromTo('#shot', {opacity: 0, y: 30}, {opacity: 1, y: 0, duration: 0.3, ease: 'power2.out'}, 1);
tl.to('#shot', {opacity: 0, duration: 0.3, ease: 'power2.out'}, 4);
</script></body></html>"""


class CheckRulesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, html, frames=None):
        (self.folder / 'index.html').write_text(html, encoding='utf-8')
        if frames is not None:
            (self.folder / 'storyboard').mkdir(exist_ok=True)
            (self.folder / 'storyboard/frames.json').write_text(json.dumps(frames), encoding='utf-8')

    def codes(self, result):
        return [p['code'] for p in result['problems']]

    def test_clean_composition_passes(self):
        self.write(GOOD, [{'path': 'a.jpg', 'edit': 'edited'}, {'path': 'b.jpg', 'edit': 'plain'}])
        result = check_rules.check(self.folder)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['fonts'], ['Heebo'])  # @font-face declarations are not use
        self.assertEqual(result['frames'], {'plain': 1, 'edited': 1, 'unlabeled': 0})
        self.assertEqual(result['warnings'], [])

    def test_second_font_family_is_a_problem(self):
        self.write(GOOD.replace(".title { font-family: Heebo", ".title { font-family: 'Karantina'"), [])
        result = check_rules.check(self.folder)
        self.assertIn('rules.fonts', self.codes(result))
        self.assertEqual(result['fonts'], ['Heebo', 'Karantina'])

    def test_font_from_gsap_and_inline_style_counts(self):
        self.write(GOOD.replace('font-weight: 900">', 'font-family: Suez One">'), [])
        self.assertIn('rules.fonts', self.codes(check_rules.check(self.folder)))
        self.write(GOOD.replace("y: 0, duration", "fontFamily: 'Bellefair', y: 0, duration"), [])
        self.assertIn('rules.fonts', self.codes(check_rules.check(self.folder)))

    def test_italic_text_is_a_problem(self):
        self.write(GOOD.replace('.title { font-family', '.title { font-style: italic; font-family'), [])
        self.assertIn('rules.italic', self.codes(check_rules.check(self.folder)))

    def test_rounded_or_tilted_screenshot_is_a_problem(self):
        self.write(GOOD.replace('#shot { width: 980px; border-radius: 0; }', '#shot { border-radius: 24px; }'), [])
        self.assertIn('rules.rounded-media', self.codes(check_rules.check(self.folder)))
        self.write(GOOD.replace('#shot { width: 980px; border-radius: 0; }', 'img.screen { transform: perspective(800px) rotateY(12deg); }'), [])
        self.assertIn('rules.tilted-media', self.codes(check_rules.check(self.folder)))
        self.write(GOOD.replace("{opacity: 1, y: 0, duration", "{opacity: 1, rotation: 8, duration"), [])
        self.assertIn('rules.tilted-media', self.codes(check_rules.check(self.folder)))
        self.write(GOOD.replace('src="media/screen.png">', 'src="media/screen.png" style="border-radius:12px">'), [])
        self.assertIn('rules.rounded-media', self.codes(check_rules.check(self.folder)))

    def test_presenter_bubble_is_allowed(self):
        self.write(GOOD, [{'path': 'a.jpg', 'edit': 'plain'}])
        self.assertNotIn('rules.rounded-media', self.codes(check_rules.check(self.folder)))

    def test_many_easings_warn_only(self):
        extra = "tl.to('#shot', {y: 5, ease: 'back.out(2)'}, 5); tl.to('#shot', {y: 0, ease: 'elastic.out'}, 6);"
        self.write(GOOD.replace('</script></body>', extra + '</script></body>'), [{'path': 'a.jpg', 'edit': 'plain'}])
        result = check_rules.check(self.folder)
        self.assertTrue(result['ok'])
        self.assertEqual([w['code'] for w in result['warnings']], ['rules.eases'])

    def test_storyboard_labels(self):
        self.write(GOOD)
        result = check_rules.check(self.folder)
        self.assertTrue(result['ok'])
        self.assertEqual([w['code'] for w in result['warnings']], ['rules.no-frames'])
        self.write(GOOD, [{'path': 'a.jpg', 'edit': 'plain'}, {'path': 'b.jpg'}])
        self.assertEqual(self.codes(check_rules.check(self.folder)), ['rules.unlabeled'])
        self.write(GOOD, [{'path': 'a.jpg', 'edit': 'edited'}])
        self.assertEqual(self.codes(check_rules.check(self.folder)), ['rules.no-plain'])

    def test_missing_index(self):
        self.assertEqual(self.codes(check_rules.check(self.folder)), ['rules.no-index'])

    def test_cli_exit_codes_and_job_scope(self):
        self.write(GOOD, [{'path': 'a.jpg', 'edit': 'plain'}])
        env = {k: v for k, v in os.environ.items() if k != 'STUDIO_JOB_DIR'}
        run = subprocess.run([sys.executable, str(REPO_ROOT / 'scripts/check_rules.py'), str(self.folder)],
                             capture_output=True, text=True, encoding='utf-8', env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(json.loads(run.stdout)['ok'])
        with tempfile.TemporaryDirectory() as other:
            env['STUDIO_JOB_DIR'] = other
            run = subprocess.run([sys.executable, str(REPO_ROOT / 'scripts/check_rules.py'), str(self.folder)],
                                 capture_output=True, text=True, encoding='utf-8', env=env)
            self.assertEqual(run.returncode, 2)


if __name__ == '__main__':
    unittest.main()
