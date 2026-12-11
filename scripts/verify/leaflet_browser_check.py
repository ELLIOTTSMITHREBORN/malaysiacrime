"""
CR04 browser check: Leaflet map picking and the F03c payload, in a real browser.

Needs a running server and Playwright with Chromium:
    pip install playwright && python -m playwright install chromium
    python scripts/verify/leaflet_browser_check.py --base-url http://127.0.0.1:8000

Checks
  C1  create: submitting without clicking the map shows the map error
  C2  create: clicking the map fills id_lat/id_lng/id_zoom and the report is saved (302 -> show page)
  C3  update: the marker starts at the stored point; a click moves it and the update is saved
  C4  home: a report whose headline/location carry \\x3cimg src=x onerror=alert(1)\\x3e is
      created; every marker popup on the home page is opened; no dialog fires
  C5  control: the same headline pushed through a 2009-style HTML string popup DOES fire,
      so C4 is testing a live payload
Exit code 0 only if all checks pass.
"""
import argparse
import re
import sys

from playwright.sync_api import sync_playwright

PAYLOAD = r'\x3cimg src=x onerror=alert(1)\x3e'


def fill_report(page, headline, location):
    page.fill('#id_headline', headline)
    page.fill('#id_date', '21 Mar 2009')
    page.fill('#id_location', location)
    page.fill('#id_details', 'Browser check report.')
    page.fill('#id_author', 'Browser check')
    page.fill('#id_password', 'secret1')
    page.fill('#id_password2', 'secret1')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--screenshots', help='folder for screenshots (optional)')
    args = parser.parse_args()
    base = args.base_url.rstrip('/')
    results = []

    def record(name, ok, detail):
        results.append((name, ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 1200, 'height': 1000})
        dialogs, errors = [], []
        page.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
        page.on('pageerror', lambda e: errors.append(str(e)))

        # C1: no click on the map -> server-side map error
        page.goto(f'{base}/crime/create/')
        fill_report(page, 'Browser check: no map click', 'Nowhere')
        page.click('input[type=submit]')
        page.wait_for_load_state()
        shown = page.locator('text=Please mark the location of the crime on the map.').count() == 1
        record('C1 create without map click shows map error', shown and '/crime/create/' in page.url,
               f'url={page.url} error_shown={shown}')

        # C2: click the map -> hidden fields filled -> saved
        page.goto(f'{base}/crime/create/')
        page.wait_for_selector('#map_create.leaflet-container')
        before = page.input_value('#id_lat')
        page.locator('#map_create').click(position={'x': 335, 'y': 175})
        lat, lng, zoom = (page.input_value(s) for s in ('#id_lat', '#id_lng', '#id_zoom'))
        fill_report(page, 'Browser check: map click', 'Map click location')
        if args.screenshots:
            page.screenshot(path=f'{args.screenshots}/c2-create-click.png')
        page.click('input[type=submit]')
        page.wait_for_load_state()
        saved = re.search(r'/crime/show/(\d+)/$', page.url)
        filled = before == '' and lat and lng and zoom == '9'
        record('C2 map click fills fields and submits', bool(saved and filled),
               f'before={before!r} lat={lat} lng={lng} zoom={zoom} -> {page.url}')

        # C3: update page starts at the stored point; click moves it; saved
        if saved:
            pk = saved.group(1)
            page.goto(f'{base}/crime/update/{pk}/')
            page.wait_for_selector('#map_update .leaflet-marker-icon')
            start = (page.input_value('#id_lat'), page.input_value('#id_lng'))
            page.locator('#map_update').click(position={'x': 200, 'y': 100})
            moved = (page.input_value('#id_lat'), page.input_value('#id_lng'))
            page.fill('#id_password', 'secret1')
            page.click('input[type=submit]')
            page.wait_for_load_state()
            ok = start == (lat, lng) and moved != start and page.url.endswith(f'/crime/show/{pk}/')
            record('C3 update keeps stored point, click moves it', ok, f'start={start} moved={moved} -> {page.url}')
        else:
            record('C3 update keeps stored point, click moves it', False, 'skipped: C2 did not save')

        # C4: payload report, then open every popup on the home page
        page.goto(f'{base}/crime/create/')
        page.wait_for_selector('#map_create.leaflet-container')
        page.locator('#map_create').click(position={'x': 100, 'y': 300})
        fill_report(page, f'Robbery {PAYLOAD}', f'Jalan {PAYLOAD}')
        page.click('input[type=submit]')
        page.wait_for_load_state()
        created = '/crime/show/' in page.url
        dialogs.clear()
        page.goto(f'{base}/')
        page.wait_for_selector('#map_index .leaflet-marker-icon')
        icons = page.locator('#map_index .leaflet-marker-icon')
        n = icons.count()
        found_text = False
        for i in range(n):
            icons.nth(i).evaluate('el => el.click()')
            page.wait_for_timeout(150)
            popup = page.locator('.leaflet-popup-content')
            if any(PAYLOAD in t for t in popup.all_inner_texts()):
                found_text = True
                if args.screenshots:
                    page.screenshot(path=f'{args.screenshots}/c4-home-popup.png')
        page.wait_for_timeout(1000)
        injected_imgs = page.locator('.leaflet-popup-content img').count()
        ok = created and found_text and not dialogs and injected_imgs == 0
        record('C4 payload popup is inert text', ok,
               f'created={created} markers={n} payload_text_seen={found_text} dialogs={dialogs} imgs={injected_imgs}')

        # C5: control - the 2009 approach (template text inside a JS string -> HTML popup)
        dialogs.clear()
        page.evaluate('''() => {
            const div = document.createElement('div');
            div.style.cssText = 'width:300px;height:200px';
            document.body.appendChild(div);
            const m = L.map(div).setView([3, 102], 7);
            L.marker([3, 102]).addTo(m).bindPopup("<a href='#'>Robbery %s</a>").openPopup();
        }''' % PAYLOAD)
        page.wait_for_timeout(1500)
        record('C5 control: 2009-style HTML string popup fires', bool(dialogs), f'dialogs={dialogs}')

        record('C6 no JavaScript errors', not errors, f'errors={errors}')
        browser.close()

    failed = [name for name, ok, _ in results if not ok]
    print(f'{len(results) - len(failed)}/{len(results)} passed')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
