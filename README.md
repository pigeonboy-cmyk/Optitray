# OptiTray

A small Windows 10/11 system-tray utility with quick calculators for optical engineers.
Left-click the tray icon (or press **Ctrl + Alt + O**) to open the popup. Right-click the icon for a menu
that jumps straight to a tool, pins the popup open, toggles *Start with Windows*, or quits.

**Version 2.0** is a rewrite that runs from Python and shows the popup in Microsoft Edge WebView2, which Windows
already keeps up to date. It has the same 10 tools and the same interface as the Electron version (1.3.0), with a
much smaller footprint. The 2.0 code is in [`optitray-python/`](optitray-python/); the Electron 1.3.0 code stays in
[`optitray-source/`](optitray-source/) (see [Electron version (1.3.0)](#electron-version-130)).

## Tools

| # | Tool | What it does |
|---|------|--------------|
| 1 | **dB & power** | Gain triangle (solve gain, output or input power, mixed units mW / W / dBm / dBW), power unit converter, ratio ↔ dB (power or field). |
| 2 | **Wavelength ↔ frequency** | Single value → λ (vacuum and in a medium), ν, wavenumber, photon energy, ω, period. **Center + span** (span in nm, pm, GHz, THz or cm⁻¹) and **start / stop** range conversion in both domains. |
| 3 | **Fabry–Pérot** | Cavity → FSR (Hz and nm), finesse, coefficient of finesse, FWHM, Q, photon lifetime, peak transmission, mode number, Airy plot. Supports unequal mirrors, intracavity loss and tilt. Inverse: FSR + finesse (or FWHM) → cavity length and mirror reflectivity. |
| 4 | **Frequency mixing** | SFG, DFG, SHG, THG, 4HG, OPO idler (ωp − ωs), FWM (2ω1 − ω2 and 2ω2 − ω1), with any input unit. |
| 5 | **Photon & detector** | Photon energy, photon rate, responsivity ↔ QE, photocurrent, shot-noise density. |
| 6 | **Linewidth & coherence** | Δλ ↔ Δν ↔ Δk, Q, coherence time and length, transform-limited pulse width. |
| 7 | **Pulse train** | Pulse energy, peak power (sech², Gaussian, Lorentzian, square), duty cycle, photons per pulse, transform-limited bandwidth, peak fluence and intensity. |
| 8 | **Gaussian beam** | Rayleigh range, divergence, BPP, w(z), R(z), Gouy phase (with M² and index); lens focusing spot size. |
| 9 | **Fiber** | NA, acceptance angle, V-number, single-mode cutoff, MFD (Marcuse), group delay, dispersion broadening. |
| 10 | **SBS threshold** | Stimulated Brillouin threshold from wavelength, fiber length, fiber (presets: SMF-28 Ultra, PM1550-XP, PM1300-XP, PM980-XP, HI 1060, PM780-HP, 780HP, or custom MFD / core + NA), attenuation, polarization factor, gain coefficient (bulk silica 5e-11 m/W, Ge-doped core 2.5e-11 m/W, or custom) and source linewidth. Compares input power to threshold (margin in dB), gives the longest fiber that stays below threshold, Aeff, Leff, Brillouin shift and Stokes wavelength, and plots threshold vs length. |

Everything recalculates as you type. Inputs accept scientific notation (`1.2e-3`), and **↑ / ↓** nudges the last digit
(Shift for ×10). Click any result to copy it. Esc goes back to the tool list, or hides the popup from the list.
Inputs are remembered between sessions.

## Install (2.0)

You need Windows 10/11, **Python 3.11 or newer** (64-bit, from [python.org](https://www.python.org)) and the
Microsoft Edge WebView2 Runtime (already on Windows 11 and current Windows 10).

```powershell
git clone https://github.com/pigeonboy-cmyk/Optitray.git
cd Optitray\optitray-python
.\install.bat    # one time: makes .venv, installs the pinned packages, runs the self-tests, adds a Start menu shortcut
.\OptiTray.bat   # start (no console window); add --debug for logs and DevTools
```

`install.bat` uses the newest Python 3 the `py` launcher finds. 3.11 is the minimum because the pinned packages
need it. If a just-released Python has no wheels for them yet, see
[optitray-python/README.md](optitray-python/README.md#run-it).

On Windows 11 the icon may land in the hidden-icons overflow (^). Drag it onto the taskbar to keep it visible.

### Build an exe

`optitray-python\build.bat` builds a standalone app that needs no Python on the target PC:
`OptiTray.exe` (one folder), `OptiTray-2.0.0-portable.zip`, and with [NSIS](https://nsis.sourceforge.io) 3.08+ a
per-user installer `OptiTray-Setup-2.0.0.exe`, plus `SHA256SUMS.txt`. Builds are unsigned unless you set
`SIGN_CERT_SHA1` (certificate in the Windows store) or `SIGN_PFX` and `SIGN_PFX_PASSWORD` (certificate file) before
running it; `signtool.exe` from the Windows SDK is needed for signing. Unsigned builds get a SmartScreen
"Windows protected your PC" prompt: choose **More info → Run anyway**. Details are in
[optitray-python/README.md](optitray-python/README.md#build-an-exe).

## Network and security (2.0)

- **Fully offline.** The popup is a local page. Every request that is not a bundled file is refused inside WebView2,
  navigation away from the page and pop-up windows are cancelled, and WebView2 runs with a dead proxy and its
  background networking, update, SmartScreen and sync features turned off.
- **Strict Content-Security-Policy**: no inline script, no eval, no network connections.
- **Small bridge.** The page can call exactly four Python functions (hide, quit, menu, pin).
- **Pinned, checked dependencies.** Seven runtime packages, exact versions with SHA-256 hashes, wheels only.
  `scripts/check_deps.py` fails on any release younger than 7 days, a yanked release, a known vulnerability or an
  inactive project, and runs before every build. Dependabot checks the pins weekly with the same 7-day cooldown.
- Report vulnerabilities privately; see [SECURITY.md](SECURITY.md).

The full list is in [optitray-python/README.md](optitray-python/README.md#offline-and-security).

## Layout

| Folder | What it is |
|---|---|
| `optitray-python/` | OptiTray 2.0 (Python + WebView2). `optitray/web/calc.js` is the calculation core, `optitray/web/tools.js` the tool definitions, `optitray/app.py` the window and tray. |
| `optitray-source/` | OptiTray 1.3.0 (Electron), kept for reference and for its published builds. |

The calculation core (`calc.js`) and tool definitions (`tools.js`) are the same in both versions. To add a tool in 2.0,
add it to `optitray-python/optitray/web/tools.js` and to the `TOOLS` list in `optitray-python/optitray/app.py`.

## Tests

```powershell
cd optitray-python
.venv\Scripts\python -m unittest discover -s tests   # host logic
node --test                                         # calculator maths (needs Node 22+)
```

## Electron version (1.3.0)

The previous release, built with Electron 45, is in [`optitray-source/`](optitray-source/). Its installer
(`OptiTray-Setup-1.3.0.exe`) and portable zip (`OptiTray-1.3.0-portable.zip`) work as before. Building it needs
Node.js 22.12+ and pnpm; the steps, its security design and code signing are in
[optitray-source/README.md](optitray-source/README.md#build-from-source).

## Conventions and assumptions

- Wavelengths are vacuum wavelengths unless labelled "in medium". c = 299 792 458 m/s, CODATA h and e.
- Spectral ranges: the span is applied symmetrically in the domain you enter it in, and the end points are converted exactly
  (not with the small-span approximation). Linewidth tool uses Δν = cΔλ/λ².
- Fabry–Pérot finesse is reflectivity-limited, 𝓕 = π√R/(1−R) with R = √(R1R2)·(1 − loss per pass). Inverse reflectivity assumes equal lossless mirrors.
- Mixing is energy conservation only (no phase matching).
- SBS uses the Smith criterion Pth = 21·K·Aeff/(gB·Leff) for a CW pump, with Aeff = π·MFD²/4 and Leff = (1 − e^(−αL))/α.
  K = 1 for maintained polarization (PM fiber, aligned), 1.5 for scrambled, 2 for fully random. Preset MFDs are datasheet values
  at their reference wavelength, scaled to your wavelength with the Marcuse fit; preset attenuation is editable and remembered per fiber.
  Source linewidth reduces the gain by ΔνB/(ΔνB + Δνp) (Lorentzian), with ΔνB = 20 MHz at 1550 nm scaled as 1/λ².
  Brillouin shift uses n = 1.45 and an acoustic velocity of 5960 m/s. Expect real thresholds to differ by up to about 2×.
- Gaussian beam: 1/e² radius, divergence θ = M²λ/(πw₀n). Focusing uses w₀ = M²λf/(πw_in).

## Contributing

Bug reports, formula corrections and new tools are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[code of conduct](CODE_OF_CONDUCT.md).

## License

OptiTray is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE) for the full text.
