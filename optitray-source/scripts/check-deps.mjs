// OptiTray dependency gate. Runs before every build (`pnpm dist`), and stops the build if:
//
//   1. the project is not using pnpm, or pnpm-workspace.yaml lost its 7-day minimumReleaseAge;
//   2. any package in pnpm-lock.yaml (direct, transitive, or pnpm itself) was published
//      less than 7 days ago, according to the registry;
//   3. `pnpm audit` reports any vulnerability, of any severity.
//
// It also lists direct dependencies that have a newer version which is already 7 days old.
//
//   node scripts/check-deps.mjs            check only (used by `pnpm dist`)
//   node scripts/check-deps.mjs --update   pin every direct dependency (and pnpm itself) to the
//                                          newest stable version that is at least 7 days old,
//                                          reinstall, then run the checks
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const MIN_AGE_DAYS = 7;
const MIN_AGE_MS = MIN_AGE_DAYS * 24 * 3600 * 1000;
const NOW = Date.now();
const UPDATE = process.argv.includes('--update');
const log = (...a) => console.log('•', ...a);
const fail = (msg) => { console.error(`\n✖ ${msg}\n`); process.exit(1); };

function pnpm(args, opts = {}) {
  // shell on Windows so pnpm.cmd / corepack shims resolve; every argument here is a constant
  // or a package name read from the lockfile and validated below.
  const r = spawnSync('pnpm', args, { cwd: ROOT, encoding: 'utf8', shell: process.platform === 'win32', ...opts });
  if (r.error) fail(`could not run pnpm (${r.error.message}). Run "corepack enable" first.`);
  return r;
}

// ---------------------------------------------------------------- 1. pnpm + policy
const pkgPath = path.join(ROOT, 'package.json');
const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
if (!/^pnpm@\d+\.\d+\.\d+/.test(pkg.packageManager || '')) fail('package.json must pin "packageManager": "pnpm@x.y.z".');
if (fs.existsSync(path.join(ROOT, 'package-lock.json')) || fs.existsSync(path.join(ROOT, 'yarn.lock'))) {
  fail('Found package-lock.json or yarn.lock. This project uses pnpm only; delete them.');
}
const ws = fs.readFileSync(path.join(ROOT, 'pnpm-workspace.yaml'), 'utf8');
const age = Number((ws.match(/^minimumReleaseAge:\s*(\d+)\s*$/m) || [])[1]);
if (!(age >= MIN_AGE_DAYS * 24 * 60)) fail(`pnpm-workspace.yaml must set minimumReleaseAge to at least ${MIN_AGE_DAYS * 24 * 60} (7 days).`);
const pnpmVer = pnpm(['--version']).stdout.trim();
log(`pnpm ${pnpmVer}, minimumReleaseAge ${age} min (${(age / 1440).toFixed(1)} days)`);
if (`pnpm@${pnpmVer}` !== pkg.packageManager.split('+')[0]) fail(`pnpm ${pnpmVer} is running but package.json pins ${pkg.packageManager}. Run "corepack enable".`);

// ---------------------------------------------------------------- registry helpers
const NAME_RE = /^(@[a-z0-9][\w.-]*\/)?[a-z0-9][\w.-]*$/i;
const timesCache = new Map();
async function publishTimes(name) {
  if (!NAME_RE.test(name)) fail(`unexpected package name in lockfile: ${name}`);
  if (!timesCache.has(name)) {
    timesCache.set(name, new Promise((resolve) => {
      // async spawn so lookups run in parallel
      import('node:child_process').then(({ spawn }) => {
        const ch = spawn('pnpm', ['view', name, 'time', '--json'], { cwd: ROOT, shell: process.platform === 'win32' });
        let out = '';
        ch.stdout.on('data', (d) => { out += d; });
        ch.on('close', (code) => {
          try { resolve(code === 0 ? JSON.parse(out) : null); } catch { resolve(null); }
        });
      });
    }));
  }
  return timesCache.get(name);
}
const isStable = (v) => /^\d+\.\d+\.\d+$/.test(v);
const cmp = (a, b) => { const x = a.split('.').map(Number), y = b.split('.').map(Number); return x[0] - y[0] || x[1] - y[1] || x[2] - y[2]; };
async function newestEligible(name) {
  const t = await publishTimes(name);
  if (!t) return null;
  return Object.entries(t)
    .filter(([v, d]) => isStable(v) && NOW - Date.parse(d) >= MIN_AGE_MS)
    .map(([v]) => v).sort(cmp).pop() || null;
}
async function pool(items, n, fn) {
  const out = []; let i = 0;
  await Promise.all(Array.from({ length: n }, async () => { while (i < items.length) { const k = i++; out[k] = await fn(items[k]); } }));
  return out;
}

