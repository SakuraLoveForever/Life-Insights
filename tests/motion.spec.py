"""Real-browser motion regressions. Requires the existing Python Playwright package."""
import functools
import http.server
import json
import os
from pathlib import Path
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = Path(tempfile.gettempdir()) / "life-insights-neutral"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def height(page):
    return page.locator("#category-0").evaluate("el => el.getBoundingClientRect().height")


def focused(page):
    # Removing native semantics must break keyboard/ARIA, not merely change source text.
    button = page.locator("#title-category-0")
    assert button.evaluate("el => el.tagName") == "BUTTON", "Chapter heading must contain a native button"
    assert button.get_attribute("aria-controls") == "category-0"
    assert button.get_attribute("aria-expanded") == "false"
    button.focus()
    page.keyboard.press("Enter")
    page.wait_for_timeout(420)
    full = height(page)
    assert full > 100
    assert button.get_attribute("aria-expanded") == "true"
    page.keyboard.press("Space")
    page.wait_for_timeout(90)
    closing = height(page)
    assert 0 < closing < full, ("Collapse must have intermediate height", closing, full)
    page.keyboard.press("Enter")
    page.wait_for_timeout(70)
    assert closing < height(page) < full, "Reversal must continue from the displayed height"
    page.keyboard.press("Space")
    page.wait_for_timeout(420)
    assert height(page) == 0
    assert page.locator("#category-0").evaluate("el => el.hidden && el.inert")
    assert button.get_attribute("aria-expanded") == "false"
    assert button.evaluate("el => el === document.activeElement"), "Toggling must retain heading focus"
    page.keyboard.press("Enter")
    page.wait_for_timeout(90)
    assert 0 < height(page) < full, "Expand must have intermediate height"
    page.wait_for_timeout(420)
    assert abs(height(page) - full) < 2
    return {"expanded_height_px": full, "collapse_height_at_90ms_px": closing}



def bulk_and_navigation(page):
    # Missing a shared setter would leave ARIA, inert or geometry stale for bulk/TOC callers.
    page.locator("#collapse-all").click()
    page.wait_for_timeout(50)
    page.locator("#expand-all").click()
    page.wait_for_timeout(70)
    page.locator("#collapse-all").click()
    page.wait_for_timeout(430)
    assert page.locator('.category-title[aria-expanded="false"]').count() == 4
    assert page.locator('.quotes-container[hidden][inert]').count() == 4
    page.locator("#expand-all").click()
    page.wait_for_timeout(430)
    assert page.locator('.category-title[aria-expanded="true"]').count() == 4
    assert page.locator('.quotes-container[hidden], .quotes-container[inert]').count() == 0
    # Navigate while preceding chapters change height; the requested heading must still land correctly.
    page.locator("#collapse-all").click()
    page.wait_for_timeout(70)
    page.locator('#toc-list a[href="#category-2"]').click()
    page.wait_for_timeout(1300)
    top = page.locator("#section-category-2").bounding_box()["y"]
    assert 15 <= top <= 40, ("TOC heading position", top)
    assert page.locator("#title-category-2").get_attribute("aria-expanded") == "true"
    assert page.locator("#title-category-2").evaluate("el => el === document.activeElement")
    active = page.locator('#toc-list a[aria-current="location"]')
    assert active.get_attribute("href") == "#category-2"
    assert float(page.locator('#toc-list').evaluate("el => el.style.getPropertyValue('--active-height').replace('px', '')")) > 0
    page.locator("#jump-bottom").click()
    page.wait_for_timeout(1300)
    assert page.evaluate("Math.abs(scrollY + innerHeight - document.documentElement.scrollHeight) < 3")
    page.locator("#jump-top").click()
    page.wait_for_timeout(1300)
    assert page.evaluate("scrollY") == 0


