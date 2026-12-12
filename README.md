<div align="center">

# 卷里山河，心头月色

阅读、观影、游戏与生活的私人随记。

[在线阅读](https://sakuraloveforever.github.io/Life-Insights/) · [内容源文件](./生活感悟.md) · [设计规范](./design-system/life-insights/MASTER.md)

</div>

---

## 关于

人生如卷，山河万里；心有所感，月色长明。

纯静态阅读页面，由 Markdown 驱动，无需构建。月色山河封面、章节索引和全文搜索，让随记更方便重读。

- 点击章节或目录展开阅读；可全部展开、收起。
- 点击「搜索随记」或按 `Ctrl / Cmd + K` 搜索全文，回车跳转首条结果，`Esc` 关闭。
- 正文支持 16 / 18 / 20px 字号；允许本地存储时自动记住选择。
- 支持键盘操作、触屏、窄屏及系统「减少动态效果」偏好。

## 本地预览

安装 Python 3 后，Windows 双击 `打开网页.cmd`；或在项目目录运行：

```sh
python -m http.server 8080
```

打开 [localhost:8080](http://localhost:8080)。保存 `生活感悟.md` 后，本机预览约 2 秒内更新。线上站点不持续轮询。

> 直接打开 `index.html` 时显示离线快照；点击「读取最新 md」可手动载入内容。手选文档后不再被自动刷新覆盖，重新打开页面可恢复默认随记。

## 写作与发布

编辑 `生活感悟.md`，按章节组织随记：

```markdown
## 阅读随记

- 2026.12.06 读完一本书。写下此刻的感受，支持 **Markdown**。
- 另一个值得记下的瞬间。
```

将改动推送到 GitHub Pages 使用的分支，部署完成后更新线上内容；仅修改本地文件不会更新网站。

发布前同步离线快照，确保直接打开与在线内容一致：

```sh
python tools/sync_snapshot.py
```

<details>
<summary>开发与验证</summary>

项目保持原生 HTML / CSS / JavaScript，不安装前端框架或打包工具：

```text
index.html              页面结构与可访问控件
styles/reader.css       设计变量、布局和组件状态
scripts/model.js        纯内容模型：章节与随记解析
scripts/source.js       Markdown、离线加载及本机热更新
scripts/app.js          安全渲染、阅读、搜索和字号交互
scripts/snapshot.js     由原文自动生成的离线数据
tools/sync_snapshot.py  离线数据生成与一致性检查
生活感悟.md             唯一写作源文件
```

普通 `defer` 脚本同时支持 HTTP 与 `file://`，没有额外构建链。复用 marked.js 15.0.12（MIT）解析 Markdown；新增本地 [DOMPurify 3.5.1](https://github.com/cure53/DOMPurify/releases/tag/3.5.1) 清理生成 HTML，按 Apache-2.0 分发，许可见 `assets/DOMPurify-LICENSE`。搜索对文字匹配，不注入搜索输入；原生 `<dialog>` 管理模态和焦点。新插画本地分发，无外部图片请求。

已配置 Python Playwright 及浏览器的环境下运行：

```sh
python tests/motion.spec.py
python tools/sync_snapshot.py --check
git diff --check
```

可用环境变量 `PLAYWRIGHT_CHROMIUM_EXECUTABLE` 指定已有 Chromium。测试覆盖阅读交互、响应式布局、减少动态效果、内容更新及离线加载。设计与取舍见 [设计规范](./design-system/life-insights/MASTER.md)。

</details>
