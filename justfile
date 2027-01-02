set windows-shell := ["pwsh.exe", "-NoLogo", "-Command"]

# 列出所有可用指令
default:
    @just --list

# 安裝／同步依賴套件
sync:
    uv sync

# 產生視覺化儀表板 docs/index.html（可加 --no-update 使用快取）
report *args:
    uv run report.py {{args}}

# 用瀏覽器開啟本機儀表板
open:
    Invoke-Item docs/index.html

# 執行回測（預設從 2010 年起）
backtest year="2010":
    uv run backtest.py {{year}}

# 拉取 GitHub Actions 最新自動報告
pull:
    git pull

# 還原本機試跑時修改到的 docs/
restore:
    git checkout -- docs/

# 手動觸發 GitHub Actions 更新儀表板
ci:
    gh workflow run report

# 檢查所有 Python 檔案語法
check:
    uv run --no-sync python -m py_compile report.py backtest.py twii/analysis.py twii/config.py twii/dashboard.py twii/data.py twii/indicators.py twii/strategy.py

# 執行單元測試與覆蓋率檢查
test:
    uv run --group dev pytest --cov=twii --cov-report=term-missing

# 執行測試程式碼 Lint 檢查
lint:
    uv run --group dev ruff check tests
