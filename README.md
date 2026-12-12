# TWII 中長期投資工具

台股加權指數每月定期定額，依回檔幅度與週 KD 調整投入倍數，只買不賣；並每日追蹤本月相對低價買點，將所有資訊整合成一份視覺化 HTML 儀表板。規則在 [twii/config.py](twii/config.py)，變更歷程見 [CHANGELOG.md](CHANGELOG.md)。

線上儀表板（GitHub Pages）：<https://aa66777aa-jpg.github.io/twii-invest/>

```bash
uv sync
uv run report.py              # 產生視覺化儀表板 → docs/index.html
uv run report.py --no-update  # 使用快取資料產生儀表板
uv run backtest.py 2010       # 回測：純定期定額 vs 加碼規則
```

也可用 [justfile](justfile) 快速執行（`just` 查看完整清單，例如 `just report`、`just open`、`just backtest`、`just pull`、`just restore`、`just ci`、`just check`）。

以上都是本機執行的指令，儀表板完全由程式依規則產生，不需要 AI 或 API key，也不需額外前端套件（自包含 HTML，可離線雙擊開啟）。

### 自動執行（GitHub Actions + GitHub Pages）

Repo：<https://github.com/aa66777aa-jpg/twii-invest>。週一到週五台北時間 14:07 自動更新 `docs/index.html`（另設 16:23、21:37 備援時段因應 GitHub Actions 排程延遲），有更新時 commit 回 repo。

首次啟用網頁檢視：到 GitHub repo 的 **Settings → Pages → Build and deployment**，將 Source 設為 **GitHub Actions** 即可（由 `.github/workflows/pages.yml` 部署 `docs/`）。

雲端用 Python 3.12（Ubuntu 已無 3.9），程式仍須相容 3.9。

```bash
git pull                 # 取得最新的自動儀表板
gh workflow run report   # 手動觸發（或 GitHub 網頁 Actions → report → Run workflow）
```

本機跑的儀表板只供自己看，不要 commit／上傳 `docs/` 和 `data/`，以免覆蓋自動產生的結果；用 git 時可用 `git checkout -- docs/` 還原。

用 GitHub 網頁拖曳上傳時，`.github/`、`.gitignore` 等以 `.` 開頭的檔案會被略過，改這些檔要用 git push 或網頁「Create new file」。

```text
twii-invest/
├── CLAUDE.md / AGENTS.md / SPEC.md / README.md
├── CHANGELOG.md        # 規則與決策變更紀錄
├── report.py           # 產生單一視覺化儀表板 docs/index.html
├── backtest.py         # 回測與參數敏感度
├── pyproject.toml / uv.lock / justfile
├── .github/workflows/  # report.yml：每日自動更新儀表板；pages.yml：部署 GitHub Pages
├── twii/               # config（規則參數）、data、indicators、strategy、analysis、dashboard
├── data/               # 日線、週線、月線快取 CSV（不進 git）
└── docs/               # index.html（GitHub Pages 單一視覺化儀表板）
```

> 加權指數不含股息，ETF 實際報酬較高。僅供個人研究，非投資建議。
