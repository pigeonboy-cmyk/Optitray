"""Supply-chain gate for OptiTray's Python dependencies (standard library only).

For every exact pin in requirements.txt it checks, against PyPI:
  * the release is at least MIN_AGE_DAYS old (no brand-new uploads),
  * it is not yanked and has no known vulnerabilities (PyPI's OSV-backed advisory list),
  * it is not marked "Development Status :: 7 - Inactive",
  * every hash in requirements.txt belongs to a file PyPI actually serves for that release.
It also lists newer releases that would pass the same rules, so pins can be bumped by hand.

    python scripts/check_deps.py            # check requirements.txt (exit 1 on any problem)
    python scripts/check_deps.py --rehash   # rewrite requirements.txt hashes for current pins
    python scripts/check_deps.py requirements-build.txt   # same for the build tools

Needs internet access (it talks to pypi.org). The app itself never does.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

MIN_AGE_DAYS = 7
REQ = Path(__file__).resolve().parent.parent / 'requirements.txt'
PIN = re.compile(r'^([A-Za-z0-9_.\-]+)==([^\s;\\]+)')
HASH = re.compile(r'--hash=sha256:([0-9a-f]{64})')


def pypi(path: str) -> dict:
    req = urllib.request.Request(f'https://pypi.org/pypi/{path}/json',
                                 headers={'User-Agent': 'optitray-check-deps'})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def parse(text: str) -> list[tuple[str, str, set[str], str]]:
    """[(name, version, hashes, raw block)] for each requirement (continuation lines joined)."""
    entries, block = [], []
    for line in text.splitlines():
        if not block and (not line.strip() or line.lstrip().startswith('#')):
            continue
        block.append(line)
        if not line.rstrip().endswith('\\'):
            raw = '\n'.join(block)
            m = PIN.match(raw.strip())
            if not m:
                raise SystemExit(f'not an exact pin: {raw.strip()[:60]}')
            entries.append((m.group(1), m.group(2), set(HASH.findall(raw)), raw))
            block = []
    return entries


def uploaded(files: list[dict]) -> datetime:
    return min(datetime.fromisoformat(f['upload_time_iso_8601'].replace('Z', '+00:00')) for f in files)


def stable(v: str) -> bool:
    return re.fullmatch(r'\d+(\.\d+)*(\.post\d+)?', v) is not None


def vkey(v: str):
    return tuple(int(x) for x in re.findall(r'\d+', v))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('files', nargs='*', type=Path, help='requirement files (default: requirements.txt)')
    ap.add_argument('--rehash', action='store_true', help='rewrite hashes for the current pins')
    args = ap.parse_args()
    status = 0
    for req in args.files or [REQ]:
        print(f'== {req.name}')
        status |= check(req.resolve(), args.rehash)
    return status


def check(REQ: Path, rehash: bool) -> int:
    text = REQ.read_text(encoding='utf-8')
    entries = parse(text)
    cutoff = datetime.now(timezone.utc) - timedelta(days=MIN_AGE_DAYS)
    problems, notes, out = [], [], text

    for name, version, hashes, raw in entries:
        rel = pypi(f'{name}/{version}')
        files = rel['urls']
        if not files:
            problems.append(f'{name} {version}: no files on PyPI')
            continue
        when = uploaded(files)
        served = {f['digests']['sha256'] for f in files}
        status = [c for c in rel['info'].get('classifiers', []) if c.startswith('Development Status')]

        if when > cutoff:
            problems.append(f'{name} {version}: uploaded {when:%Y-%m-%d}, younger than {MIN_AGE_DAYS} days')
        if any(f.get('yanked') for f in files):
            problems.append(f'{name} {version}: yanked')
        for vuln in rel.get('vulnerabilities') or []:
            if not vuln.get('withdrawn'):
                ids = ', '.join([vuln.get('id', '?')] + vuln.get('aliases', []))
                problems.append(f'{name} {version}: known vulnerability {ids}')
        if any('7 - Inactive' in c for c in status):
            problems.append(f'{name} {version}: marked inactive / unmaintained')

        if rehash:
            lines = [f'{name}=={version}'] + [f'    --hash=sha256:{h}' for h in sorted(served)]
            out = out.replace(raw, ' \\\n'.join(lines))
        elif not hashes:
            problems.append(f'{name} {version}: no --hash entries')
        elif hashes - served:
            problems.append(f'{name} {version}: hash not served by PyPI: {sorted(hashes - served)[0][:16]}…')

        # Newer releases that would pass the age / yank / vulnerability rules.
        project = pypi(name)
        newer = []
        for v, vfiles in project['releases'].items():
            if not vfiles or not stable(v) or vkey(v) <= vkey(version):
                continue
            if any(f.get('yanked') for f in vfiles) or uploaded(vfiles) > cutoff:
                continue
            newer.append(v)
        if newer:
            newest = max(newer, key=vkey)
            vulns = pypi(f'{name}/{newest}').get('vulnerabilities') or []
            if not any(not x.get('withdrawn') for x in vulns):
                notes.append(f'{name}: {version} pinned, {newest} is eligible')
        print(f'ok  {name:<18} {version:<10} uploaded {when:%Y-%m-%d}'
              + (f'  [{status[0].split("::")[-1].strip()}]' if status else ''))

    if rehash:
        REQ.write_text(out, encoding='utf-8')
        print(f'hashes rewritten in {REQ.name}')
    for n in notes:
        print('newer:', n)
    for p in problems:
        print('FAIL:', p, file=sys.stderr)
    print('dependency check', 'FAILED' if problems else 'passed')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
