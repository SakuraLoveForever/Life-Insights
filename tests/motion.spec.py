"""Real-browser motion regressions. Requires the existing Python Playwright package."""
import functools
import http.server
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import traceback

from playwright.sync_api import expect, sync_playwright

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
    page.route("**/*.md?*", lambda route: route.fulfill(status=200, body=fixture, content_type="text/plain; charset=utf-8"))
    try:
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
    finally:
        page.unroute("**/*.md?*")



def hot_empty_recovery(page):
    # An error replacing live chapter DOM must also retire its navigation and pending motion.
    errors, pending = [], []
    on_error = lambda error: errors.append(str(error))
    page.on('pageerror', on_error)
    page.goto(page.url)
    page.wait_for_selector('.category-title')
    page.locator('#title-category-0').click()
    page.wait_for_timeout(430)
    def empty_refresh(route):
        pending.append(route)  # One fetch must both discover and render the changed text.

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
        for selector in ['#expand-all', '#collapse-all', '#search-open']:
            expect(page.locator(selector)).to_be_disabled()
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
    page.goto(page.url.split('#', 1)[0])  # Measure the landing view, not a chapter permalink.
    page.wait_for_selector('.category-title')
    page.wait_for_timeout(750)
    if width <= 700:
        assert not page.locator('#toc-details').evaluate('el => el.open')
        art = page.locator('.chapter-art').first.bounding_box()
        assert art and art['y'] >= 0 and art['y'] + art['height'] <= 844, 'First illustrated chapter must be visible without scrolling'
    page.locator('#expand-all').click()
    page.wait_for_timeout(500)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Horizontal overflow'
    for selector in ['#expand-all', '#collapse-all', '#title-category-0', '#jump-top', '#jump-bottom']:
        rect = page.locator(selector).bounding_box()
        assert rect['x'] >= 0 and rect['x'] + rect['width'] <= width
    assert page.locator('.quote-content').first.evaluate('el => getComputedStyle(el).fontSize') == '16px'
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


def visible_match(page, text):
    # Validate the actual text range, not a paragraph's top (long notes can span screens).
    page.wait_for_function("""text => {
      for (const article of document.querySelectorAll('.quote-content')) {
        const walker = document.createTreeWalker(article, NodeFilter.SHOW_TEXT);
        let node;
        while ((node = walker.nextNode())) {
          const start = node.textContent.indexOf(text);
          if (start < 0) continue;
          const range = document.createRange();
          range.setStart(node, start); range.setEnd(node, start + text.length);
          if ([...range.getClientRects()].some(rect => rect.width > 0 && rect.height > 0 && rect.top >= 0 && rect.bottom <= innerHeight && rect.left >= 0 && rect.right <= innerWidth)) return true;
        }
      }
      return false;
    }""", arg=text, timeout=6000)


def search_and_navigation(page):
    """Exercise the native dialog using real keyboard and document navigation."""
    page.locator('#search-open').focus()
    page.keyboard.press('Control+k')
    expect(page.locator('#search-dialog')).to_be_visible()
    expect(page.locator('#search-input')).to_be_focused()
    page.locator('#search-input').fill('暮色寻音')
    expect(page.locator('.search-result').first).to_be_visible()
    assert '暮色寻音' in page.locator('#search-results').inner_text()
    page.keyboard.press('Escape')
    expect(page.locator('#search-dialog')).not_to_be_visible()
    expect(page.locator('#search-open')).to_be_focused()
    page.locator('#search-open').click()
    page.locator('#search-input').fill('十万零三百二十张')
    expect(page.locator('.search-result').first).to_be_visible()
    assert page.locator('#search-results mark').count() > 0, 'Search snippets must visibly mark the literal match'
    page.keyboard.press('Enter')
    expect(page.locator('#search-dialog')).not_to_be_visible()
    expect(page.locator('#title-category-1')).to_have_attribute('aria-expanded', 'true')
    visible_match(page, '十万零三百二十张')
    assert page.evaluate("document.querySelector('#category-1').contains(document.activeElement) || document.activeElement.id === 'title-category-1'"), 'A selected result must move keyboard focus into its chapter'
    page.locator('#search-open').click()
    page.locator('#search-input').fill('满脸惶急')
    expect(page.locator('.search-result').first).to_be_visible()
    page.keyboard.press('Enter')
    expect(page.locator('#search-dialog')).not_to_be_visible()
    visible_match(page, '满脸惶急')
    page.locator('#search-open').click()
    page.locator('#search-input').fill('没有这条随记xyz987')
    expect(page.locator('.search-result')).to_have_count(0)
    assert page.locator('#search-summary').inner_text().strip(), 'No results must have explicit feedback'
    page.locator('#search-input').fill('暮色寻音')
    page.locator('.search-result').first.click()
    expect(page.locator('#title-category-3')).to_have_attribute('aria-expanded', 'true')
    expect(page.locator('#search-dialog')).not_to_be_visible()


