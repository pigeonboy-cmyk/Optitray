"""OptiTray host: tray icon + frameless WebView2 popup (pywebview, EdgeChromium backend).

Threads:
  main      pywebview / WinForms (owns the popup; .NET calls are marshalled with Invoke)
  tray      Win32 notify icon, context menu and Ctrl+Alt+O hotkey (optitray.win32.TrayIcon)
  actions   serialises show / hide / open-tool requests coming from the tray and the page
"""

from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import os
import queue
import sys
import threading
import time
from pathlib import Path

from optitray import APP_NAME, __version__, autostart, placement, policy

PKG = Path(__file__).resolve().parent
WEB = PKG / 'web'
PAGE = WEB / 'index.html'
ICON = PKG / 'assets' / 'icon.ico'
LAUNCHER = PKG.parent / 'OptiTray.pyw'

POPUP_W, POPUP_H = 400, 600
HOTKEY_LABEL = 'Ctrl + Alt + O'
REOPEN_GUARD_S = 0.25  # a tray click first blurs (hides) the popup; ignore the click right after

TOOLS = [
    ('db', 'dB / power'),
    ('spectral', 'Wavelength ↔ frequency'),
    ('fp', 'Fabry–Pérot'),
    ('mix', 'Frequency mixing'),
    ('photon', 'Photon & detector'),
    ('linewidth', 'Linewidth & coherence'),
    ('pulse', 'Pulse train'),
    ('beam', 'Gaussian beam'),
    ('fiber', 'Fiber'),
    ('sbs', 'SBS threshold'),
]

# Extra Chromium switches for WebView2. The proxy points at a closed local port and loopback is
# not exempt, so even if something slipped past the request filter it could not reach a network.
BROWSER_ARGS = ' '.join([
    '--disable-features=ElasticOverscroll,msSmartScreenProtection',
    '--proxy-server=http://127.0.0.1:9',
    '--proxy-bypass-list=<-loopback>',
    '--disable-background-networking',
    '--disable-component-update',
    '--disable-domain-reliability',
    '--disable-sync',
    '--no-pings',
])

CMD_OPEN, CMD_PIN, CMD_AUTOSTART, CMD_QUIT = 1, 2, 3, 4
CMD_TOOL_BASE = 100

log = logging.getLogger('optitray')


