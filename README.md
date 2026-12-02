# OptiTray

A small Windows 10/11 system-tray utility with quick calculators for optical engineers.
Left-click the tray icon (or press **Ctrl + Alt + O**) to open the popup. Right-click the icon for a menu
that jumps straight to a tool, pins the popup open, toggles *Start with Windows*, or quits.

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

## Install

- `OptiTray-Setup-1.3.0.exe`: per-user installer (no admin rights). It adds a Start-menu entry and an entry under
  Settings → Apps for uninstalling, then launches into the tray.
- `OptiTray-1.3.0-portable.zip`: unzip anywhere and run `OptiTray-win32-x64\OptiTray.exe`. No install.

The builds published here are unsigned (signing needs your own certificate, see [Code signing](#code-signing)), so Windows
SmartScreen may show "Windows protected your PC". Choose **More info → Run anyway**.
On Windows 11 the icon may land in the hidden-icons overflow (^). Drag it onto the taskbar to keep it visible.

To build OptiTray yourself, see [Build from source](#build-from-source).

## Network and security

- **Fully offline.** The app makes no network requests: no updates, telemetry, fonts or CDNs. Every request that is not a
  file inside the app folder is cancelled in `optitray-source/src/main.js`. Pop-up windows, navigation, redirects and `<webview>` are
  blocked for every web page the app creates, and all browser permissions except clipboard write are denied. The page also
  carries a strict Content-Security-Policy (`'self'` only, no plugins, no `<base>`, no form posts).
- **IPC sender checks.** The main process accepts IPC messages only from the bundled popup page in its own window.
- **Electron fuses.** The build turns off `ELECTRON_RUN_AS_NODE`, `NODE_OPTIONS` and `--inspect`, so the (signed) exe
  cannot be used to run someone else's code, and turns cookie encryption on.
- **Safe installer.** The installer always installs into a folder named `OptiTray`, and the installer and uninstaller only
  delete a folder that contains an OptiTray install, even when started with `/D=<folder>`.
- **No runtime npm packages.** The shipped app is the official Electron runtime plus the files in `src/`.
- **Minimal, pinned build dependencies.** Four exact-pinned dev dependencies (`electron` 45.4.1, `@electron/get`,
  `@electron-internal/extract-zip`, `resedit`), 15 packages in total, no install scripts, no deprecation warnings.
  electron-builder is not used.
- **pnpm only, with a 7-day rule.** `pnpm-workspace.yaml` sets `minimumReleaseAge: 10080`, so pnpm never resolves a package
  version (direct or transitive) published less than 7 days ago, and refuses a lockfile that contains one. Install scripts are
  blocked for every dependency, trust downgrades and non-registry sub-dependencies are rejected, and pnpm itself is pinned
  through `packageManager` (Corepack).
- **Checked before every build.** `scripts/check-deps.mjs` runs first in `pnpm dist` and stops the build if pnpm or the 7-day
  setting is missing, if any package in `pnpm-lock.yaml` (pnpm included) is less than 7 days old according to the registry, or if
  `pnpm audit` reports any vulnerability of any severity. It also lists newer versions that have become eligible.
- **Verified runtime.** The build downloads the Electron zip from the official GitHub release and checks its SHA-256
  against the checksums published inside the `electron` npm package before using it.
- **Renderer is sandboxed** (`sandbox`, `contextIsolation`, no Node integration). It only gets six IPC calls (hide, pin, menu, quit, and two listeners).
- **Optional code signing** of the exe, installer and uninstaller (no extra npm packages); see [Code signing](#code-signing)
  and [SIGNING.md](optitray-source/SIGNING.md).
- `pnpm audit` (27 Nov 2026): 0 vulnerabilities in 31 packages. Newest package used: electron 45.4.1 (19 Nov 2026).
  Dependabot checks the pinned dependencies weekly, with the same 7-day cooldown.
- Report vulnerabilities privately; see [SECURITY.md](SECURITY.md).

## Build from source

Everything below runs on Windows 10/11 in PowerShell or Windows Terminal. Commands run in the `optitray-source` folder of the repository unless noted.

### 1. Install the tools (once per computer)

| Tool | Needed for | Install |
|---|---|---|
| Node.js 22.12 or newer (LTS recommended) | everything | [nodejs.org](https://nodejs.org) or `winget install OpenJS.NodeJS.LTS` |
| pnpm 12.22.0, through Corepack | installing packages, building | see below |
| NSIS 3.08 or newer | the `OptiTray-Setup-<version>.exe` installer only | `winget install NSIS.NSIS` |
| Git | cloning the repository | `winget install Git.Git` |

Turn on pnpm with Corepack. This is a one-time, computer-wide setting, so it can run from any folder, but it writes next to
Node in `C:\Program Files\nodejs` and so needs an **administrator** terminal (Start menu → right-click Terminal →
*Run as administrator*):

```powershell
corepack enable pnpm
```

If `corepack` is not recognised (Node 25 and newer no longer include it), run `npm install -g corepack@latest` in the same
administrator terminal first. Close the administrator window afterwards; everything else runs in a normal terminal.
Corepack then uses the exact pnpm version pinned in `package.json`. npm and yarn are not supported: the build stops if it
finds `package-lock.json` or `yarn.lock`.

### 2. Get the source and install dependencies

```powershell
git clone https://github.com/pigeonboy-cmyk/Optitray.git
cd Optitray\optitray-source
```

```powershell
cd optitray-source
pnpm install                      # exact versions from pnpm-lock.yaml; refuses anything published less than 7 days ago
pnpm exec install-electron --no   # once: downloads the Electron runtime used by `pnpm start`
```

### 3. Run and test

```powershell
pnpm start   # run the app from source (look for the icon in the tray)
pnpm test    # unit tests for the calculation core (src/calc.js)
pnpm check   # 7-day age check of every locked package + pnpm audit
```

### 4. Build the Windows app

```powershell
pnpm dist
```

This runs `pnpm check` first and stops on any too-new package or vulnerability, then writes to `dist/`:

| Output | What it is |
|---|---|
| `dist/OptiTray-win32-x64/` | the unpacked app; run `OptiTray.exe` in it |
| `dist/OptiTray-<version>-portable.zip` | the portable build |
| `dist/OptiTray-Setup-<version>.exe` | the installer (only when NSIS is installed) |

The first build downloads the official Electron zip (about 110 MB) and checks its SHA-256; later builds use the cached copy.
Builds are unsigned unless a code-signing certificate is configured; see [Code signing](#code-signing) and [SIGNING.md](optitray-source/SIGNING.md).

### Other commands

```powershell
pnpm deps:update   # move every dependency, and pnpm, to the newest version that is at least 7 days old
pnpm icons         # regenerate the icons in assets/
pnpm sign --status # show which signing method is configured
```

The build scripts are `scripts/build.mjs`, `scripts/check-deps.mjs`, `scripts/sign.mjs` and `scripts/installer.nsi`.

## Code signing

`pnpm dist` signs `OptiTray.exe` (before it goes into the zip and installer), the uninstaller and the installer, with an
RFC 3161 timestamp, and verifies each signature. It signs only when you set one of these in the environment, and otherwise
builds unsigned. Set `SIGN_REQUIRED=1` to make an unsigned build an error instead. Keep certificates and passwords out of
the source folder (`*.pfx`, `*.p12` and `.env` are git-ignored).

| Certificate | Set | Tool |
|---|---|---|
| Azure Trusted Signing (recommended, about $10/month) | `SIGN_AZURE_DLIB` (path to `Azure.CodeSigning.Dlib.dll`) and `SIGN_AZURE_METADATA` (path to `metadata.json`), then `az login` | signtool |
| OV / EV certificate in the Windows store or on a USB token | `SIGN_CERT_SHA1` (thumbprint) | signtool |
| .pfx file | `SIGN_PFX` and `SIGN_PFX_PASSWORD` | signtool on Windows, osslsigncode elsewhere |

Optional: `SIGNTOOL` (path to signtool.exe; otherwise PATH and the Windows 10/11 SDK are searched), `SIGN_TIMESTAMP_URL`
(default DigiCert, or Microsoft's for Azure). signtool comes with the Windows SDK
(`winget install Microsoft.WindowsSDK.10.0.26100`). Example in PowerShell:

```powershell
$env:SIGN_CERT_SHA1 = "0123456789ABCDEF0123456789ABCDEF01234567"
$env:SIGN_REQUIRED = "1"
pnpm dist
```

`pnpm sign --status` shows which method is configured, and `pnpm sign <file.exe>` signs a single file.
Signing has to run where the certificate is, so the builds made in the cloud are unsigned.
Certificate options and what signing does for SmartScreen are in [SIGNING.md](optitray-source/SIGNING.md).

Layout (inside `optitray-source/`):

- `src/calc.js`: pure calculation core (SI units, no dependencies), shared by tests and UI.
- `src/renderer/tools.js`: tool definitions (inputs per mode + compute → result rows). Add a tool here.
- `src/renderer/app.js`: popup UI (tool list, fields, results, copy, persistence).
- `src/main.js`: tray icon, popup positioning above the taskbar, context menu, hotkey. New tools also go in its `TOOLS` menu list.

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