def font_preferences(page, url):
    for size in ['18', '20', '16']:
        control = page.locator(f'[data-size="{size}"]')
        control.click()
        expect(control).to_have_attribute('aria-pressed', 'true')
        assert page.locator('[data-size][aria-pressed="true"]').count() == 1
        assert page.locator('.quote-content').first.evaluate('el => getComputedStyle(el).fontSize') == f'{size}px'
        page.goto(url)
        page.wait_for_selector('.category-title')
        expect(page.locator(f'[data-size="{size}"]')).to_have_attribute('aria-pressed', 'true')
        assert page.locator('.quote-content').first.evaluate('el => getComputedStyle(el).fontSize') == f'{size}px'


def denied_storage(browser, url, errors):
    context = browser.new_context(viewport={'width': 1440, 'height': 1000})
    context.add_init_script("Storage.prototype.setItem = function() { throw new DOMException('Storage disabled', 'SecurityError'); }; Storage.prototype.getItem = function() { throw new DOMException('Storage disabled', 'SecurityError'); };")
    page = context.new_page()
    page.on('pageerror', lambda error: errors.append(str(error)))
    try:
        page.goto(url)
        page.wait_for_selector('.category-title')
        page.locator('[data-size="20"]').click()
        expect(page.locator('[data-size="20"]')).to_have_attribute('aria-pressed', 'true')
        assert page.locator('.quote-content').first.evaluate('el => getComputedStyle(el).fontSize') == '20px'
        page.locator('#expand-all').click()
        expect(page.locator('#title-category-0')).to_have_attribute('aria-expanded', 'true')
    finally:
        context.close()


def first_refresh_and_search(page, url):
    # The first periodic response is changed immediately after initial load, not after a warmup.
    first = '## 初始章节\n- 初始唯一段落\n'
    changed = '## 更新章节\n- 新的唯一段落\n'
    responses = []
    pending = []

    def route_md(route):
        responses.append(time.monotonic())
        if len(responses) == 1:
            route.fulfill(status=200, body=first, content_type='text/plain; charset=utf-8')
        else:
            pending.append(route)

    page.route('**/*.md?*', route_md)
    try:
        page.goto(url)
        page.wait_for_selector('.category-title')
        page.locator('#search-open').click()
        page.locator('#search-input').fill('初始唯一段落')
        expect(page.locator('.search-result')).to_have_count(1)
        deadline = time.monotonic() + 6.5
        while not pending and time.monotonic() < deadline:
            page.wait_for_timeout(25)
        assert pending, 'First local refresh must request Markdown without requiring a warmup response'
        pending.pop(0).fulfill(status=200, body=changed, content_type='text/plain; charset=utf-8')
        page.wait_for_function("document.querySelector('.quote-content')?.textContent.includes('新的唯一段落')", timeout=6500)
        assert len(responses) == 2, ('First refresh must reuse one response, not miss a change or double-fetch', len(responses))
        if page.locator('#search-dialog').is_visible():
            expect(page.locator('.search-result')).to_have_count(0)
            page.keyboard.press('Escape')
        page.locator('#search-open').click()
        page.locator('#search-input').fill('新的唯一段落')
        expect(page.locator('.search-result')).to_have_count(1)
        page.keyboard.press('Escape')
    finally:
        while pending:
            pending.pop(0).fulfill(status=200, body=changed, content_type='text/plain; charset=utf-8')
        page.unroute('**/*.md?*')
        if page.locator('#search-dialog').is_visible():
            page.locator('#search-close').click()


