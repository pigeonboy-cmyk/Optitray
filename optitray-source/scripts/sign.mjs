// Authenticode signing for OptiTray. Used by scripts/build.mjs (OptiTray.exe), and by the NSIS
// script (installer and uninstaller, through !finalize / !uninstfinalize).
//
//   node scripts/sign.mjs <file.exe> [...]     sign and verify files
//   node scripts/sign.mjs --status              show which signing method is configured
//
// Configure ONE method with environment variables (never commit them):
//
//   Azure Trusted Signing (Windows):
//     SIGN_AZURE_DLIB      path to Azure.CodeSigning.Dlib.dll (from the Microsoft.Trusted.Signing.Client package)
//     SIGN_AZURE_METADATA  path to metadata.json  {"Endpoint": ..., "CodeSigningAccountName": ..., "CertificateProfileName": ...}
//                          (sign in first with `az login`, or set the AZURE_* service-principal variables)
//   Certificate in the Windows store or on a hardware token (EV / OV USB token):
//     SIGN_CERT_SHA1       certificate thumbprint
//   PFX file (Windows signtool, or osslsigncode on Linux / macOS):
//     SIGN_PFX             path to the .pfx / .p12
//     SIGN_PFX_PASSWORD    its password
//
// Optional:
//   SIGN_TIMESTAMP_URL  RFC 3161 timestamp server (default: DigiCert; Microsoft's for Azure).
//                       "none" skips the timestamp (testing only: the signature then expires with the certificate)
//   SIGNTOOL            full path to signtool.exe (otherwise PATH and the Windows 10/11 SDK are searched)
//   SIGN_REQUIRED=1     fail the build when no method is configured (otherwise it builds unsigned)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const E = process.env;
const NAME = 'OptiTray';

export function signingMethod() {
  if (E.SIGN_AZURE_DLIB && E.SIGN_AZURE_METADATA) return 'azure';
  if (E.SIGN_CERT_SHA1) return 'store';
  if (E.SIGN_PFX) return 'pfx';
  return null;
}
export const signingRequired = () => E.SIGN_REQUIRED === '1' || E.SIGN_REQUIRED === 'true';

function findSigntool() {
  if (E.SIGNTOOL) { if (!fs.existsSync(E.SIGNTOOL)) throw new Error(`SIGNTOOL not found: ${E.SIGNTOOL}`); return E.SIGNTOOL; }
  if (spawnSync('where', ['signtool'], { stdio: 'ignore' }).status === 0) return 'signtool';
  const kits = path.join(E['ProgramFiles(x86)'] || 'C:\\Program Files (x86)', 'Windows Kits', '10', 'bin');
  const arch = os.arch() === 'arm64' ? 'arm64' : 'x64';
  const vers = fs.existsSync(kits) ? fs.readdirSync(kits).filter((d) => /^10\./.test(d)).sort((a, b) => a.localeCompare(b, undefined, { numeric: true })).reverse() : [];
  for (const v of vers) { const p = path.join(kits, v, arch, 'signtool.exe'); if (fs.existsSync(p)) return p; }
  throw new Error('signtool.exe not found. Install the Windows SDK "Signing Tools" (winget install Microsoft.WindowsSDK.10.0.26100) or set SIGNTOOL.');
}

function run(cmd, args, secretIdx = []) {
  const shown = args.map((a, i) => (secretIdx.includes(i) ? '***' : a)).join(' ');
  const r = spawnSync(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], encoding: 'utf8' });
  if (r.error) throw new Error(`${cmd}: ${r.error.message}`);
  if (r.status !== 0) throw new Error(`${path.basename(cmd)} failed (${r.status}): ${shown}\n${r.stdout}${r.stderr}`);
  return r.stdout;
}

/** Sign one file in place and verify the signature. Returns false when no method is configured. */
export function signFile(file) {
  const method = signingMethod();
  if (!method) {
    if (signingRequired()) throw new Error('SIGN_REQUIRED is set but no signing method is configured (see scripts/sign.mjs).');
    return false;
  }
  if (!fs.existsSync(file)) throw new Error(`no such file: ${file}`);
  const desc = path.basename(file).toLowerCase().includes('setup') ? `${NAME} Setup` : NAME;

  if (process.platform === 'win32') {
    const st = findSigntool();
    const ts = E.SIGN_TIMESTAMP_URL || (method === 'azure' ? 'http://timestamp.acs.microsoft.com' : 'http://timestamp.digicert.com');
    const base = ['sign', '/v', '/fd', 'sha256', ...(ts === 'none' ? [] : ['/tr', ts, '/td', 'sha256']), '/d', desc];
    let args, secret = [];
    if (method === 'azure') args = [...base, '/dlib', E.SIGN_AZURE_DLIB, '/dmdf', E.SIGN_AZURE_METADATA, file];
    else if (method === 'store') args = [...base, '/sha1', E.SIGN_CERT_SHA1, file];
    else { args = [...base, '/f', E.SIGN_PFX, '/p', E.SIGN_PFX_PASSWORD || '', file]; secret = [args.length - 2]; }
    run(st, args, secret);
    run(st, ['verify', '/pa', '/q', file]);
  } else {
    if (method !== 'pfx') throw new Error(`${method} signing needs Windows (signtool). Use SIGN_PFX with osslsigncode on ${process.platform}.`);
    const ts = E.SIGN_TIMESTAMP_URL || 'http://timestamp.digicert.com';
    const tmp = `${file}.signing`;
    const args = ['sign', '-pkcs12', E.SIGN_PFX, '-pass', E.SIGN_PFX_PASSWORD || '', '-h', 'sha256', '-n', desc,
      ...(ts === 'none' ? [] : ['-ts', ts]), '-in', file, '-out', tmp];
    try { run('osslsigncode', args, [4]); }
    catch (e) { fs.rmSync(tmp, { force: true }); throw new Error(`${e.message}\n(osslsigncode is needed off Windows: apt install osslsigncode)`); }
    fs.renameSync(tmp, file);
    // Check the embedded digest matches the file. Chain trust is Windows' job (signtool verify on
    // Windows); a test or private-CA certificate fails osslsigncode's chain check, so it is reported only.
    const out = spawnSync('osslsigncode', ['verify', '-in', file], { encoding: 'utf8' }).stdout || '';
    const cur = (out.match(/Current message digest\s*:\s*([0-9A-F]+)/i) || [])[1];
    const calc = (out.match(/Calculated message digest\s*:\s*([0-9A-F]+)/i) || [])[1];
    if (!cur || cur !== calc) throw new Error(`signature check failed for ${file}:\n${out}`);
    if (!/Signature verification: ok/i.test(out)) console.log('  (signature is intact; the certificate does not chain to a root trusted on this machine)');
  }
  console.log(`• signed (${method}): ${path.basename(file)}`);
  return true;
}

// ---------------------------------------------------------------- CLI
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  try {
    if (!args.length || args[0] === '--status') {
      const m = signingMethod();
      console.log(m ? `signing method: ${m}` : `no signing method configured${signingRequired() ? ' (SIGN_REQUIRED is set: builds will fail)' : ' (builds are unsigned)'}`);
    } else for (const f of args) {
      if (!signFile(path.resolve(f))) console.log(`• not signed (no signing method configured): ${path.basename(f)}`);
    }
  } catch (e) { console.error(`✖ ${e.message}`); process.exit(1); }
}
