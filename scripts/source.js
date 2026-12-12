/* Data sources: current file, optional local refresh, and offline snapshot. */
(function (root) {
  'use strict';
  const isFile = location.protocol === 'file:';
  const isLocal = !isFile && ['localhost', '127.0.0.1', '[::1]', '::1'].includes(location.hostname);

  async function readMarkdown() {
    const url = new URL('生活感悟.md', location.href);
    url.searchParams.set('t', Date.now());
    const response = await fetch(url, { cache: 'no-store' });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return response.text();
  }

  function readSnapshot() {
    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = new URL('scripts/snapshot.js', location.href).href;
      script.onload = () => {
        script.remove();
        if (typeof root.LifeInsightsSnapshot === 'string') resolve(root.LifeInsightsSnapshot);
        else reject(new Error('离线快照无效'));
      };
      script.onerror = () => { script.remove(); reject(new Error('无法读取离线快照')); };
      document.head.append(script);
    });
  }

  function create(onContent, onError) {
    let lastText = null;
    let timer = null;
    let busy = false;
    let manual = false;

    function schedule() {
      clearTimeout(timer);
      if (isLocal && !manual) timer = setTimeout(refresh, 2000);
    }

    async function refresh() {
      if (busy || manual) return;
      busy = true;
      try {
        const text = await (isFile ? readSnapshot() : readMarkdown());
        if (manual) return;
        if (lastText !== text) {
          lastText = text;
          onContent(text, isFile ? 'snapshot' : 'http');
        }
      } catch (error) {
        if (manual) return;
        onError(error);
        // Re-render the source after transport errors even when its text is unchanged.
        lastText = null;
      } finally { busy = false; schedule(); }
    }

    return {
      start: refresh,
      retry() { lastText = null; return refresh(); },
      async pick(file) {
        // A picked document owns this view until reload; local polling cannot overwrite it.
        manual = true;
        clearTimeout(timer);
        try { onContent(await file.text(), 'manual', file.name); }
        catch (error) { onError(error); }
      }
    };
  }
  root.LifeInsightsSource = Object.freeze({ create, isFile, isLocal });
})(window);