def markdown_and_sanitization(page, url):
    fixture = '''## 新的内容
- **加粗原文** 与 [安全链接](https://example.com/)
> [!note]
> 引用内容
- <img src=x onerror="window.injected=true"><script>window.injected=true</script><style>body{display:none}</style><a href="javascript:window.injected=true">危险链接</a><span style="position:fixed" id="search-open">内联文字</span>
'''
    page.route('**/*.md?*', lambda route: route.fulfill(status=200, body=fixture, content_type='text/plain; charset=utf-8'))
    try:
        page.goto(url)
        page.wait_for_selector('.category-title')
        page.locator('#expand-all').click()
        assert page.locator('.quote-content strong').inner_text() == '加粗原文'
        assert page.locator('.quote-content blockquote').count() == 1
        assert page.locator('.quote-content a[href="https://example.com/"]').count() == 1
        assert page.locator('.chapter-art').count() == 0, 'Unknown titles must not inherit another chapter illustration'
        assert not page.evaluate('window.injected === true')
        assert page.locator('.quote-content script, .quote-content style, .quote-content [onerror], .quote-content [style], .quote-content [id]').count() == 0
        assert page.locator('.quote-content a[href^="javascript:"]').count() == 0
        assert page.locator('#search-open').count() == 1
    finally:
        page.unroute('**/*.md?*')
    legacy = '1. - 2024.8.27 大圣归来\n  - 第一段\n\n2. - 2025.4.15 轮回\n  - 第二段\n'
    page.route('**/*.md?*', lambda route: route.fulfill(status=200, body=legacy, content_type='text/plain; charset=utf-8'))
    try:
        page.goto(url)
        page.wait_for_selector('.category-title')
        assert page.locator('.category-section').count() == 2
        assert page.locator('.quote-content').evaluate_all("els => els.some(el => el.textContent.includes('第二段'))")
    finally:
        page.unroute('**/*.md?*')


