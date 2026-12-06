# OptiTray 2.0 (Python + WebView2)

System tray calculators for optical engineers, now run from Python. The popup is the same
HTML/CSS/JS interface as the Electron version (all 10 tools, same look), shown in Microsoft
Edge **WebView2** through [pywebview](https://pywebview.flowrl.com/). The tray icon, menu and
hotkey are plain Win32 calls through `ctypes`, so there is no extra GUI toolkit.

Windows 10/11 only. Fully offline at runtime.

## Run it

You need:

* **Python 3, version 3.11 or newer** (64-bit, from python.org). Any current release works; `install.bat`
  and `build.bat` use the newest Python 3 the `py` launcher finds. 3.11 is the floor because the pinned
  pythonnet and pycparser need it. Tested on Python 3.14.
* **Microsoft Edge WebView2 Runtime**: already on Windows 11 and current Windows 10. OptiTray
  tells you if it is missing.
* .NET Framework 4.8: built into Windows 10 (1903+) and 11.

Then, in this folder:

```bat
install.bat      :: one time: makes .venv, installs pinned packages, runs self-tests, adds Start menu shortcut
OptiTray.bat     :: start (no console window)
```

Or by hand:

```bat
py -3 -m venv .venv
.venv\Scripts\python -m pip install --require-hashes --no-deps --only-binary=:all: -r requirements.txt
.venv\Scripts\pythonw OptiTray.pyw            :: or: .venv\Scripts\python -m optitray
```

If a brand-new Python release has just come out, the pinned packages may not have wheels for it yet and
`pip` stops with "no matching distribution". Install the previous Python 3 release too, delete `.venv`,
create it with that version (`py -3.X -m venv .venv`) and run `install.bat` again.

Debugging: `OptiTray.bat --debug` keeps a console with logs, enables DevTools (F12) and stops
the popup from hiding when it loses focus. The log file is
`%LOCALAPPDATA%\OptiTray\optitray.log`.

## Build an exe

To hand OptiTray to someone without Python, build a normal Windows app on any Windows 10/11 PC
with Python 3.11 or newer:

```bat
build.bat              :: or: py -3 scripts\build.py   (add --clean to rebuild .venv-build)
```

Output in `dist\`:

| File | What it is |
|---|---|
| `OptiTray\OptiTray.exe` (+ `_internal\`) | the app, runs in place |
| `OptiTray-2.0.0-portable.zip` | that folder zipped: unzip anywhere and run `OptiTray.exe` |
| `OptiTray-Setup-2.0.0.exe` | per-user installer (no admin), Start menu entry, uninstaller; only if [NSIS](https://nsis.sourceforge.io) 3.08+ is installed |
| `SHA256SUMS.txt` | checksums of the above |

The exe bundles its own Python, so the target PC only needs the WebView2 Runtime (the
installer warns if it is missing).

What `scripts\build.py` does, stopping at the first failure:

1. Runs the dependency gate on `requirements.txt` **and** `requirements-build.txt` (needs internet).
2. Creates `.venv-build` and installs both with hashes, wheels only.
3. Runs the self-tests.
4. Runs PyInstaller with `OptiTray.spec`: one-folder, windowed, icon and version info, no UPX.
5. Checks the bundle contains the WebView2 and pythonnet DLLs and the popup files.
6. Signs `OptiTray.exe` (and the installer and uninstaller) if a certificate is configured.
7. Writes the portable zip and the installer, then the checksums.

Build tools (in `requirements-build.txt`, never shipped): pyinstaller 6.22.3,
pyinstaller-hooks-contrib 2026.10, altgraph 0.17.5, pefile 2024.8.26, pywin32-ctypes 0.2.3,
packaging 26.4, setuptools 84.2.1. All pass the same age, vulnerability and hash rules.

One-folder rather than a single exe: it starts faster, never unpacks itself to `%TEMP%`, and
antivirus tools flag it far less often. Unsigned exes still get a SmartScreen "unknown publisher"
prompt the first time.

### Signing

Set one of these before `build.bat` (needs `signtool.exe` from the Windows SDK):

* `SIGN_CERT_SHA1=<thumbprint>`: certificate in your Windows certificate store.
* `SIGN_PFX=<path>` and `SIGN_PFX_PASSWORD=<password>`: certificate file.
* Optional `SIGN_TIMESTAMP_URL` (default DigiCert, `none` to skip) and `SIGN_REQUIRED=1` to fail
  when no certificate is set.

## Using it

* **Left-click** the tray icon (or press **Ctrl + Alt + O**) to open or close the popup.
* **Right-click** for the menu: jump straight to a tool, pin the popup open, Start with Windows, Quit.
* In the popup: type to filter tools, Enter to open, Esc to go back or hide, click a result to copy it.
* Drag the title bar to move the popup. Pinned popups stay where you put them.

Tools: dB / power, wavelength ↔ frequency (incl. centre + span ranges), Fabry–Pérot (both
directions), frequency mixing (SFG/DFG/SHG), photon & detector, linewidth & coherence, pulse
train, Gaussian beam, fiber, SBS threshold.

## Layout

```
OptiTray.pyw            launcher (adds this folder to sys.path, calls optitray.app.main)
optitray/app.py         pywebview window, tray actions, offline hardening
optitray/win32.py       tray icon, context menu, hotkey, single instance, monitor maths (ctypes)
optitray/placement.py   where the popup goes next to the tray icon (pure, tested)
optitray/policy.py      which URLs the popup may load (pure, tested)
optitray/autostart.py   "Start with Windows" (HKCU Run key, no admin)
optitray/web/           the popup: index.html, bridge.js, app.js, tools.js, calc.js, styles.css
optitray/_shims/        stand-in for pywebview's proxy_tools dependency (see below)
scripts/check_deps.py   dependency gate (age, yanked, vulnerabilities, hashes)
scripts/build.py        builds the exe, portable zip and installer (build.bat runs it)
scripts/installer.nsi   per-user NSIS installer
OptiTray.spec           PyInstaller recipe
tests/                  test_host.py (Python), calc.test.js (calculator maths, needs Node)
```

The calculators are unchanged from v1.3.0: `optitray/web/calc.js` is the same tested module.
To add a tool, add it to `optitray/web/tools.js` and to the `TOOLS` list in `optitray/app.py`
(a test checks the two lists match).

## Offline and security

* The page is a local `file://` page. pywebview's built-in HTTP server is never started.
* Every request that is not a bundled file under `optitray/web/` (or an inline `data:` image) is
  answered with 403 inside WebView2, and any navigation away from `index.html` is cancelled.
  Pop-up windows are refused.
* WebView2 is started with a dead proxy (`127.0.0.1:9`, loopback included), background
  networking, component updates, SmartScreen lookups, sync and pings turned off.
* Strict Content-Security-Policy: no inline script, no eval, `connect-src 'none'`.
* The page can call exactly four Python functions (`hide`, `quit`, `menu`, `set_pinned`). They
  are hidden from pywebview's generated JS API (which needs `eval`); `bridge.js` posts to them
  directly.
* No DevTools, context menus, zoom, autofill or password saving unless `--debug` is given.
* Settings (last tool, inputs) live in WebView2 local storage under `%LOCALAPPDATA%\OptiTray\WebView2`.

### Dependencies

Seven packages, all exact pins with SHA-256 hashes, wheels only (nothing is compiled at
install time). On 2026-12-07 all are at least 7 days old, none yanked, no known
vulnerabilities, none marked inactive:

| Package | Version | Why |
|---|---|---|
| pywebview | 6.2.1 | WebView2 window (includes the WebView2 SDK DLLs) |
| pythonnet | 3.2.1 | lets pywebview drive WinForms / WebView2 (.NET) |
| clr-loader | 0.3.1 | pythonnet dependency |
| cffi | 2.1.1 | clr-loader dependency |
| pycparser | 3.12 | cffi dependency |
| bottle | 0.13.5 | imported by pywebview; its server is never started here |
| typing-extensions | 4.16.0 | pywebview dependency |

`proxy_tools` (a pywebview dependency last released in 2014, source-only) is **not** installed.
Building it would pull unpinned build tools; `optitray/_shims/proxy_tools.py` supplies the single
decorator pywebview imports. Because of that, `pip check` will list `proxy-tools` as missing; that
is expected.

Before changing any pin:

```bat
.venv\Scripts\python scripts\check_deps.py            :: checks every pin, lists eligible upgrades
.venv\Scripts\python scripts\check_deps.py requirements-build.txt   :: same for the build tools
.venv\Scripts\python scripts\check_deps.py --rehash   :: after editing versions, rewrite the hashes
```

The check fails on a release younger than 7 days, a yanked release, a known vulnerability
(PyPI's OSV advisories), an inactive project, or a hash PyPI does not serve. It needs
internet access; the app does not.

## Tests

```bat
.venv\Scripts\python -m unittest discover -s tests     :: host logic (runs in install.bat too)
node --test                                           :: calculator maths (optional, needs Node 22+)
```

## Differences from the Electron build

* No bundled browser: WebView2 is kept up to date by Windows. Run from source it is about 4 MB of
  Python packages; the packaged exe should be roughly 25 to 30 MB (estimate, not yet built) instead of the 150 MB Electron build.
* "Start with Windows" points at the exe (packaged) or at this folder's `.venv` (from source), so
  turn it off before moving either.
* Tested from source on Windows 11 with Python 3.14.6: `install.bat` steps, all tests and app start-up pass.
  The packaged exe has not been built and tested yet.

## License

GPL-3.0-only, as before.
