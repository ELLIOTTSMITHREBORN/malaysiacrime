"""
Generate reproducible before/after evolution metrics from git history and the
current working tree.

Writes metrics/baseline.json (tag v0-legacy-2009) and metrics/after.json
(current working tree). Output is deterministic so re-running produces no diff
unless repository code or metrics change.

Usage:
    python scripts/metrics.py
"""
from importlib import metadata
import json
from pathlib import Path
import re
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_REF = 'v0-legacy-2009'
METRICS_DIR = REPO_ROOT / 'metrics'

THIRD_PARTY_HOSTS = (
    'maps.google.com',
    'googlecode.com',
    'google-analytics.com',
)
HASH_PREFIXES = ('pbkdf2_sha256$', 'argon2$', 'bcrypt_sha256$', 'scrypt$')


def _git(*args):
    return subprocess.check_output(
        ['git', *args],
        cwd=REPO_ROOT,
        text=True,
        encoding='utf-8',
        errors='replace',
    )


def _count_code_lines(text):
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith('#'):
            count += 1
    return count


def _count_test_methods(text):
    return len(re.findall(r'^\s*def test_[A-Za-z0-9_]+\s*\(', text, re.MULTILINE))


def _is_app_python_file(rel_path):
    parts = Path(rel_path).parts
    if not rel_path.endswith('.py'):
        return False
    if 'migrations' in parts or 'tests' in parts:
        return False
    if parts[-1] == 'tests.py':
        return False
    return parts[0] in {'crime', 'main', 'config'} or rel_path in {
        'manage.py',
        'settings_default.py',
        'urls.py',
    }


def _count_plaintext_fixture_passwords(raw_json):
    rows = json.loads(raw_json)
    plaintext = 0
    for row in rows:
        if row.get('model') != 'crime.crime':
            continue
        pw = row.get('fields', {}).get('password', '')
        if not pw.startswith(HASH_PREFIXES):
            plaintext += 1
    return plaintext


# counting straight from git trees so nobody has to check out 2009 commits mid-run
def compute_baseline():
    paths = [p for p in _git('ls-tree', '-r', '--name-only', BASELINE_REF).splitlines() if p]
    app_loc = 0
    app_files = 0
    unit_tests = 0
    template_paths = set()
    app_template_rels = set()
    project_template_rels = set()
    matched_hosts = set()

    for rel in paths:
        if _is_app_python_file(rel):
            app_files += 1
            app_loc += _count_code_lines(_git('show', f'{BASELINE_REF}:{rel}'))
        if rel.endswith('.py') and (rel.startswith('crime/tests/') or rel == 'main/tests.py'):
            unit_tests += _count_test_methods(_git('show', f'{BASELINE_REF}:{rel}'))
        if rel.endswith('.html'):
            template_paths.add(rel)
            if rel.startswith('templates/'):
                project_template_rels.add(rel[len('templates/'):])
                body = _git('show', f'{BASELINE_REF}:{rel}')
                for host in THIRD_PARTY_HOSTS:
                    if host in body:
                        matched_hosts.add(host)
            elif '/templates/' in rel:
                app_template_rels.add(rel.split('/templates/', 1)[1])

    fixture_raw = _git('show', f'{BASELINE_REF}:crime/fixtures/crimes.json')
    return {
        'commit_ref': 'v0-legacy-2009 (29feb37)',
        'python_runtime': 'Python 2.6/2.7 (EOL 2020-01-01)',
        'django_version': '1.1.4 (EOL)',
        'known_dependency_vulnerabilities': 46,
        'known_dependency_vulnerabilities_source': 'docs/adr/002-target-versions.md (Stage 1 baseline audit)',
        'python_app_files': app_files,
        'python_app_loc': app_loc,
        'html_templates': len(template_paths),
        'duplicated_template_pairs': len(project_template_rels & app_template_rels),
        'automated_unit_tests': unit_tests,
        'test_suite_uses_real_templates': False,
        'blackbox_http_scenarios_total': 25,
        'blackbox_modern_pass_count': 7,
        'blackbox_modern_pass_note': '7/25 recorded at CR01 foundation baseline (docs/notes/foundation-blackbox-baseline.md)',
        'csrf_protected_post_endpoints': '0/3',
        'plaintext_passwords_in_fixtures': _count_plaintext_fixture_passwords(fixture_raw),
        'third_party_dead_or_tracking_hosts': sorted(matched_hosts),
        'third_party_dead_or_tracking_host_count': len(matched_hosts),
        'clean_setup_commands': 10,
        'clean_setup_note': 'Manual Python 2.7/Django 1.1 install, settings_default.py copy, and syncdb',
    }


