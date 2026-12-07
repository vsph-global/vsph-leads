from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent

def main():
    with sync_playwright() as p:
        import os
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None, args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1440, 'height': 960})
        errors, external = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: external.append(r.url) if r.url.startswith(('http:', 'https:')) else None)
        page.set_content((ROOT/'index.html').read_text(encoding='utf-8'))
        def click(id): page.locator('#'+id).click()
        def text(id, value): expect(page.locator('#'+id)).to_contain_text(value)
        def shot(name): page.screenshot(path=str(ROOT/name), full_page=True)
        expect(page.locator('#overview')).to_be_visible(); shot('overview.png')
        click('navDiscover'); text('count','4 of 4'); shot('discover.png')
        page.locator('#query').fill('manufacturing'); page.locator('#query').press('Enter'); text('count','2 of 4')
        page.locator('#region').select_option('West'); text('count','1 of 4')
        page.locator('#company-d').focus(); page.keyboard.press('Enter'); text('detailBody','Blocked / not tested'); text('detailBody','Unknown')
        for tab, expected in [('Audit','Not tested'),('Evidence','E-04'),('Contacts','Unknown'),('History','Seed imported')]:
            click('tab-'+tab); text('detailBody',expected)
        click('back'); expect(page.locator('#company-d')).to_be_focused(); expect(page.locator('#query')).to_have_value('manufacturing')
        page.locator('#region').select_option('All'); page.locator('#sort').select_option('name'); expect(page.locator('.company').first).to_have_text('Aster Forge (fictional)')
        page.locator('#check-a').check(); page.locator('#check-d').check(); click('compare'); text('canvas','Unknown'); shot('compare.png'); click('back')
        click('company-a'); click('save'); text('cards','Saved'); click('tab-Evidence'); shot('evidence.png'); click('back')
        page.locator('#query').fill('no such record'); page.locator('#query').press('Enter'); text('cards','No matching businesses'); click('clear'); text('count','4 of 4')
        click('skill-0'); expect(page.locator('#plan')).to_be_visible(); page.locator('#skill').select_option('Contact research'); page.locator('#target').fill('North'); shot('plan.png'); page.keyboard.press('Escape'); expect(page.locator('#plan')).not_to_be_visible(); text('count','4 of 4')
        for scenario, expected in [('Partial','1 fixture output'),('Blocked','0 fixture outputs'),('Complete','No live findings')]:
            click('skill-2'); page.locator('#target').fill('North'); page.locator('#scenario').select_option(scenario); page.locator('#planForm button[type=submit]').click(); text('canvas','0 outputs so far'); click('advance'); text('canvas',expected); text('count','4 of 4')
        click('skill-1'); page.locator('#target').fill('Aster'); page.locator('#planForm button[type=submit]').click(); click('cancel'); text('canvas','cancelled')
        expect(page.locator('#assistant')).not_to_be_visible(); page.locator('#assistantEnabled').check(); click('explain'); text('answer','unknown'); click('closeAssistant'); expect(page.locator('#assistant')).not_to_be_visible()
        click('stored'); page.set_viewport_size({'width':390,'height':844}); click('company-a'); expect(page.locator('#results')).not_to_be_visible(); shot('mobile.png'); assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'); click('back'); expect(page.locator('#company-a')).to_be_focused(); expect(page.locator('#results')).to_be_visible(); assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
        assert not external, external
        print('PASS: overview, stored search, filters, sorting, keyboard/focus, all detail tabs, compare/save, empty, draft/cancel, partial/blocked/complete/cancelled playback, assistant off/on, 390px viewport, no page errors or external HTTP requests')
        browser.close()

if __name__ == '__main__': main()
