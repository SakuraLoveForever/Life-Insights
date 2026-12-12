/* Content model. No DOM, network or rendering side effects. */
(function (root) {
  'use strict';

  /** 小节标题用《》替换 << >>，仅用于展示 */
  function polish(text) {
    return String(text || '').replace(/<<\s*([^>]+?)\s*>>/g, '《$1》');
  }

  function plain(text) {
    return polish(text).replace(/^\s*>\s*\[!\w+\]\s*$/gm, '')
      .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
      .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
      .replace(/<[^>]*>/g, '').replace(/(^|\n)\s*>\s?/g, '$1')
      .replace(/[*_`#]/g, '').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
      .replace(/\s+/g, ' ').trim();
  }

  function numberedName(number, quotes) {
    const first = quotes[0].content.split(/\r?\n/)[0].trim();
    const blob = quotes.map(quote => quote.content).join('\n');
    const rules = [[/武动|林动|冰主|祖境|轮回/, '轮回寻你'],
      [/龙族|绘梨衣|路明非|Sakura|上杉/, '雨落红井'],
      [/斗破|萧炎|云韵|药老|风尊者|云岚/, '风起云岚'],
      [/直播间|大圣|天命人|黑神话|游戏/, '大圣余烬'],
      [/歌单|耳机|情绪|感动|落泪|治愈/, '灯下听歌']];
    const rule = rules.find(([pattern]) => pattern.test(blob));
    const date = first.match(/^\d{4}\.\d{1,2}\.\d{1,2}/);
    const fallback = plain(first).replace(/^\d{4}\.\d{1,2}\.\d{1,2}\s*/, '').split(/[，。、；：！？]/)[0].slice(0, 8);
    return number + '. ' + (date ? date[0] + ' · ' : '') + (rule ? rule[1] : fallback || '长夜札记');
  }

  /** 数字小节「. - …」收整后生成精炼标题（文学短号） */
  function parse(text) {
    const lines = String(text || '').replace(/^\uFEFF/, '').split(/\r?\n/);
    const categories = [];
    let current = null;
    let quote = null;
    let fence = null;

    function flush() {
      if (!current) return;
      current.quotes = current.quotes.filter(item => item.content.replace(/\s|&nbsp;|\u00a0/g, ''));
      if (!current.quotes.length) return;
      current.id = 'category-' + categories.length;
      if (current.number) current.name = numberedName(current.number, current.quotes);
      current.quotes.forEach((item, index) => {
        item.num = String(index + 1);
        item.id = current.id + '-quote-' + index;
        item.content = item.content.trim();
      });
      categories.push(current);
    }

    for (const raw of lines) {
      const trimmed = raw.replace(/\u00a0/g, ' ').trim();
      // Fenced code may contain apparent chapter/list markers; keep them as content.
      const delimiter = trimmed.match(/^(`{3,}|~{3,})/);
      if (delimiter && quote) {
        if (!fence) fence = delimiter[1][0];
        else if (fence === delimiter[1][0]) fence = null;
        quote.content += '\n' + raw;
        continue;
      }
      if (fence) { quote.content += '\n' + raw; continue; }
      const heading = trimmed.match(/^#{1,2}\s+(.+)$/);
      const numbered = trimmed.match(/^(\d+)\.\s*(.*)$/);
      if (heading || numbered) {
        flush();
        quote = null;
        if (heading) current = { name: heading[1], quotes: [] };
        else if (/^[-*]\s*/.test(numbered[2])) {
          current = { number: numbered[1], name: '', quotes: [] };
          quote = { content: numbered[2].replace(/^[-*]\s*/, '') };
          current.quotes.push(quote);
          const opening = quote.content.match(/^(`{3,}|~{3,})/);
          if (opening) fence = opening[1][0];
        } else current = numbered[2].trim() ? { name: numbered[1] + '. ' + numbered[2].trim(), quotes: [] } : null;
        continue;
      }
      const item = trimmed.match(/^[-*]\s+(.*)$/);
      if (item && current) {
        quote = { content: item[1] };
        current.quotes.push(quote);
        const opening = quote.content.match(/^(`{3,}|~{3,})/);
        if (opening) fence = opening[1][0];
      } else if (quote) quote.content += '\n' + raw;
    }
    flush();
    return { categories, quoteCount: categories.reduce((count, category) => count + category.quotes.length, 0) };
  }

  const api = Object.freeze({ parse, plain, polish });
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.LifeInsightsModel = api;
})(typeof window === 'object' ? window : globalThis);