def production_no_poll(browser, errors):
    context = browser.new_context()
    count = []
    context.on('page', lambda page: page.on('pageerror', lambda error: errors.append(str(error))))

    def local_resource(route):
        from urllib.parse import unquote, urlsplit
        path = unquote(urlsplit(route.request.url).path).lstrip('/') or 'index.html'
        if path.endswith('.md'):
            count.append(path)
        target = ROOT / path
        route.fulfill(path=str(target)) if target.is_file() else route.fulfill(status=404, body='Not found')

    context.route('https://reader.example/**', local_resource)
    page = context.new_page()
    try:
        page.goto('https://reader.example/index.html')
        page.wait_for_selector('.category-title')
        page.wait_for_timeout(4500)
        assert len(count) == 1, ('Production hosting must not poll Markdown every two seconds', count)
    finally:
        context.close()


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
                selected = os.environ.get('LIFE_INSIGHTS_TESTS', '').split(',')
                if selected != [''] and name not in selected:
                    return
                try:
                    value = check()
                    results[name] = value if value is not None else "PASS"
                    print(f"PASS {name}", flush=True)
                except Exception as error:
                    traceback.print_exc()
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
            for width in [1440, 1920, 390, 320]:
                run(f'responsive-{width}', lambda width=width: responsive(page, width))
            page.set_viewport_size({"width": 1440, "height": 1000})
            load()
            run('measurements', lambda: measure(page))
            load()
            run('search-and-navigation', lambda: search_and_navigation(page))
            load()
            def chapter_permalink():
                page.emulate_media(reduced_motion='reduce')
                try:
                    page.goto(url + '#category-2')
                    target = page.locator('#title-category-2')
                    expect(target).to_have_attribute('aria-expanded', 'true')
                    assert 15 <= page.locator('#section-category-2').bounding_box()['y'] <= 40
                    page.locator('#toc-list a[href="#category-1"]').click()
                    assert page.url.endswith('#category-1')
                    expect(page.locator('#title-category-1')).to_be_focused()
                    page.go_back()
                    expect(target).to_be_focused()
                    page.reload()
                    expect(target).to_have_attribute('aria-expanded', 'true')
                finally:
                    page.emulate_media(reduced_motion='no-preference')
            run('chapter-permalink', chapter_permalink)
            load()
            run('font-preferences', lambda: font_preferences(page, url))
            run('denied-storage', lambda: denied_storage(browser, url, errors))
            run('first-refresh-and-search', lambda: first_refresh_and_search(page, url))
            run('markdown-and-sanitization', lambda: markdown_and_sanitization(page, url))
            run('production-no-poll', lambda: production_no_poll(browser, errors))

            def load_states():
                page.goto(url)
                page.wait_for_selector('.category-title')
                live_text = page.locator('.quote-content').evaluate_all('els => els.map(el => el.textContent)')
                for response, wanted in [(503, 'HTTP 503'), (200, '内容为空或格式无法识别')]:
                    page.route('**/*.md?*', lambda route: route.fulfill(status=response, body=''))
                    page.goto(url)
                    page.wait_for_selector('.error')
                    assert wanted in page.locator('.error').inner_text()
                    assert page.locator('.quote-item').count() == 0, 'HTTP errors must not display a stale snapshot'
                    for selector in ['#expand-all', '#collapse-all', '#search-open']:
                        expect(page.locator(selector)).to_be_disabled()
                    page.unroute('**/*.md?*')
                    page.locator('#retry').click()
                    page.wait_for_selector('.category-title')
                page.goto((ROOT / 'index.html').as_uri())
                page.wait_for_selector('.category-title')
                assert page.locator('.quote-item').count() == 49, 'Offline snapshot must match the current manuscript'
                assert page.locator('.category-section').count() == 4
                assert page.locator('.quote-content').evaluate_all('els => els.map(el => el.textContent)') == live_text
                assert page.locator('#file-note').is_visible()
                page.locator('#md-file').set_input_files({"name": "fixture.md", "mimeType": "text/markdown", "buffer": '## 手选内容\n- 手动加载成功'.encode()})
                page.wait_for_function("document.querySelector('.quote-content')?.textContent.includes('手动加载成功')")
                assert page.locator('.category-title').count() == 1
                page.locator('#md-file').set_input_files({"name": "empty.md", "mimeType": "text/markdown", "buffer": b'  '})
                page.wait_for_selector('.error')
                page.locator('#md-file').set_input_files({"name": "again.md", "mimeType": "text/markdown", "buffer": '## 再次手选\n- 再次加载成功'.encode()})
                page.wait_for_function("document.querySelector('.quote-content')?.textContent.includes('再次加载成功')")
            run('error-empty-offline-picker', load_states)

            def loading_and_picker_keyboard():
                pending = []
                page.route('**/*.md?*', lambda route: pending.append(route))
                page.goto(url)
                page.wait_for_timeout(100)
                assert page.get_by_role('status').is_visible(), 'Pending Markdown must have visible loading feedback'
                assert page.locator('.quote-item').count() == 0
                for selector in ['#expand-all', '#collapse-all', '#search-open']:
                    expect(page.locator(selector)).to_be_disabled()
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
                touch_page.wait_for_function("document.getAnimations().every(a => a.playState !== 'running')")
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
