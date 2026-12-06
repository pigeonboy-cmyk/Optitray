# Contributing to OptiTray

Thanks for helping. Bug reports, formula corrections and new optics tools are all welcome.

By taking part you agree to the [code of conduct](CODE_OF_CONDUCT.md). Report security problems privately as
described in [SECURITY.md](SECURITY.md), not in public issues.

## Reporting bugs and requesting features

Use the issue templates. For a wrong result, please give the tool, the inputs and units, what OptiTray showed, and the
value you expected with its source (a formula, textbook or datasheet).

## Development setup

OptiTray 2.0 lives in `optitray-python/`. You need Windows 10/11 and Python 3.11 or newer (Node.js 22+ only for
the calculator tests).

```powershell
cd optitray-python
.\install.bat                                       # once: .venv, pinned packages, self-tests
.\OptiTray.bat --debug                              # run with logs and DevTools (F12)
.venv\Scripts\python -m unittest discover -s tests   # host tests
node --test                                         # calculator tests
```

`build.bat` builds the exe, portable zip and installer. See [optitray-python/README.md](optitray-python/README.md)
for the code layout. The Electron 1.3.0 code in `optitray-source/` is kept for reference; its own setup is in
[optitray-source/README.md](optitray-source/README.md#build-from-source).

## Pull requests

1. Fork the repository and create a branch from `main`.
2. Keep each pull request to one change.
3. Add or update tests in `optitray-python/tests/` for any change to `optitray/web/calc.js`. Both test commands
   above must pass.
4. Put physics in `optitray/web/calc.js` (pure functions, SI units) and UI in `optitray/web/tools.js`. A new tool
   also goes in the `TOOLS` list in `optitray/app.py`.
5. Update the README if you add a tool or change behaviour.

### Ground rules

These keep the app safe and small, and pull requests that break them will not be merged:

- **No network access.** The app must stay fully offline: no telemetry, update checks, CDNs or web fonts.
- **No new dependencies without discussion.** There are seven pinned runtime packages. Open an issue first if you
  think one is needed. Any new dependency must be exact-pinned with hashes, ship wheels, use a GPL-compatible
  license, have no known vulnerabilities and be at least 7 days old (`scripts/check_deps.py` checks this).
- **Keep the popup locked down.** Leave the request blocking, the Content-Security-Policy and the four-function
  bridge in place, and build the DOM with `textContent` / `createElement`, never `innerHTML`.

## License

OptiTray is licensed under the [GNU General Public License v3.0](LICENSE). By submitting a contribution you agree
that it is licensed under the same terms.
