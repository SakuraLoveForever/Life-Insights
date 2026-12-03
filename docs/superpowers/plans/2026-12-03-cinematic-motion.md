# Cinematic Motion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enhance the existing Rem-themed reader with cohesive ice-blue cinematic motion and responsive, accessible interactions.

**Architecture:** Keep the buildless single-file app. Reuse native CSS transitions, Web Animations and browser observers; share accordion state updates across title, bulk controls, TOC and rerender paths.

**Tech Stack:** HTML, CSS, browser JavaScript, existing local marked.js. Python Playwright for browser regression tests.

**Spec:** `design-system/life-insights/MASTER.md`

## Global Constraints

- Work in the current checkout, baseline `c07ef3a393b71c44dce87695fd6ccdb71be64bff` (`main`), initially clean.
- Preserve `生活感悟.md`, embedded Markdown, artwork, parser semantics and existing HTTP/file loading behavior.
- Add no runtime dependencies, framework, build pipeline or custom scrolling engine.
- Keep desktop and mobile breakpoints; honor reduced motion, keyboard input and visible focus.
- No publishing, pushing, or committing during this task.
- Root owns design and plan documents; implementer owns `index.html`, one browser test, and a concise README motion/testing update.

## Review Focus

1. Rapid alternating and bulk accordion actions end with correct geometry, visibility and ARIA state.
2. TOC navigation during transitions reaches the requested heading; reduced motion performs no smooth scrolling.
3. Markdown refresh preserves expanded state and rebinds controls without duplicate observers or stale state.
4. Desktop 1440/1920 and mobile 390px remain readable, without horizontal overflow or occluded controls.
5. Loading/error/empty states, keyboard focus, touch and runtime reduced-motion changes retain usable content.

## Task 1: Complete the reader motion layer and verify it

**Files:**
- Modify: `index.html` (CSS; category template; accordion, TOC, render and mascot handlers).
- Create: `tests/motion.spec.py` (standalone Python/Playwright regression, no new test framework).
- Modify: `README.md` (features, native APIs, test command).

**Interfaces:**
- Consume existing `categories`, `expandedState`, `applyRendered`, `toggleCategory`, bulk controls and TOC links.
- Introduce one state setter `setCategoryExpanded(categoryId, expanded, animate = true)` for all accordion callers.
- Preserve content load and parsing entry points; new visual hooks run after rendering.

- [x] Write and run a focused browser regression before implementation: category titles are keyboard buttons with ARIA, intermediate accordion heights exist in both directions, rapid reversal yields the latest requested state. Confirm failure against baseline.
- [x] Implement semantic controls and shared interruptible accordion state. Route title, bulk, TOC and restored state through the setter. Add tests for each caller and keyboard focus.
- [x] Add the motion tokens, entrance staging, subtle illumination, pressed states, moving TOC highlight and mascot transitions defined in the spec. Avoid pointer transforms on long reading text.
- [x] Centralize reduced-motion handling for CSS, Web Animations, reveal observers and scroll actions; test startup and live preference changes.
- [x] Test real content, network loading/error/empty responses, injected Markdown refresh, file:// mode, 1440/1920/390 widths and absence of page errors. Cover touch/hover distinctions and link focus in collapsed content.
- [x] Measure representative expand/collapse, bulk operations and scroll behavior, reporting results rather than claiming a frame rate without evidence. Capture final desktop/mobile screenshots and inspect them.
- [x] Run `python tests/motion.spec.py` with the available browser via `PLAYWRIGHT_CHROMIUM_EXECUTABLE`; run `git diff --check` and report actual coverage and limitations. Update README.
- [x] Root dispatches a fresh read-only reviewer; address confirmed issues and repeat with a fresh reviewer, at most three rounds. Deliver only after the current candidate receives PASS.

## Available local verification environment

Python 3.14 has Playwright installed. Its default browser revision is absent; reuse the existing Chromium executable instead of downloading another browser:

```powershell
$env:PLAYWRIGHT_CHROMIUM_EXECUTABLE='C:\Users\10524\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe'
python tests/motion.spec.py
git diff --check
```

Start a loopback-only ephemeral static server within the test and stop it on teardown. Write screenshots/reports to the OS temporary directory, not the source tree.

## Execution record

- Initial implementation: 14 browser checks passed, no page errors; `git diff --check` passed. Native heading semantics, pending loading and pressed-state regressions had observed RED→GREEN checks.
- Independent review 1: **FAIL**, one confirmed regression. After valid HTTP content is replaced by an empty Markdown hot refresh, old bulk controls and TOC dereference removed panels (3 page errors versus 0 in baseline). Original implementer assigned minimal owning-path correction and a valid→empty→recovery regression. Failure evidence retained in the OS temporary artifact directory.
- Root sequential profile: both versions traverse the same 14,106px document; median rAF scheduling gap 16.7ms. Candidate runs 2/3 P95 16.8ms, but run 1 contains a 1,017ms outlier and additional animations increase CPU/style work. This is not an FPS or speedup claim; real-device and other-browser performance remains unverified.
- Rework: the error-render path now clears stale categories/navigation/counts and reuses render cleanup to cancel pending transitions and TOC continuations. Expansion preferences survive valid-content recovery. New lifecycle regression observed RED→GREEN; full suite increased to 15 checks.
- Independent review 2: **PASS**, R1 addressed. Latest unchanged suite passed 15/15 with zero page errors; additional empty and HTTP 503 render-fetch probes passed during pending TOC motion, including recovery. Product/test hashes matched the frozen candidate. `git diff --check` passed.
- Verification limitation: an earlier round-2 filechooser interception timed out; reviewer reproduced it on a minimal native HTML fixture without application code. Registering interception before navigation yielded 20/20 successful candidate keyboard file loads. Original timeout evidence is retained; deterministic Playwright interception is not claimed. Other browsers, physical devices, screen readers, remote fonts and deployment were not verified.
- Delivery remains local and uncommitted; no push or publication was performed. Reports, logs, screenshots and preview are in the system temporary `life-insights-motion` directory.
