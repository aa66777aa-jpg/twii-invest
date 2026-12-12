set windows-shell := ["pwsh.exe", "-NoLogo", "-Command"]

# 列出所有可用指令
default:
    @just --list

# 安裝／同步依賴套件
sync:
    uv sync

# 產生日報（可加 --no-update 使用快取）
daily *args:
    uv run report.py daily {{args}}

# 產生週報（可加 --no-update 使用快取）
weekly *args:
    uv run report.py weekly {{args}}

# 產生月報（可加 --no-update 使用快取）
monthly *args:
    uv run report.py monthly {{args}}

# 一次產生日報、週報、月報（可加 --no-update 使用快取）
all *args:
    uv run report.py daily {{args}}
    uv run report.py weekly {{args}}
    uv run report.py monthly {{args}}

# 執行回測（預設從 2010 年起）
backtest year="2010":
    uv run backtest.py {{year}}

# 拉取 GitHub Actions 最新自動報告
pull:
    git pull

# 還原本機試跑時修改到的 reports/
restore:
    git checkout -- reports/

# 手動觸發 GitHub Actions 產生報告（auto / daily / weekly / monthly / all）
ci kind="auto":
    gh workflow run report -f kind={{kind}}

# 檢查所有 Python 檔案語法
check:
    uv run --no-sync python -m py_compile report.py backtest.py twii/analysis.py twii/config.py twii/data.py twii/indicators.py twii/strategy.py