def reduced_motion(page):
    # A CSS-only preference change must not leave JS animation or explicit smooth scroll running.
    page.locator("#collapse-all").click()
    page.wait_for_timeout(430)
    page.locator("#title-category-0").click()
    page.wait_for_timeout(60)
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_timeout(70)
    assert height(page) > 100
    assert page.locator("#category-0").evaluate("el => el.getAnimations().length") == 0
    page.locator("#title-category-0").click()
    assert height(page) == 0
    assert page.locator("#category-0").evaluate("el => el.hidden && el.inert")
    page.locator("#expand-all").click()
    assert page.locator('.category-title[aria-expanded="true"]').count() == 4
    # Spy only on browser scroll boundary; production navigation and geometry still execute.
    page.evaluate("""() => {
      window.scrollCalls = [];
      const scroll = Element.prototype.scrollIntoView;
      Element.prototype.scrollIntoView = function(options) { scrollCalls.push(options.behavior); return scroll.call(this, options); };
      const scrollWindow = window.scrollTo;
      window.scrollTo = function(options) { scrollCalls.push(options.behavior); return scrollWindow.call(this, options); };
    }""")
    page.locator('#toc-list a[href="#category-1"]').click()
    page.wait_for_timeout(60)
    assert 15 <= page.locator("#section-category-1").bounding_box()["y"] <= 40
    page.locator("#jump-bottom").click()
    page.locator("#jump-top").click()
    assert page.evaluate("scrollCalls.length >= 3 && scrollCalls.every(value => value === 'instant' || value === 'auto')")
    assert page.evaluate("getComputedStyle(document.documentElement).scrollBehavior") == "auto"
    assert page.evaluate("document.getAnimations().filter(a => a.playState === 'running').length") == 0
    page.emulate_media(reduced_motion="no-preference")
    state = page.locator("#title-category-0").get_attribute("aria-expanded")
    page.locator("#title-category-0").click()
    page.wait_for_timeout(70)
    assert height(page) > 0, ("Motion must resume when preference is restored", state, page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches"), page.locator("#category-0").evaluate("el => ({height: el.getBoundingClientRect().height, hidden: el.hidden, expanded: el.className, animations: el.getAnimations().map(a => ({state: a.playState, time: a.currentTime}))})"))
    page.wait_for_timeout(430)



def feedback(page):
    # A stronger hover selector must not suppress the bulk buttons' pressed state.
    button = page.locator('#expand-all')
    button.hover()
    page.mouse.down()
    page.wait_for_timeout(180)
    transform = button.evaluate('el => getComputedStyle(el).transform')
    page.mouse.up()
    assert transform != 'none', 'Bulk buttons must retain press feedback while hovered'
    page.keyboard.press('Tab')  # Focus-visible follows input modality, not programmatic focus alone.
    page.locator('#title-category-0').focus()
    assert page.locator('#title-category-0').evaluate("el => getComputedStyle(el).outlineStyle") == 'solid', 'Keyboard focus must have a visible outline'
    page.wait_for_timeout(430)



def neutral_theme(page, requests):
    # Actual UI, metadata, resource requests and wide geometry must all lose the character theme.
    assert page.title() == '卷里山河，心头月色 · 阅读与长夜随记', 'Page metadata must be neutral'
    assert page.locator('meta[name="description"]').get_attribute('content') == '卷里山河，心头月色 —— 阅读、观影、游戏与生活随记。'
    assert page.locator('.brand-sub').inner_text() == '阅读与长夜随记'
    assert page.locator('.hero-quote').inner_text() == '人生如卷，山河万里；心有所感，月色长明。'
    assert page.locator('.topbar img, .hero img, .rem-mascot, #mascot-bubble').count() == 0, 'Character artwork and assistant must be removed, not hidden'
    assert not [url for url in requests if 'rem-avatar' in url or 'rem-portrait' in url], 'Historical character assets must not be requested'
    assert page.locator('svg.brand-mark').count() == 1
    favicon = page.request.get(page.locator('link[rel="icon"]').evaluate('el => el.href'))
    assert favicon.ok
    assert '月色阅读' in favicon.text() and '雷姆' not in favicon.text(), 'Favicon must use the neutral mark'
    page.set_viewport_size({'width': 1920, 'height': 1000})
    page.wait_for_timeout(100)
    for selector in ['.topbar', '.container']:
        rect = page.locator(selector).bounding_box()
        assert rect['width'] <= 1040, 'Wide screens must preserve readable line width'
        assert abs(rect['x'] + rect['width'] / 2 - 960) <= 1, 'No portrait-specific blank column or left-shifted reading layout'
    page.set_viewport_size({'width': 1440, 'height': 1000})


def refresh_and_focus(page):
    # The actual periodic fetch path, not a test-only render entry point, receives changed Markdown.
    fixture = "## 链接章节\n- [测试链接](#fixture)\n\n## 第二章节\n- 更新内容\n"
    page.locator("#collapse-all").click()
    page.wait_for_timeout(430)
    page.locator("#title-category-0").click()
    page.wait_for_timeout(430)
    page.wait_for_timeout(2100)  # Let the existing 2s polling loop establish its first baseline.
    page.route("**/*.md?*", lambda route: route.fulfill(status=200, body=fixture, content_type="text/plain; charset=utf-8"))
    page.wait_for_function("document.querySelector('.quote-content a')?.textContent === '测试链接'", timeout=7000)
    assert page.locator('.category-section').count() == 2
    assert page.locator('#title-category-0').get_attribute('aria-expanded') == 'true'
    assert page.locator('#title-category-1').get_attribute('aria-expanded') == 'false'
    page.locator('.quote-content a').focus()
    page.keyboard.press('Tab')
    assert page.locator('#title-category-1').evaluate('el => el === document.activeElement')
    page.locator('#title-category-0').click()
    page.wait_for_timeout(430)
    page.locator('#title-category-0').focus()
    page.keyboard.press('Tab')
    assert page.locator('#title-category-1').evaluate('el => el === document.activeElement'), 'Collapsed links must leave keyboard order'
    page.locator('#title-category-0').click()
    page.wait_for_timeout(430)
    assert page.locator('#title-category-0').get_attribute('aria-expanded') == 'true', 'Refresh must not duplicate click handlers'
    page.locator('.quote-content a').focus()
    page.evaluate("document.querySelector('#collapse-all').click()")
    assert page.locator('#title-category-0').evaluate('el => el === document.activeElement'), 'Collapsing focused content must return focus to its heading'
    page.unroute("**/*.md?*")



def hot_empty_recovery(page):
    # An error replacing live chapter DOM must also retire its navigation and pending motion.
    errors, pending = [], []
    on_error = lambda error: errors.append(str(error))
    page.on('pageerror', on_error)
    page.goto(page.url)
    page.wait_for_selector('.category-title')
    page.wait_for_timeout(2700)  # Establish the existing polling baseline before changing the response.
    page.locator('#title-category-0').click()
    page.wait_for_timeout(430)
    requests = 0

    def empty_refresh(route):
        nonlocal requests
        requests += 1
        if requests == 1:
            route.fulfill(status=200, body='')  # Periodic check discovers the changed text.
        else:
            pending.append(route)  # Hold the subsequent actual render fetch during TOC motion.

    page.route('**/*.md?*', empty_refresh)
    try:
        deadline = time.monotonic() + 7
        while not pending and time.monotonic() < deadline:
            page.wait_for_timeout(50)
        assert pending, 'Hot refresh must reach the actual load/render fetch'
        page.locator('#toc-list a[href="#category-1"]').click()
        pending.pop(0).fulfill(status=200, body='')
        page.wait_for_selector('.error')
        assert '内容为空或格式无法识别' in page.locator('.error').inner_text()
        page.wait_for_timeout(430)  # Let the pre-error TOC continuation settle before another action invalidates it.
        page.locator('#expand-all').click()
        page.locator('#collapse-all').click()
        # On a broken candidate this exercises the still-visible stale TOC links too.
        for link in page.locator('#toc-list a').all():
            link.click()
        page.locator('#jump-bottom').click()
        page.locator('#jump-top').click()
        page.wait_for_timeout(450)
        assert not errors, ('Controls or pending TOC threw after hot empty refresh', errors)
        assert page.locator('.category-section, .quote-item, #toc-list a').count() == 0, 'Error must not leave misleading chapters or navigation'
        assert page.locator('#stats').inner_text() == '', 'Error must not retain stale content counts'
        assert page.locator('.error').is_visible()
    finally:
        page.unroute('**/*.md?*')
        for route in pending:
            route.fulfill(status=200, body='')
        page.remove_listener('pageerror', on_error)
    page.wait_for_selector('.category-title', timeout=7000)
    assert page.locator('.category-section').count() == 4
    assert page.locator('.quote-item').count() == 49
    assert page.locator('.error').count() == 0
    assert page.locator('#toc-list a').count() == 4
    assert page.locator('#title-category-0').get_attribute('aria-expanded') == 'true', 'Retain pre-error expanded state despite empty-state bulk actions'
    assert page.locator('#title-category-1').get_attribute('aria-expanded') == 'true', 'Retain the last requested TOC expansion across the error'
    page.locator('#collapse-all').click()
    page.wait_for_timeout(430)
    assert page.locator('.quotes-container[hidden][inert]').count() == 4
    page.locator('#toc-list a[href="#category-2"]').click()
    page.wait_for_timeout(1300)
    assert page.locator('#title-category-2').get_attribute('aria-expanded') == 'true'
    assert page.locator('#title-category-2').evaluate('el => el === document.activeElement')
    assert 15 <= page.locator('#section-category-2').bounding_box()['y'] <= 40


def responsive(page, width):
    page.set_viewport_size({"width": width, "height": 1000 if width > 640 else 844})
    page.goto(page.url)
    page.wait_for_selector('.category-title')
    page.wait_for_timeout(750)
    page.locator('#expand-all').click()
    page.wait_for_timeout(500)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Horizontal overflow'
    for selector in ['#expand-all', '#collapse-all', '#title-category-0', '#jump-top', '#jump-bottom']:
        rect = page.locator(selector).bounding_box()
        assert rect['x'] >= 0 and rect['x'] + rect['width'] <= width
    assert page.locator('.quote-content').first.evaluate('el => getComputedStyle(el).fontSize') == '14.5px'
    # Screenshot top and a representative reading card, with actual animations settled.
    page.screenshot(path=str(ARTIFACTS / f'after-{width}.png'))
    page.locator('#section-category-0').scroll_into_view_if_needed()
    page.wait_for_timeout(650)
    page.screenshot(path=str(ARTIFACTS / f'reading-{width}.png'))


def measure(page):
    page.emulate_media(reduced_motion='no-preference')
    return page.evaluate("""async () => {
      const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
      document.querySelector('#collapse-all').click(); await wait(430);
      const samples = [];
      for (let i = 0; i < 3; i++) {
        const element = document.querySelector('#category-0');
        let start = performance.now(); document.querySelector('#title-category-0').click();
        await Promise.all(element.getAnimations().map(a => a.finished));
        const open = performance.now() - start;
        start = performance.now(); document.querySelector('#title-category-0').click();
        await Promise.all(element.getAnimations().map(a => a.finished));
        samples.push({open_ms: open, close_ms: performance.now() - start});
      }
      let start = performance.now(); document.querySelector('#expand-all').click();
      await Promise.all([...document.querySelectorAll('.quotes-container')].flatMap(el => el.getAnimations()).map(a => a.finished));
      const bulk = performance.now() - start;
      const frames = []; let previous = null;
      await new Promise(resolve => {
        function sample(now) { if (previous !== null) frames.push(now - previous); previous = now; if (frames.length < 30) requestAnimationFrame(sample); else resolve(); }
        document.querySelector('#jump-bottom').click(); requestAnimationFrame(sample);
      });
      return {accordion_samples: samples, bulk_expand_ms: bulk, scroll_frame_intervals_ms: frames};
    }""")


def main():
    ARTIFACTS.mkdir(exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    results, failures = {}, []
    try:
        with sync_playwright() as p:
            options = {"headless": True}
            if os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"):
                options["executable_path"] = os.environ["PLAYWRIGHT_CHROMIUM_EXECUTABLE"]
            browser = p.chromium.launch(**options)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            context.route("https://fonts.googleapis.com/**", lambda route: route.abort())
            errors = []
            requests = []
            context.on("request", lambda request: requests.append(request.url))
            context.on("page", lambda page: page.on("pageerror", lambda error: errors.append(str(error))))
            page = context.new_page()
            url = f"http://127.0.0.1:{server.server_port}/index.html"

            def load():
                page.goto(url)
                page.wait_for_selector(".category-title")
                page.wait_for_timeout(700)

            def run(name, check):
                try:
                    value = check()
                    results[name] = value if value is not None else "PASS"
                    print(f"PASS {name}", flush=True)
                except Exception as error:
                    failures.append(f"{name}: {type(error).__name__}: {error}")
                    print(f"FAIL {failures[-1]}", flush=True)
                    page.screenshot(path=str(ARTIFACTS / f'failed-{name}.png'))

            load()
            assert page.locator(".category-section").count() == 4
            assert page.locator(".quote-item").count() == 49
            run('focused', lambda: focused(page))
            run('bulk-and-navigation', lambda: bulk_and_navigation(page))
            run('feedback', lambda: feedback(page))
            load()
            run('neutral-theme', lambda: neutral_theme(page, requests))
            run('runtime-reduced-motion', lambda: reduced_motion(page))
            page.emulate_media(reduced_motion='reduce')
            load()
            run('startup-reduced-motion', lambda: reduced_motion(page))
            page.emulate_media(reduced_motion='no-preference')
            load()
            run('refresh-and-focus', lambda: refresh_and_focus(page))
            load()
            run('hot-empty-recovery', lambda: hot_empty_recovery(page))
            for width in [1440, 1920, 390]:
                run(f'responsive-{width}', lambda width=width: responsive(page, width))
            page.set_viewport_size({"width": 1440, "height": 1000})
            load()
            run('measurements', lambda: measure(page))

            def load_states():
                for response, wanted in [(503, 'HTTP 503'), (200, '内容为空或格式无法识别')]:
                    page.route('**/*.md?*', lambda route: route.fulfill(status=response, body=''))
                    page.goto(url)
                    page.wait_for_selector('.error')
                    assert wanted in page.locator('.error').inner_text()
                    assert page.locator('.quote-item').count() == 0, 'HTTP errors must not display a stale snapshot'
                    page.unroute('**/*.md?*')
                page.goto((ROOT / 'index.html').as_uri())
                page.wait_for_selector('.category-title')
                assert page.locator('.quote-item').count() == 91, "Preserve the older embedded snapshot (91 paragraphs)"
                assert page.locator('.category-section').count() == 3
                assert page.locator('#file-note').is_visible()
                page.locator('#md-file').set_input_files({"name": "fixture.md", "mimeType": "text/markdown", "buffer": '## 手选内容\n- 手动加载成功'.encode()})
                page.wait_for_function("document.querySelector('.quote-content')?.textContent.includes('手动加载成功')")
                assert page.locator('.category-title').count() == 1
            run('error-empty-offline-picker', load_states)

            def loading_and_picker_keyboard():
                pending = []
                page.route('**/*.md?*', lambda route: pending.append(route))
                page.goto(url)
                page.wait_for_timeout(100)
                assert page.get_by_role('status').is_visible(), 'Pending Markdown must have visible loading feedback'
                assert page.locator('.quote-item').count() == 0
                page.locator('#expand-all').click()
                page.locator('#collapse-all').click()
                pending.pop(0).fulfill(status=200, body='## 已加载\\n- 加载完成'.replace('\\n', '\n'))
                page.wait_for_selector('.category-title')
                assert not page.get_by_role('status').count()
                page.unroute('**/*.md?*')
                page.goto((ROOT / 'index.html').as_uri())
                page.wait_for_selector('.category-title')
                picker = page.locator('.file-note-pick')
                assert picker.evaluate('el => el.tagName') == 'BUTTON', 'Offline file picker must support the keyboard'
                picker.focus()
                with page.expect_file_chooser() as chooser:
                    page.keyboard.press('Enter')
                chooser.value.set_files({"name": "keyboard.md", "mimeType": "text/markdown", "buffer": '## 键盘内容\n- 键盘加载成功'.encode()})
                page.wait_for_function("document.querySelector('.quote-content')?.textContent.includes('键盘加载成功')")
            run('loading-and-picker-keyboard', loading_and_picker_keyboard)

            def touch():
                mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
                mobile.route('https://fonts.googleapis.com/**', lambda route: route.abort())
                touch_page = mobile.new_page()
                touch_page.on('pageerror', lambda error: errors.append(str(error)))
                touch_page.goto(url)
                touch_page.wait_for_selector('.category-title')
                touch_page.locator('#title-category-0').tap()
                touch_page.wait_for_timeout(450)
                assert touch_page.locator('#title-category-0').get_attribute('aria-expanded') == 'true'
                assert touch_page.locator('.quote-item').first.evaluate('el => getComputedStyle(el).transform') == 'none', 'Touch must not stick in hover lift'
                assert touch_page.evaluate('document.documentElement.scrollWidth === innerWidth')
                mobile.close()
            run('touch', touch)
            assert not errors, errors
            results['page_errors'] = errors
            results['failures'] = failures
            (ARTIFACTS / 'test-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
            print(json.dumps(results, ensure_ascii=False, indent=2))
            browser.close()
            assert not failures, '\n'.join(failures)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