// ---------------------------------------------------------------- optional: update pins
const direct = Object.keys({ ...pkg.dependencies, ...pkg.devDependencies });
if (UPDATE) {
  log('finding the newest version of each direct dependency that is at least 7 days old…');
  let changed = false;
  for (const name of direct) {
    const v = await newestEligible(name);
    if (!v) fail(`no eligible version found for ${name}`);
    const group = pkg.dependencies?.[name] ? 'dependencies' : 'devDependencies';
    if (pkg[group][name] !== v) { log(`${name}: ${pkg[group][name]} → ${v}`); pkg[group][name] = v; changed = true; }
  }
  const pv = await newestEligible('pnpm');
  if (pv && pkg.packageManager !== `pnpm@${pv}`) { log(`pnpm: ${pkg.packageManager} → pnpm@${pv}`); pkg.packageManager = `pnpm@${pv}`; changed = true; }
  if (changed) {
    fs.writeFileSync(pkgPath, JSON.stringify(pkg, null, 2) + '\n');
    log('package.json updated, reinstalling (pnpm resolves transitive packages with the same 7-day rule)…');
    const r = pnpm(['install', '--no-frozen-lockfile'], { stdio: 'inherit' });
    if (r.status !== 0) fail('pnpm install failed');
    if (pv && `pnpm@${pv}` !== `pnpm@${pnpmVer}`) log(`pnpm itself changed: rerun this command so the new pnpm checks the lockfile.`);
  } else log('all direct dependencies are already at the newest eligible version');
}

// ---------------------------------------------------------------- 2. release age of every locked package
const lock = fs.readFileSync(path.join(ROOT, 'pnpm-lock.yaml'), 'utf8');
// pnpm-lock.yaml can hold several YAML documents (pnpm itself, then the project): read every packages: block
const pkgSection = lock.split(/^packages:\s*$/m).slice(1).map((s) => s.split(/^\S/m)[0]).join('\n');
const locked = [...new Set([...pkgSection.matchAll(/^ {2}'?((?:@[^@/\s]+\/)?[^@\s']+)@(\d[^('\s:]*)/gm)].map((m) => `${m[1]}@${m[2]}`))];
if (!locked.length) fail('no packages found in pnpm-lock.yaml');
log(`checking publish dates of ${locked.length} locked packages…`);
const ages = await pool(locked, 8, async (id) => {
  const at = id.lastIndexOf('@');
  const name = id.slice(0, at), version = id.slice(at + 1);
  const t = await publishTimes(name);
  const when = t && t[version] ? Date.parse(t[version]) : NaN;
  return { id, name, version, when };
});
const unknown = ages.filter((a) => !Number.isFinite(a.when));
if (unknown.length) fail(`could not read the publish date of: ${unknown.map((a) => a.id).join(', ')} (registry unreachable?)`);
const young = ages.filter((a) => NOW - a.when < MIN_AGE_MS);
if (young.length) {
  fail(`these packages are less than ${MIN_AGE_DAYS} days old:\n  ${young.map((a) => `${a.id} (published ${new Date(a.when).toISOString().slice(0, 10)})`).join('\n  ')}`);
}
const youngest = ages.reduce((a, b) => (b.when > a.when ? b : a));
log(`all ${ages.length} packages are at least ${MIN_AGE_DAYS} days old (newest: ${youngest.id}, ${new Date(youngest.when).toISOString().slice(0, 10)})`);

if (!UPDATE) {
  const notes = [];
  for (const name of direct) {
    const want = await newestEligible(name);
    const have = pkg.dependencies?.[name] || pkg.devDependencies?.[name];
    if (want && have && cmp(want, have) > 0) notes.push(`${name} ${have} → ${want}`);
  }
  if (notes.length) log(`newer eligible versions exist (run "pnpm deps:update"): ${notes.join(', ')}`);
}

// ---------------------------------------------------------------- 3. audit
log('pnpm audit…');
const audit = pnpm(['audit', '--json']);
let report;
try { report = JSON.parse(audit.stdout); } catch { fail(`pnpm audit did not return a report:\n${audit.stdout}${audit.stderr}`); }
const v = report.metadata?.vulnerabilities || {};
const total = Object.values(v).reduce((s, n) => s + n, 0);
if (total) {
  const lines = Object.values(report.advisories || {}).map((a) => `  ${a.severity}: ${a.module_name} ${a.vulnerable_versions} (${a.title}) ${a.url}`);
  fail(`pnpm audit found ${total} vulnerabilities:\n${lines.join('\n')}`);
}
log(`audit clean: 0 vulnerabilities in ${report.metadata?.totalDependencies ?? '?'} packages`);