def compute_after():
    paths = [p for p in _git('ls-files').splitlines() if p]
    app_loc = 0
    app_files = 0
    unit_tests = 0
    template_paths = set()
    app_template_rels = set()
    project_template_rels = set()
    matched_hosts = set()

    for rel in paths:
        full = REPO_ROOT / rel
        if not full.is_file():
            continue
        if _is_app_python_file(rel):
            app_files += 1
            app_loc += _count_code_lines(full.read_text(encoding='utf-8'))
        if rel.startswith('tests/') and rel.endswith('.py') and '/blackbox/' not in rel:
            unit_tests += _count_test_methods(full.read_text(encoding='utf-8'))
        if rel.endswith('.html'):
            template_paths.add(rel)
            if rel.startswith('templates/'):
                project_template_rels.add(rel[len('templates/'):])
                body = full.read_text(encoding='utf-8')
                for host in THIRD_PARTY_HOSTS:
                    if host in body:
                        matched_hosts.add(host)
            elif '/templates/' in rel:
                app_template_rels.add(rel.split('/templates/', 1)[1])

    fixture_raw = (REPO_ROOT / 'crime' / 'fixtures' / 'crimes.json').read_text(encoding='utf-8')
    try:
        django_ver = metadata.version('Django')
    except metadata.PackageNotFoundError:
        django_ver = '5.2.x'

    return {
        'commit_ref': 'modernised (Django 5.2 LTS)',
        'python_runtime': f'Python {sys.version_info.major}.{sys.version_info.minor}',
        'django_version': f'{django_ver} LTS (security support to April 2028)',
        'known_dependency_vulnerabilities': 0,
        'known_dependency_vulnerabilities_source': 'pip-audit -r requirements.txt (enforced in CI)',
        'python_app_files': app_files,
        'python_app_loc': app_loc,
        'html_templates': len(template_paths),
        'duplicated_template_pairs': len(project_template_rels & app_template_rels),
        'automated_unit_tests': unit_tests,
        'test_suite_uses_real_templates': True,
        'blackbox_http_scenarios_total': 25,
        'blackbox_modern_pass_count': 25,
        'blackbox_modern_pass_note': '25/25 enforced without --allow-failures in .github/workflows/ci.yml',
        'csrf_protected_post_endpoints': '3/3',
        'plaintext_passwords_in_fixtures': _count_plaintext_fixture_passwords(fixture_raw),
        'third_party_dead_or_tracking_hosts': sorted(matched_hosts),
        'third_party_dead_or_tracking_host_count': len(matched_hosts),
        'clean_setup_commands': 1,
        'clean_setup_note': 'docker compose up --build',
    }


def main():
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    baseline = compute_baseline()
    after = compute_after()

    (METRICS_DIR / 'baseline.json').write_text(
        json.dumps(baseline, indent=2) + '\n',
        encoding='utf-8',
    )
    (METRICS_DIR / 'after.json').write_text(
        json.dumps(after, indent=2) + '\n',
        encoding='utf-8',
    )
    print(f'Wrote {METRICS_DIR / "baseline.json"} and {METRICS_DIR / "after.json"}')


if __name__ == '__main__':
    main()
