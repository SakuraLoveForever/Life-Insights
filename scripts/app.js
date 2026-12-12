/* Rendering and reader interactions. Content parsing and loading stay separate. */
(function () {
  'use strict';
  const model = window.LifeInsightsModel;
  const source = window.LifeInsightsSource;
  const $ = id => document.getElementById(id);
  const content = $('content');
  const toc = $('toc-list');
  const dialog = $('search-dialog');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const desktop = matchMedia('(min-width: 701px)');
  const expanded = new Map();
  const animations = new Map();
  const covers = new Map([['大圣余烬', '0'], ['雨落红井', '1'], ['轮回寻你', '2'], ['暮色寻音', '3']]);
  let categories = [];
  let navigation = 0;
  let scrollFrame = 0;
  let results = [];
  let returnFocus = null;
  let currentSource = source.isFile ? 'snapshot' : 'http';
  let currentFilename = '生活感悟.md';

  marked.setOptions({ breaks: true, gfm: true });

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function controls(available) {
    ['expand-all', 'collapse-all', 'search-open'].forEach(id => { $(id).disabled = !available; });
  }

  function stopAnimations() {
    animations.forEach(animation => { animation.onfinish = null; animation.cancel(); });
    animations.clear();
  }

  function behavior() { return reducedMotion.matches ? 'instant' : 'smooth'; }

  function setExpanded(id, value, animate = true) {
    const category = categories.find(item => item.id === id);
    const panel = $(id);
    const button = $('title-' + id);
    if (!category || !panel || !button) return Promise.resolve();
    const start = panel.getBoundingClientRect().height;
    const opacity = Number(getComputedStyle(panel).opacity);
    const previous = animations.get(id);
    if (previous) { previous.onfinish = null; previous.cancel(); animations.delete(id); }
    expanded.set(id, value);
    button.setAttribute('aria-expanded', String(value));
    button.classList.toggle('expanded', value);
    if (!value && panel.contains(document.activeElement)) button.focus({ preventScroll: true });
    panel.hidden = false;
    panel.inert = !value;
    panel.classList.toggle('expanded', value);
    panel.style.height = value ? 'auto' : '0px';
    const end = value ? panel.firstElementChild.getBoundingClientRect().height : 0;
    const settle = () => {
      panel.hidden = !value;
      animations.delete(id);
      scheduleScrollUpdate();
    };
    if (!animate || reducedMotion.matches || Math.abs(start - end) < 0.1) {
      settle();
      return Promise.resolve();
    }
    const animation = panel.animate([
      { height: start + 'px', opacity: start ? opacity : 0 },
      { height: end + 'px', opacity: value ? 1 : 0 }
    ], { duration: 340, easing: 'cubic-bezier(.22,1,.36,1)' });
    animations.set(id, animation);
    animation.onfinish = settle;
    return animation.finished.catch(() => {});
  }

  function updateScroll() {
    let active = null;
    categories.forEach(category => {
      const rect = $('section-' + category.id).getBoundingClientRect();
      if (rect.top <= 120 && rect.bottom > 120) active = category.id;
    });
    let current = null;
    toc.querySelectorAll('a').forEach(link => {
      const selected = link.hash === '#' + active;
      link.classList.toggle('active', selected);
      if (selected) { link.setAttribute('aria-current', 'location'); current = link; }
      else link.removeAttribute('aria-current');
    });
    toc.style.setProperty('--active-visible', current ? '1' : '0');
    if (current) {
      toc.style.setProperty('--active-top', current.offsetTop + 'px');
      toc.style.setProperty('--active-height', current.offsetHeight + 'px');
    }
    const distance = document.documentElement.scrollHeight - innerHeight;
    const progress = $('reading-progress').firstElementChild;
    progress.style.transform = 'scaleX(' + (distance > 0 ? Math.max(0, Math.min(1, scrollY / distance)) : 0) + ')';
  }

  function scheduleScrollUpdate() {
    if (scrollFrame) return;
    scrollFrame = requestAnimationFrame(() => { scrollFrame = 0; updateScroll(); });
  }

  function chapter(category) {
    const section = element('section', 'category-section');
    section.id = 'section-' + category.id;
    const heading = element('h2');
    const button = element('button', 'category-title');
    button.type = 'button';
    button.id = 'title-' + category.id;
    button.dataset.cat = category.id;
    button.setAttribute('aria-expanded', 'false');
    button.setAttribute('aria-controls', category.id);
    if (covers.has(category.name)) {
      const art = element('span', 'chapter-art');
      art.dataset.cover = covers.get(category.name);
      art.setAttribute('aria-hidden', 'true');
      button.append(art);
    }
    const info = element('span', 'chapter-info');
    const title = element('span', 'chapter-heading');
    title.append(element('span', 'chapter-name', category.name), element('span', 'chapter-count', category.quotes.length + ' 则'));
    const excerpt = Array.from(category.excerpt);
    info.append(title, element('span', 'chapter-excerpt', excerpt.slice(0, 75).join('') + (excerpt.length > 75 ? '…' : '')));
    button.append(info);
    const chevron = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    chevron.setAttribute('class', 'chapter-chevron');
    chevron.setAttribute('viewBox', '0 0 24 24');
    chevron.setAttribute('aria-hidden', 'true');
    chevron.innerHTML = '<path d="m8 10 4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>';
    button.append(chevron);
    heading.append(button);
    const panel = element('div', 'quotes-container');
    panel.id = category.id;
    panel.hidden = true;
    panel.inert = true;
    const inner = element('div', 'quotes-inner');
    category.quotes.forEach(quote => {
      const item = element('div', 'quote-item');
      item.id = quote.id;
      item.tabIndex = -1;
      const text = element('div', 'quote-text');
      const body = element('div', 'quote-content');
      // Marked intentionally does not sanitize HTML; reuse the upstream recommended sanitizer.
      body.append(quote.fragment);
      text.append(element('span', 'quote-number', quote.num), body);
      item.append(text);
      inner.append(item);
    });
    panel.append(inner);
    section.append(heading, panel);
    return section;
  }

  function setSourceNote(kind, filename) {
    currentSource = kind;
    const note = $('file-note');
    note.hidden = kind === 'http';
    note.querySelector('span').textContent = kind === 'manual'
      ? '已读取：' + filename + ' · 重新打开页面可恢复默认随记。'
      : '离线阅读 · 当前为本地快照。双击「打开网页.cmd」可自动读取最新随记。';
  }

  function render(text, kind, filename) {
    currentSource = kind;
    currentFilename = kind === 'manual' ? filename : '生活感悟.md';
    const data = model.parse(text);
    if (!data.categories.length) { showError(new Error('内容为空或格式无法识别')); return; }
    const initialRender = !categories.length;
    const focusedId = content.contains(document.activeElement) ? document.activeElement.id : null;
    navigation++;
    stopAnimations();
    clearMatch();
    categories = data.categories;
    categories.forEach(category => {
      category.quotes.forEach(quote => {
        const markdown = quote.content.replace(/^\s*>\s*\[!\w+\]\s*$/gm, '>');
        quote.fragment = DOMPurify.sanitize(marked.parse(markdown), {
          RETURN_DOM_FRAGMENT: true,
          USE_PROFILES: { html: true },
          FORBID_TAGS: ['style', 'form', 'input', 'button', 'textarea', 'select'],
          FORBID_ATTR: ['style', 'id', 'name', 'tabindex', 'autofocus']
        });
        // Search and excerpts use the actual sanitized rendered text, not an HTML-stripping regex.
        quote.text = quote.fragment.textContent.replace(/\s+/g, ' ').trim();
      });
      category.excerpt = model.polish(category.quotes[0].text).replace(/^\d{4}[./-]\d{1,2}[./-]\d{1,2}\s*/, '');
    });
    const fragment = document.createDocumentFragment();
    categories.forEach(category => fragment.append(chapter(category)));
    content.replaceChildren(fragment);
    const links = document.createDocumentFragment();
    categories.forEach((category, index) => {
      const li = element('li');
      const link = element('a');
      link.href = '#' + category.id;
      link.append(element('span', 'toc-index', String(index + 1).padStart(2, '0')), element('span', 'toc-name', category.name));
      li.append(link);
      links.append(li);
      setExpanded(category.id, !!expanded.get(category.id), false);
    });
    toc.replaceChildren(links);
    $('stats').textContent = categories.length + ' 章 · ' + data.quoteCount + ' 则';
    controls(true);
    setSourceNote(kind, filename);
    if (focusedId && $(focusedId)) $(focusedId).focus({ preventScroll: true });
    search();
    scheduleScrollUpdate();
    // Resolve incoming links only after Markdown has supplied the chapters.
    if (initialRender && kind !== 'manual') navigateToFragment(true);
  }

  function showError(error) {
    navigation++;
    stopAnimations();
    clearMatch();
    categories = [];
    toc.replaceChildren();
    $('stats').textContent = '';
    const box = element('div', 'error');
    box.setAttribute('role', 'alert');
    box.append(element('p', '', '无法加载《' + currentFilename + '》（' + error.message + '）。'),
      element('p', '', '请确认 Markdown 文件可读取，且包含章节标题和随记。'));
    const retry = element('button', 'btn', currentSource === 'manual' ? '重新选择 Markdown' : '重新加载');
    retry.type = 'button';
    retry.id = 'retry';
    box.append(retry);
    content.replaceChildren(box);
    if (currentSource === 'manual') {
      $('file-note').hidden = false;
      $('file-note').querySelector('span').textContent = '未能读取：' + currentFilename + ' · 请重新选择 Markdown 文件。';
    }
    controls(false);
    search();
    scheduleScrollUpdate();
  }

  function clearMatch() {
    globalThis.CSS?.highlights?.delete('search-match');
    content.querySelectorAll('.is-target').forEach(item => item.classList.remove('is-target'));
  }

  function matchRange(body, query) {
    if (!query) return null;
    const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
    const nodes = [];
    let text = '';
    while (walker.nextNode()) {
      const node = walker.currentNode;
      nodes.push({ node, offset: text.length });
      text += node.data;
    }
    const escaped = query.trim().split(/\s+/).map(part => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\s+');
    const match = new RegExp(escaped, 'iu').exec(text);
    if (!match) return null;
    const start = match.index;
    const end = start + match[0].length;
    const first = nodes.find(item => item.offset + item.node.length > start);
    const last = nodes.find(item => item.offset + item.node.length >= end);
    if (!first || !last) return null;
    const range = document.createRange();
    range.setStart(first.node, start - first.offset);
    range.setEnd(last.node, end - last.offset);
    return range;
  }

  async function navigate(id, quoteId, query, instant = false) {
    const token = ++navigation;
    clearMatch();
    animations.forEach(animation => animation.finish());
    await setExpanded(id, true, !instant);
    if (token !== navigation) return;
    const target = quoteId ? $(quoteId) : $('title-' + id);
    if (!target) return;
    if (quoteId) target.classList.add('is-target');
    target.focus({ preventScroll: true });
    const range = quoteId ? matchRange(target.querySelector('.quote-content'), query) : null;
    if (range) globalThis.CSS?.highlights?.set('search-match', new Highlight(range));
    const matchBox = range && range.getBoundingClientRect();
    // Keep short paragraphs naturally aligned. Deep matches in long paragraphs must be visible, too.
    if (matchBox && matchBox.top - target.getBoundingClientRect().top > innerHeight - 120) {
      scrollTo({ top: scrollY + matchBox.top - Math.min(160, innerHeight * 0.2), behavior: behavior() });
    } else (quoteId ? target : $('section-' + id)).scrollIntoView({ behavior: instant ? 'instant' : behavior(), block: 'start' });
    scheduleScrollUpdate();
  }

  function navigateToFragment(instant) {
    const id = location.hash.slice(1);
    if (categories.some(category => category.id === id)) navigate(id, undefined, undefined, instant);
  }

  function highlight(text, query) {
    const fragment = document.createDocumentFragment();
    let position = 0;
    const lower = text.toLocaleLowerCase();
    const needle = query.toLocaleLowerCase();
    let index = lower.indexOf(needle);
    while (query && index !== -1) {
      fragment.append(document.createTextNode(text.slice(position, index)), element('mark', '', text.slice(index, index + query.length)));
      position = index + query.length;
      index = lower.indexOf(needle, position);
    }
    fragment.append(document.createTextNode(text.slice(position)));
    return fragment;
  }

  function search() {
    const query = $('search-input').value.trim();
    const lower = query.toLocaleLowerCase();
    results = [];
    if (query) categories.forEach(category => {
      if (model.plain(category.name).toLocaleLowerCase().includes(lower)) results.push({ category });
      category.quotes.forEach(quote => {
        if (quote.text.toLocaleLowerCase().includes(lower)) results.push({ category, quote });
      });
    });
    $('search-summary').textContent = !query ? '输入关键词，寻找记忆中的片段。' : results.length ? '找到 ' + results.length + ' 处相关记录' : '没有找到相关随记，试试其他关键词。';
    const fragment = document.createDocumentFragment();
    results.forEach((result, index) => {
      const button = element('button', 'search-result');
      button.type = 'button';
      button.dataset.result = String(index);
      const title = element('span', 'result-title');
      title.append(highlight(result.category.name + (result.quote ? ' · 第 ' + result.quote.num + ' 则' : ''), query));
      const excerpt = element('span', 'result-excerpt');
      const text = result.quote ? result.quote.text : result.category.excerpt;
      const start = Math.max(0, text.toLocaleLowerCase().indexOf(lower) - 28);
      const visible = (start ? '…' : '') + text.slice(start, start + Math.max(104, query.length + 48)) + (text.length > start + Math.max(104, query.length + 48) ? '…' : '');
      excerpt.append(highlight(visible, query));
      button.append(title, excerpt);
      fragment.append(button);
    });
    $('search-results').replaceChildren(fragment);
  }

  function openSearch() {
    if ($('search-open').disabled || dialog.open) return;
    navigation++;
    returnFocus = document.activeElement;
    clearMatch();
    dialog.showModal();
    search();
    $('search-input').focus();
  }

  function chooseResult(index) {
    const result = results[index];
    if (!result) return;
    returnFocus = null;
    dialog.close();
    navigate(result.category.id, result.quote && result.quote.id, $('search-input').value.trim());
  }

  function setSize(size) {
    if (!['16', '18', '20'].includes(size)) size = '16';
    // Settle chapter motion before typography changes its measured target height.
    animations.forEach(animation => animation.finish());
    document.documentElement.style.setProperty('--reader-size', size + 'px');
    document.querySelectorAll('[data-size]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.size === size)));
    scheduleScrollUpdate();
    return size;
  }

  const loader = source.create(render, showError);
  controls(false);
  content.addEventListener('click', event => {
    const button = event.target.closest('.category-title');
    if (button) { navigation++; setExpanded(button.dataset.cat, button.getAttribute('aria-expanded') !== 'true'); }
    if (event.target.closest('#retry')) {
      if (currentSource === 'manual') $('md-file').click();
      else loader.retry();
    }
  });
  toc.addEventListener('click', event => {
    const link = event.target.closest('a');
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (!desktop.matches && $('toc-details')) $('toc-details').open = false;
    // A locally picked file cannot be restored from a shared URL.
    if (currentSource !== 'manual' && location.hash !== link.hash) {
      history.pushState(null, '', link.hash);
    }
    navigate(link.hash.slice(1));
  });
  window.addEventListener('hashchange', () => {
    if (currentSource !== 'manual') navigateToFragment(true);
  });
  ['expand-all', 'collapse-all'].forEach(id => $(id).addEventListener('click', () => {
    navigation++;
    categories.forEach(category => setExpanded(category.id, id === 'expand-all'));
  }));
  $('jump-top').addEventListener('click', () => scrollTo({ top: 0, behavior: behavior() }));
  $('jump-bottom').addEventListener('click', () => scrollTo({ top: document.documentElement.scrollHeight, behavior: behavior() }));
  $('pick-markdown').addEventListener('click', () => $('md-file').click());
  $('md-file').addEventListener('change', async () => {
    const file = $('md-file').files[0];
    if (file) {
      expanded.clear();
      currentSource = 'manual';
      currentFilename = file.name;
      $('file-note').hidden = false;
      $('file-note').querySelector('span').textContent = '正在读取：' + currentFilename;
      await loader.pick(file);
    }
    $('md-file').value = '';
  });
  $('search-open').addEventListener('click', openSearch);
  $('search-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => { if (returnFocus && returnFocus.isConnected) returnFocus.focus({ preventScroll: true }); });
  $('search-input').addEventListener('input', event => { if (!event.isComposing) search(); });
  $('search-input').addEventListener('compositionend', search);
  $('search-input').addEventListener('keydown', event => {
    if (event.isComposing) return;
    if (event.key === 'Escape') { event.preventDefault(); dialog.close(); return; }
    if (event.key === 'Enter' && results.length) { event.preventDefault(); chooseResult(0); }
    if (event.key === 'ArrowDown' && results.length) { event.preventDefault(); $('search-results').querySelector('button').focus(); }
  });
  $('search-results').addEventListener('click', event => {
    const button = event.target.closest('[data-result]');
    if (button) chooseResult(Number(button.dataset.result));
  });
  document.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); openSearch(); }
  });
  let size = '16';
  try { size = localStorage.getItem('life-insights-font-size') || size; } catch (_) { /* Storage may be unavailable for file:// or restricted contexts. */ }
  setSize(size);
  document.querySelectorAll('[data-size]').forEach(button => button.addEventListener('click', () => {
    const selected = setSize(button.dataset.size);
    try { localStorage.setItem('life-insights-font-size', selected); } catch (_) { /* Reading remains available without persistence. */ }
  }));
  function syncDirectory() { if ($('toc-details')) $('toc-details').open = desktop.matches; }
  syncDirectory();
  desktop.addEventListener('change', syncDirectory);
  reducedMotion.addEventListener('change', () => {
    if (!reducedMotion.matches) return;
    animations.forEach(animation => animation.finish());
    document.getAnimations().forEach(animation => {
      if (animation.effect && animation.effect.getTiming().iterations !== Infinity) animation.finish();
    });
    scrollTo({ top: scrollY, behavior: 'instant' });
  });
  window.addEventListener('scroll', scheduleScrollUpdate, { passive: true });
  window.addEventListener('resize', scheduleScrollUpdate);
  loader.start();
})();
