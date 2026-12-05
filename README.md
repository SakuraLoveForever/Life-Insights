<div align="center">

# 卷里山河，心头月色

阅读、观影、游戏与生活的私人随记。

[在线阅读](https://sakuraloveforever.github.io/Life-Insights/) · [内容源文件](./生活感悟.md) · [设计规范](./design-system/life-insights/MASTER.md)

</div>

---

## 关于

人生如卷，山河万里；心有所感，月色长明。

纯静态阅读页面，由 Markdown 驱动，无需构建。支持章节目录、折叠阅读、本地内容热更新，以及键盘操作和减少动态效果。

## 本地预览

安装 Python 3 后，Windows 双击 `打开网页.cmd`；或在项目目录运行：

```sh
python -m http.server 8080
```

打开 [localhost:8080](http://localhost:8080)。保存 `生活感悟.md` 后，页面约 2 秒内更新。

> 直接打开 `index.html` 时显示离线快照；点击「读取最新 md」可手动载入内容。

## 写作与发布

编辑 `生活感悟.md`，按章节组织随记：

```markdown
## 阅读随记

1. 2026.12.06 - 书名
   - 写下此刻的感受。支持 **Markdown**。
```

将改动推送到 GitHub Pages 使用的分支，部署完成后更新线上内容；仅修改本地文件不会更新网站。

<details>
<summary>开发与验证</summary>

样式与交互位于 `index.html`，本地资源位于 `assets/`。Markdown 渲染使用 marked.js 15.0.12（MIT）。

已配置 Python Playwright 及浏览器的环境下运行：

```sh
python tests/motion.spec.py
git diff --check
```

可用环境变量 `PLAYWRIGHT_CHROMIUM_EXECUTABLE` 指定已有 Chromium。测试覆盖阅读交互、响应式布局、减少动态效果、内容更新及离线加载；产物位于系统临时目录 `life-insights-neutral`。

</details>
