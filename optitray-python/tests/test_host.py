"""Host logic tests (run anywhere: python -m unittest discover -s tests)."""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from optitray import placement, policy  # noqa: E402

WEB = r'C:\Program Files\OptiTray\optitray\web'
PAGE = WEB + r'\index.html'


class Policy(unittest.TestCase):
    def test_bundled_files_allowed(self):
        for url in ('file:///C:/Program%20Files/OptiTray/optitray/web/app.js',
                    'file:///c:/program files/optitray/optitray/web/styles.css',
                    'file://localhost/C:/Program%20Files/OptiTray/optitray/web/calc.js',
                    'data:image/svg+xml;base64,AAAA'):
            self.assertTrue(policy.is_allowed_request(url, WEB), url)

    def test_everything_else_blocked(self):
        for url in ('https://example.com/x.js', 'http://127.0.0.1:8080/', 'ws://localhost/',
                    'file:///C:/Windows/win.ini',
                    'file:///C:/Program%20Files/OptiTray/optitray/web/../app.py',
                    'file:///C:/Program%20Files/OptiTray/optitray/webevil/x.js',
                    'file://server/share/web/app.js', 'file:///etc/passwd', 'javascript:alert(1)',
                    'blob:null/1234', 'not a url'):
            self.assertFalse(policy.is_allowed_request(url, WEB), url)

    def test_navigation_only_to_page(self):
        self.assertTrue(policy.is_allowed_navigation(
            'file:///C:/Program%20Files/OptiTray/optitray/web/index.html', PAGE))
        self.assertTrue(policy.is_allowed_navigation(
            'file:///C:/Program%20Files/OptiTray/optitray/web/index.html#x', PAGE))
        for url in ('https://example.com/', 'about:blank', 'data:text/html,hi',
                    'file:///C:/Program%20Files/OptiTray/optitray/web/app.js'):
            self.assertFalse(policy.is_allowed_navigation(url, PAGE), url)


class Placement(unittest.TestCase):
    WORK = (0, 0, 1920, 1040)  # taskbar at the bottom
    SIZE = (400, 600)

    def check_inside(self, xy, work):
        x, y = xy
        self.assertGreaterEqual(x, work[0])
        self.assertGreaterEqual(y, work[1])
        self.assertLessEqual(x + self.SIZE[0], work[2])
        self.assertLessEqual(y + self.SIZE[1], work[3])

    def test_bottom_right_tray(self):
        xy = placement.popup_position((1800, 1045, 1824, 1069), (0, 0), self.WORK, self.SIZE)
        self.assertEqual(xy, (1920 - 400 - 8, 1040 - 600 - 8))

    def test_centered_over_icon(self):
        xy = placement.popup_position((900, 1045, 924, 1069), (0, 0), self.WORK, self.SIZE)
        self.assertEqual(xy, (912 - 200, 432))

    def test_top_taskbar(self):
        work = (0, 40, 1920, 1080)
        xy = placement.popup_position((1800, 8, 1824, 32), (0, 0), work, self.SIZE)
        self.assertEqual(xy[1], 48)
        self.check_inside(xy, work)

    def test_left_and_right_taskbars(self):
        left = (60, 0, 1920, 1080)
        self.check_inside(placement.popup_position((10, 1000, 40, 1030), (0, 0), left, self.SIZE), left)
        right = (0, 0, 1860, 1080)
        xy = placement.popup_position((1875, 1000, 1905, 1030), (0, 0), right, self.SIZE)
        self.assertEqual(xy[0], 1860 - 400 - 8)

    def test_cursor_fallback_and_small_screen(self):
        work = (0, 0, 1366, 728)
        xy = placement.popup_position(None, (1300, 740), work, self.SIZE)
        self.check_inside(xy, work)


class Menus(unittest.TestCase):
    def test_tray_menu_lists_every_tool(self):
        """Every tool in the page has an entry in the tray menu, and vice versa."""
        tools_js = (ROOT / 'optitray' / 'web' / 'tools.js').read_text(encoding='utf-8')
        page_ids = set(re.findall(r"^\s{6}id: '([a-z]+)'", tools_js, re.M))
        app_py = (ROOT / 'optitray' / 'app.py').read_text(encoding='utf-8')
        menu_ids = set(re.findall(r"^\s{4}\('([a-z]+)', '", app_py, re.M))
        self.assertTrue(page_ids)
        self.assertEqual(page_ids, menu_ids)


if __name__ == '__main__':
    unittest.main()
