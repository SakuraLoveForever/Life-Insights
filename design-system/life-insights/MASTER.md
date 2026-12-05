# Life Insights — 月色阅读与电影感交互

## 意图与范围

2026-12-03：用户先选择冰蓝电影感动效，随后明确要求“去掉雷姆主题”。当前设计以中性的月色阅读为主：移除人物头像、立绘、小助手、角色台词及相关品牌文案；保留阅读内容、夜色与蓝色强调色、离线模式、HTTP Markdown 加载与热更新，以及已经验证的动效和键盘交互。

### 去角色化后的页面

- 保留站名“卷里山河，心头月色”；副标题为“阅读与长夜随记”。
- 顶栏与 favicon 使用简洁的月色/书卷标记，不展示人物。使用原生文字或基础 SVG 形状，不新增图标依赖。
- 首屏保留紧凑介绍卡片，沿用 README 已有句子“人生如卷，山河万里；心有所感，月色长明。”，描述阅读、观影、游戏与生活感悟。
- 删除为右侧立绘预留的宽屏占位；顶栏与阅读容器恢复居中，保留现有 1040px 内容上限及移动断点，不放大长文行宽。
- 移除角色专属 CSS、动画、事件和定时器，而非单纯隐藏元素。历史图片资产可保留在磁盘，不再被页面请求。

## 现有视觉系统

- 沿用 Catppuccin Mocha 夜色底：`#11111b`、`#1e1e2e`、`#181825`。
- 强调色：冰蓝 `#74c7ec`、浅紫蓝 `#b4befe`；正文 `#cdd6f4`。
- 保留 Noto Serif SC 标题与 Inter / 系统字体正文，沿用当前字号、间距及 12–18px 圆角。
- 卡片延续半透明夜色面板、细冰蓝边界与柔和阴影。光效作为装饰，不覆盖正文，不截获点击。

## 动效规范

- 首屏：标题栏、目录、主区域轻微错峰淡入上浮；总等待控制在 650ms 内，用户可立即操作。
- 章节：展开与收起均连续过渡，约 280–380ms；重复点击可中断并反向，最终状态与最后一次操作一致。
- 卡片：细微抬升、冰蓝边缘与光晕；不扭曲长文本，不让正文持续漂浮。
- 目录：活动项高亮平滑切换；章节跳转保留原生滚动，不劫持滚轮。
- 按钮：按压反馈 100–160ms，悬停/焦点反馈 180–240ms。
- 氛围：沿用极淡雪光与局部柔光层；不加全屏粒子或持续 JS 动画循环。
- 主要装饰动画只改变 `transform` / `opacity`。折叠涉及布局，限定作用区域，测量真实内容并避免每帧 JS 读写布局。

## 交互、无障碍与性能

- 章节使用可键盘操作的原生按钮；保留 h2 标题层级。章节按钮维护 `aria-expanded` 与 `aria-controls`。
- 收起内容退出键盘焦点序列；标题焦点在切换期间不丢失。可见焦点与悬停同样清晰。
- `prefers-reduced-motion: reduce` 关闭装饰/位移动画及显式平滑滚动；内容始终可见，功能即时完成。运行时切换偏好也应生效。
- 尊重触摸设备：悬停光效仅用于 fine pointer / hover，避免粘滞 hover。
- 目录/阅读进度更新合并到一次 requestAnimationFrame，减少滚动中的重复 DOM 读写；无永久动画轮询。
- Markdown 重新渲染后重绑定交互，保留既有展开状态，不改动正文源文件。

## 方案取舍与参考

选择原生 CSS + Web Animations API + IntersectionObserver：静态单页、离线可用，无构建工具，也无需新增运行时依赖。Motion 的时间线/弹簧能力适用于更复杂场景，本次简单过渡由浏览器能力覆盖；不引入完整动画框架或自定义滚动引擎。

- 主要设计参考：[UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/main/src/ui-ux-pro-max/templates/base/quick-reference.md)，参考动效克制、输入不中断、减少动态效果原则；未复制项目代码。
- [Element.animate](https://developer.mozilla.org/en-US/docs/Web/API/Element/animate)
- [IntersectionObserver](https://developer.mozilla.org/en-US/docs/Web/API/Intersection_Observer_API)
- [Motion animate](https://motion.dev/docs/animate)

原动效阶段选择保留阅读氛围的冰蓝电影感；后续去角色化不改变这个交互方向。

### 动画库复用核查（2026-12-03）

下列为本次打开官方仓库读取的页面展示值，不是精确计数。GitHub API 返回限流，最近实质代码维护日期、最新 Release 日期和 API 归档字段未核实；因此不据此承诺维护状态，也不为本次工作安装它们。

| 候选 / 维护方 | GitHub Star（页面约数） | 许可 | 可复用能力 | 当前单页接入成本与取舍 |
| --- | --- | --- | --- | --- |
| [Motion / Motion Division](https://github.com/motiondivision/motion) | 36.0k | [MIT](https://github.com/motiondivision/motion/blob/main/LICENSE.md) | JS 动画、弹簧、时间线、布局和手势 | 低；仍需接入本页状态、离线分发和回归测试。当前无需复杂弹簧，原生 API 足够。 |
| [Anime.js / Julian Garnier](https://github.com/juliangarnier/anime) | 75.4k | [MIT](https://github.com/juliangarnier/anime/blob/master/LICENSE.md) | 关键帧、错峰、CSS/SVG 动画 | 低；需额外分发 JS 并接入状态，不比本页原生方案更简单。 |
| [GSAP / GreenSock](https://github.com/greensock/GSAP) | 31.7k | [自定义免费许可](https://gsap.com/community/standard-license/)，不是 MIT | 时间线、ScrollTrigger、FLIP | 中；功能超出本次需求，额外运行时与许可维护成本不必要。 |

成本是基于本页无需构建、离线运行要求的相对估计，不是安装或性能测试结果。MIT 库若将来实际分发需保留对应声明；本次没有复制或分发这些库。实际复用浏览器的动画、观察和原生滚动能力，仅实现本页的状态联动。

### 顶栏社交图标（2026-12-06）

- 三个社交链接统一为 42px 圆形品牌图标，无额外可见文字；保留原品牌色、链接、悬停、按压与键盘焦点。通过 aria-label 保留可访问名称，SVG 对辅助技术隐藏。
- 复用 Simple Icons 16.0.0 的三个 SVG 路径（CC0-1.0，品牌商标权另行适用），内联使用，无新增依赖或网络请求。小红书使用品牌字形标志而非额外文字标签。来源：https://github.com/simple-icons/simple-icons/tree/16.0.0 。
