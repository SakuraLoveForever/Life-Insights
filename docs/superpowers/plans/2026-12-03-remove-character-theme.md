# Remove Character Theme Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans; this is one scoped follow-up task.

**Goal:** Remove the Rem character theme while keeping the current reader and its verified motion.
**Architecture:** Delete character-specific HTML/CSS/JS; reuse existing native layout, colors, transitions and Markdown lifecycle.
**Tech Stack:** Existing buildless HTML/CSS/JavaScript and Python Playwright; no new dependencies.
**Spec:** `design-system/life-insights/MASTER.md` (updated for the user's explicit removal request).

## Constraints and baseline

- Start from the current uncommitted motion candidate, not HEAD. Product SHA-256 before this follow-up: `5f1727ddc0df9023126c070b089b4787e0d939d13af74d27360546122689f34c`.
- Exact before snapshots: OS temp `life-insights-neutral/before/`. Preserve all previous motion/lifecycle fixes and user Markdown, embedded snapshot and artwork files.
- Root owns this plan and the design system; implementer owns `index.html`, `assets/favicon.svg`, `README.md`, `tests/motion.spec.py`.
- No install, commit, push, deployment, worktree or runtime dependency. Reuse current checkout.

## Review focus

- No character UI, title/metadata/accessibility references, image requests or active mascot code remain.
- No portrait-specific blank column at 1920px; centered readable layout at 1440/1920 and no horizontal overflow at 390px.
- Accordion reversal, TOC, keyboard, reduced motion, HTTP/file loading and hot-empty recovery retain their prior guarantees.
- Stored Markdown and embedded snapshot are byte-equivalent after newline normalization; do not remove character mentions inside user-authored writing.
- Removed mascot assertions are replaced by meaningful de-theming checks; unrelated regression assertions remain.

## Task 1

- [x] Add a failing browser assertion for absent character UI/requests/branding and centered wide layout.
- [x] Apply the bounded removals and neutral header/intro/favicon; remove obsolete selectors, event handlers and timers.
- [x] Update README and retain the relevant browser regression suite, including prior error lifecycle coverage.
- [x] Run the full suite with existing Chromium via `PLAYWRIGHT_CHROMIUM_EXECUTABLE`; run `git diff --check`; inspect 1440/1920/390 screenshots and report actual results.
- [x] Fresh independent reviewer checks the complete current candidate and follow-up diff, returns PASS/FAIL/BLOCKED; deliver only with latest PASS (max three rounds for this objective).

Verification reuses `python tests/motion.spec.py` and the existing Chromium executable at `C:\Users\10524\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe`. The known occasional filechooser interception timeout must be reported honestly; do not weaken the keyboard assertion or bundle unrelated harness changes.

## Outcome

- Character metadata/UI regression observed RED before removal; final implementation suite and fresh independent suite each passed all 15 checks, with zero page errors. `git diff --check` passed.
- Independent review: **PASS**. Verified screenshots, accessibility tree and resource requests; desktop 1440/1920 centered at 1040px, mobile 390px without horizontal overflow. User Markdown, embedded snapshot and historical images unchanged; reader JavaScript differs only by removal of the mascot block.
- Additional reviewer jump-to-bottom probe initially sampled at 1200ms and failed. Same before/current behavior reproduced; both reached the bottom by 3200ms. Original evidence retained, not classified as a new regression.
- Only installed Chromium was exercised; other browsers, physical devices, screen readers, remote fonts and deployment unverified. No commit, push or publication. Full reports/screenshots/logs retained under OS temp `life-insights-neutral`.