def data_dir() -> Path:
    base = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def setup_logging(debug: bool) -> None:
    handler = logging.handlers.RotatingFileHandler(data_dir() / 'optitray.log', maxBytes=256_000,
                                                   backupCount=1, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s'))
    root = logging.getLogger()
    root.addHandler(handler)
    if debug and sys.stderr:
        root.addHandler(logging.StreamHandler())
    root.setLevel(logging.DEBUG if debug else logging.INFO)


def hidden(fn):
    """Callable from bridge.js, but left out of pywebview's generated JS API (which needs eval)."""
    fn._serializable = False
    return fn


class PageApi:
    """Functions the popup page may call (see web/bridge.js). Nothing else is reachable."""

    def __init__(self, ctl: 'Controller'):
        self._ctl = ctl

    @hidden
    def hide(self):
        self._ctl.post(self._ctl.hide)

    @hidden
    def quit(self):
        self._ctl.post(self._ctl.quit)

    @hidden
    def menu(self):
        self._ctl.tray.request_menu()

    @hidden
    def set_pinned(self, value):
        self._ctl.pinned = value is True


class Controller:
    def __init__(self, debug: bool):
        from optitray import win32

        self.w32 = win32
        self.debug = debug
        self.window = None
        self.form = None
        self.hwnd = 0
        self.pinned = False
        self.quitting = False
        self.placed = False
        self.last_hide = 0.0
        self.no_webview2 = False
        self.ready = threading.Event()
        self._queue: queue.Queue = queue.Queue()
        threading.Thread(target=self._worker, name='actions', daemon=True).start()
        self.tray = win32.TrayIcon(
            str(ICON), f'{APP_NAME} – optics calculators',
            on_select=lambda: self.post(self.toggle),
            on_command=self._on_command,
            build_menu=self._menu,
            on_show_request=lambda: self.post(self.show),
        )

    # ------------------------------------------------------------------ plumbing
    def post(self, fn, *args) -> None:
        self._queue.put((fn, args))

    def _worker(self) -> None:
        while True:
            fn, args = self._queue.get()
            try:
                fn(*args)
            except Exception:
                log.exception('action failed: %s', getattr(fn, '__name__', fn))

    def _invoke(self, fn) -> None:
        from System import Action  # available once pywebview has loaded pythonnet
        self.form.Invoke(Action(fn))

    # ------------------------------------------------------------------ popup
    def toggle(self) -> None:
        if self.hwnd and self.w32.is_visible(self.hwnd):
            self.hide()
        elif time.monotonic() - self.last_hide > REOPEN_GUARD_S:
            self.show()

    def show(self, tool: str | None = None) -> None:
        if not self.ready.wait(20):
            log.error('popup page did not load')
            return
        if not self.pinned or not self.placed:
            self._place()

        def activate():
            self.form.Show()
            self.form.Activate()
            self.w32.focus(self.hwnd)
            self.form.webview.Focus()

        self._invoke(activate)
        if tool:
            self.window.evaluate_js(f'window.__optitray.openTool({json.dumps(tool)})')

    def hide(self) -> None:
        if self.hwnd and self.w32.is_visible(self.hwnd):
            self._invoke(self.form.Hide)
            self.last_hide = time.monotonic()

    def _place(self) -> None:
        w32 = self.w32
        icon = self.tray.icon_rect()
        cursor = w32.cursor_pos()
        anchor = ((icon[0] + icon[2]) // 2, (icon[1] + icon[3]) // 2) if icon else cursor
        x, y = placement.popup_position(icon, cursor, w32.work_area(*anchor), w32.window_size(self.hwnd))
        w32.move_window(self.hwnd, x, y)
        self.placed = True

    def set_pinned(self, value: bool) -> None:
        self.pinned = value
        if self.ready.is_set():
            self.window.evaluate_js(f'window.__optitray.pinned({json.dumps(value)})')

    def quit(self) -> None:
        self.quitting = True
        self.tray.stop()
        if self.window:
            self.window.destroy()

    # ------------------------------------------------------------------ tray menu
    def _menu(self):
        items = [(CMD_OPEN, 'Open OptiTray', False, True), (None, '', False, True)]
        items += [(CMD_TOOL_BASE + i, label, False, True) for i, (_, label) in enumerate(TOOLS)]
        items += [
            (None, '', False, True),
            (CMD_PIN, 'Keep popup open (pin)', self.pinned, True),
            (CMD_AUTOSTART, 'Start with Windows', autostart.is_enabled(LAUNCHER), True),
            (0xFFFF, f'Hotkey: {HOTKEY_LABEL}' if self.tray.hotkey_ok else 'Hotkey unavailable', False, False),
            (None, '', False, True),
            (CMD_QUIT, 'Quit', False, True),
        ]
        return items

    def _on_command(self, cmd: int) -> None:
        if cmd == CMD_OPEN:
            self.post(self.show)
        elif cmd == CMD_PIN:
            self.post(self.set_pinned, not self.pinned)
        elif cmd == CMD_AUTOSTART:
            autostart.set_enabled(LAUNCHER, not autostart.is_enabled(LAUNCHER))
        elif cmd == CMD_QUIT:
            self.post(self.quit)
        elif CMD_TOOL_BASE <= cmd < CMD_TOOL_BASE + len(TOOLS):
            self.post(self.show, TOOLS[cmd - CMD_TOOL_BASE][0])

    # ------------------------------------------------------------------ pywebview events
    def on_before_show(self, window) -> None:
        """GUI thread, right after the WinForms form exists and before it is first shown."""
        self.form = window.native
        self.hwnd = int(self.form.Handle.ToInt64())
        if not type(self.form.browser).__module__.endswith('edgechromium'):
            # pywebview silently falls back to the old IE engine when WebView2 is missing.
            log.error('WebView2 runtime not found (renderer: %s)', type(self.form.browser).__module__)
            self.no_webview2 = True
            self.post(self.quit)
            return
        self.w32.style_popup(self.hwnd)
        self.form.Deactivate += self._on_deactivate
        wv = self.form.webview
        if wv.CoreWebView2 is not None:
            self._harden(wv.CoreWebView2)
        else:
            wv.CoreWebView2InitializationCompleted += self._on_core_ready

    def on_loaded(self) -> None:
        self.ready.set()

    def on_closing(self) -> bool:
        """Alt+F4 hides the popup; only Quit closes it. GUI thread."""
        if self.quitting:
            return True
        self.form.Hide()
        self.last_hide = time.monotonic()
        return False

    def _on_deactivate(self, _sender, _args) -> None:
        # GUI thread: hide directly, never wait on the actions thread from here.
        if self.pinned or self.quitting or self.debug:
            return
        self.form.Hide()
        self.last_hide = time.monotonic()

    def _on_core_ready(self, sender, args) -> None:
        if not args.IsSuccess:
            log.error('WebView2 failed to start: %s', args.InitializationException)
            return
        self._harden(sender.CoreWebView2)

    def _harden(self, core) -> None:
        """Offline by design: only the bundled page and its files may load."""
        web_root, page = str(WEB), str(PAGE)

        def on_request(sender, args):
            uri = str(args.Request.Uri)
            if not policy.is_allowed_request(uri, web_root):
                log.warning('blocked request: %s', uri[:200])
                args.Response = sender.Environment.CreateWebResourceResponse(None, 403, 'Blocked', '')

        def on_navigation(_sender, args):
            uri = str(args.Uri)
            if not policy.is_allowed_navigation(uri, page):
                log.warning('blocked navigation: %s', uri[:200])
                args.Cancel = True

        def on_new_window(_sender, args):
            args.Handled = True  # no pop-up windows, ever

        core.WebResourceRequested += on_request
        core.NavigationStarting += on_navigation
        core.FrameNavigationStarting += on_navigation
        core.NewWindowRequested += on_new_window
        self._handlers = (on_request, on_navigation, on_new_window)  # keep alive

        s = core.Settings
        for name, value in (('IsZoomControlEnabled', False), ('IsPinchZoomEnabled', False),
                            ('IsGeneralAutofillEnabled', False), ('IsPasswordAutosaveEnabled', False),
                            ('IsReputationCheckingRequired', False), ('IsStatusBarEnabled', False),
                            ('AreHostObjectsAllowed', False)):
            try:
                setattr(s, name, value)
            except Exception:  # older WebView2 runtimes lack some settings
                log.debug('WebView2 setting %s not available', name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog='optitray', description='OptiTray optics calculators')
    parser.add_argument('--debug', action='store_true', help='log to console, enable DevTools, no auto-hide')
    parser.add_argument('--show', action='store_true', help='open the popup on start')
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    args = parser.parse_args(argv)

    if sys.platform != 'win32':
        print('OptiTray runs on Windows 10/11 only.', file=sys.stderr)
        return 2

    from optitray import win32

    win32.set_dpi_aware()
    if not win32.acquire_single_instance():
        return 0  # the running copy was asked to show its popup
    setup_logging(args.debug)
    log.info('OptiTray %s starting (Python %s)', __version__, sys.version.split()[0])

    os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = BROWSER_ARGS
    sys.path.insert(0, str(PKG / '_shims'))  # stand-in for the unmaintained proxy_tools package
    try:
        import webview
    except Exception as exc:  # pythonnet / .NET missing
        log.exception('could not load pywebview')
        win32.message_box(f'OptiTray could not start its window component:\n\n{exc}\n\n'
                          'Run install.bat again, then retry.')
        return 1

    for key, value in {
        'ALLOW_DOWNLOADS': False,
        'ALLOW_FILE_URLS': False,
        'OPEN_EXTERNAL_LINKS_IN_BROWSER': False,
        'OPEN_DEVTOOLS_IN_DEBUG': False,
        'SHOW_DEFAULT_MENUS': False,
        'DRAG_REGION_SELECTOR': '.bar, .bar .title, .bar .title span',
        'DRAG_REGION_DIRECT_TARGET_ONLY': True,
    }.items():
        webview.settings[key] = value

    ctl = Controller(args.debug)
    window = webview.create_window(
        APP_NAME, url=PAGE.as_uri(), js_api=PageApi(ctl),
        width=POPUP_W, height=POPUP_H, resizable=False, frameless=True, easy_drag=False,
        on_top=True, hidden=True, focus=True, shadow=True, text_select=True, zoomable=False,
        background_color='#15171b',
    )
    ctl.window = window
    window.events.before_show += ctl.on_before_show
    window.events.loaded += ctl.on_loaded
    window.events.closing += ctl.on_closing

    def started():
        ctl.tray.start()
        if args.show:
            ctl.post(ctl.show)

    error = None
    try:
        webview.start(started, gui='edgechromium', debug=args.debug, private_mode=False,
                      storage_path=str(data_dir() / 'WebView2'), icon=str(ICON))
    except Exception as exc:
        log.exception('WebView2 window failed')
        error = exc
    finally:
        ctl.tray.stop()
    if error is not None or ctl.no_webview2:
        win32.message_box('OptiTray needs the Microsoft Edge WebView2 Runtime.\n\n'
                          'It ships with Windows 11 and current Windows 10. If it is missing, '
                          'install the "Evergreen" runtime from Microsoft, then retry.'
                          + (f'\n\nDetails: {error}' if error else ''))
        return 1
    log.info('OptiTray stopped')
    return 0
