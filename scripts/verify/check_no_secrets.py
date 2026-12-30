"""
Check tracked source, template, and config files for leftover legacy secrets or trackers.

Exits 0 if clean, 1 if any forbidden pattern or untracked-intended file is found.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

FORBIDDEN_FILES = {'.env', 'settings.py'}
FORBIDDEN_PATTERNS = {
    'ABQIAAAA': 'legacy Google Maps v2 API key',
    '----i-am-not-telling-you---': 'legacy Django placeholder SECRET_KEY',
    'google-analytics.com/ga.js': 'legacy Google Analytics ga.js tracker',
    'UA-1450651-8': 'legacy Google Analytics tracking ID',
}
SKIP_PREFIXES = ('docs/', 'tests/', 'scripts/verify/', 'static/vendor/')
SCAN_EXTENSIONS = {'.py', '.html', '.js', '.css', '.yml', '.yaml', '.txt', '.example', '.md'}


def tracked_files() -> list[str]:
    out = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True, encoding='utf-8')
    return [line.strip() for line in out.splitlines() if line.strip()]


def main() -> int:
    issues: list[str] = []
    for rel in tracked_files():
        if rel in FORBIDDEN_FILES:
            issues.append(f'Forbidden tracked file: {rel}')
            continue
        if rel.startswith(SKIP_PREFIXES):
            continue
        path = ROOT / rel
        if path.suffix.lower() not in SCAN_EXTENSIONS or not path.is_file():
            continue
        # not pulling in gitleaks binary just to grep four known 2009 fossils in a 20 file repo
        try:
            content = path.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            continue
        for token, label in FORBIDDEN_PATTERNS.items():
            if token in content:
                issues.append(f'{rel}: found {label} ({token})')

    if issues:
        for item in issues:
            print(f'[FAIL] {item}', file=sys.stderr)
        return 1

    print('Secret and legacy-tracker hygiene check passed (0 issues).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
