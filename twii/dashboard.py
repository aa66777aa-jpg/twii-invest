"""單一視覺化 HTML 儀表板產生器（零外部依賴、可離線與 GitHub Pages 直接檢視）。"""
import html
import json
import re


def _esc(text):
    return html.escape(str(text), quote=True)


def _md_bold(text):
    """將文字中的 **...** 轉成 <strong>...</strong>（先做 HTML 跳脫）。"""
    escaped = _esc(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)


def _fmt_pct(val, decimals=1, signed=True):
    sign = "+" if signed else ""
    return f"{val:{sign}.{decimals}%}"


def _chg_class(val):
    if val > 0:
        return "up"
    if val < 0:
        return "down"
    return "flat"


def _mult_tone(mult):
    if mult >= 2.5:
        return "strong-buy"
    if mult > 1.0:
        return "buy"
    if mult < 1.0:
        return "cool"
    return "neutral"


def render(payload):
    """根據結構化報告資料 payload 回傳完整的單一 HTML 字串。"""
    meta = payload["meta"]
    daily = payload["daily"]
    weekly = payload["weekly"]
    monthly = payload["monthly"]
    history = payload["history"]
    similar = payload["similar"]
    chart_json = json.dumps(payload["charts"], ensure_ascii=False).replace("</", "<\\/")

    mult = monthly["formal_mult"]
    mult_tone = _mult_tone(mult)
    mult_str = f"{mult:g}x"

    # 今日買進燈號樣式
    daily_tone = daily["status_tone"]  # "buy" | "warn" | "wait"
    daily_badge = daily["status_badge"]

    # 正式倍數與最新一週不同時的提醒
    latest_diff_html = ""
    if monthly["latest_mult"] != mult:
        latest_diff_html = (
            f'<div class="callout warn" style="margin-top:10px">'
            f'最新一週規則為 <strong>{monthly["latest_mult"]:g}x</strong>，'
            f'與月初第一週不同；正式投入倍數仍以本月第一週為準。</div>'
        )

    reasons_html = "".join(f"<li>{_esc(r)}</li>" for r in monthly["formal_reasons"])
    signals_html = (
        "<ul class='signal-list'>"
        + "".join(f"<li>{_esc(s)}</li>" for s in daily["signals"])
        + "</ul>"
        if daily["signals"]
        else ""
    )

    # 回檔進度條（動態由 config.DRAWDOWN_TIERS 決定）
    dd_pct = weekly["drawdown"] * 100.0
    max_tier = max(t["dd"] for t in weekly["dd_tiers"]) * 100.0
    scale_max = max(max_tier + 10.0, dd_pct + 5.0, 40.0)
    dd_fill = min(100.0, max(0.0, dd_pct / scale_max * 100.0))
    tier_markers = []
    for t in sorted(weekly["dd_tiers"], key=lambda x: x["dd"]):
        pos = t["dd"] * 100.0 / scale_max * 100.0
        reached = "reached" if weekly["drawdown"] >= t["dd"] else ""
        tier_markers.append(
            f'<div class="tier-mark {reached}" style="left:{pos:.2f}%">'
            f'<span class="tier-tick"></span>'
            f'<span class="tier-label">{t["dd"]:.0%} ({t["mult"]:g}x)<br>'
            f'<small>{t["price"]:,.0f}</small></span></div>'
        )
    tier_markers_html = "".join(tier_markers)

    triggers_html = "".join(f"<li>{_md_bold(t)}</li>" for t in weekly["triggers"])

    pros_html = "".join(f"<li>{_esc(x)}</li>" for x in (weekly["pros"] or ["無"]))
    cons_html = "".join(f"<li>{_esc(x)}</li>" for x in (weekly["cons"] or ["無"]))

    # 本月交易日表格
    month_rows_html = ""
    if monthly["days"]:
        rows = []
        for d in monthly["days"]:
            sig_cls = " class='signal-row'" if d["is_signal"] else ""
            rows.append(
                f"<tr{sig_cls}>"
                f"<td>{_esc(d['date'])}</td>"
                f"<td class='num'>{d['close']:,.0f}</td>"
                f"<td class='num {_chg_class(d['chg'])}'>{_fmt_pct(d['chg'], 2)}</td>"
                f"<td class='num'>{d['k']:.0f}</td>"
                f"<td class='num {_chg_class(d['vs_base'])}'>{_fmt_pct(d['vs_base'], 1)}</td>"
                f"<td class='center'>{'<span class=\"dot-tag\">新低</span>' if d['new_low'] else '—'}</td>"
                f"<td class='center'>{'<span class=\"sig-pill\">✓ 低價</span>' if d['is_signal'] else '—'}</td>"
                f"</tr>"
            )
        month_rows_html = "".join(rows)
    else:
        month_rows_html = "<tr><td colspan='7' class='center muted'>本月尚無交易日資料</td></tr>"

    # 歷史類似情況表格與視覺條
    if similar["rows"]:
        all_vals = [r["worst"] for r in similar["rows"]] + [r["best"] for r in similar["rows"]]
        abs_max = max(max(abs(v) for v in all_vals), 0.1)
        sim_rows = []
        for r in similar["rows"]:
            win_pct = r["win_rate"] * 100.0
            left_pct = (r["worst"] + abs_max) / (2 * abs_max) * 100.0
            right_pct = (r["best"] + abs_max) / (2 * abs_max) * 100.0
            med_pct = (r["median"] + abs_max) / (2 * abs_max) * 100.0
            width_pct = max(1.5, right_pct - left_pct)
            sim_rows.append(
                f"<tr>"
                f"<td><strong>{_esc(r['period'])}</strong></td>"
                f"<td class='num'>{r['samples']}</td>"
                f"<td><div class='win-cell'>"
                f"<div class='win-bar'><span style='width:{win_pct:.1f}%'></span></div>"
                f"<span class='num'>{r['win_rate']:.0%}</span></div></td>"
                f"<td class='num {_chg_class(r['median'])}'><strong>{_fmt_pct(r['median'], 1)}</strong></td>"
                f"<td class='range-col'>"
                f"<div class='range-wrap'>"
                f"<span class='num muted'>{_fmt_pct(r['worst'], 1)}</span>"
                f"<div class='range-track'>"
                f"<span class='range-zero'></span>"
                f"<span class='range-span' style='left:{left_pct:.1f}%;width:{width_pct:.1f}%'></span>"
                f"<span class='range-med' style='left:{med_pct:.1f}%' title='中位數 {_fmt_pct(r['median'], 1)}'></span>"
                f"</div>"
                f"<span class='num muted'>{_fmt_pct(r['best'], 1)}</span>"
                f"</div></td>"
                f"</tr>"
            )
        similar_body_html = "".join(sim_rows)
    else:
        similar_body_html = "<tr><td colspan='5' class='center muted'>樣本不足</td></tr>"

    intraday_badge = '<span class="badge warn">盤中</span>' if meta["intraday"] else ""
    month_bull_badge = (
        '<span class="badge buy">長期多頭</span>'
        if monthly["trend_bull"]
        else '<span class="badge risk">長期轉空</span>'
    )

    monthly_summary = (
        f"收盤 <strong>{monthly['close']:,.0f}</strong>（"
        f"<span class='{_chg_class(monthly['month_chg'])}'>{_fmt_pct(monthly['month_chg'], 1)}</span>），"
        f"月內高 {monthly['month_high']:,.0f} / 低 {monthly['month_low']:,.0f}，"
        f"最低收盤 {monthly['min_close']:,.0f}（{_esc(monthly['min_close_date'])}）"
        if monthly["has_stats"]
        else "本月統計資料不足"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TWII 加權指數投資儀表板 ({_esc(meta['as_of'])})</title>
<style>
:root {{
  --bg: #f4f6f9;
  --surface: #ffffff;
  --surface-2: #f8fafc;
  --border: #e2e8f0;
  --text: #0f172a;
  --muted: #64748b;
  --up: #dc2626;
  --down: #16a34a;
  --accent: #2563eb;
  --buy: #0d9488;
  --buy-bg: #f0fdfa;
  --buy-border: #99f6e4;
  --strong-buy: #047857;
  --strong-buy-bg: #ecfdf5;
  --strong-buy-border: #6ee7b7;
  --warn: #d97706;
  --warn-bg: #fffbeb;
  --warn-border: #fde68a;
  --risk: #e11d48;
  --risk-bg: #fff1f2;
  --risk-border: #fecdd3;
  --neutral-bg: #eff6ff;
  --neutral-border: #bfdbfe;
  --grid: #e2e8f0;
  --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 1px 2px rgba(15, 23, 42, 0.04);
}}
[data-theme="dark"] {{
  --bg: #0b1120;
  --surface: #111827;
  --surface-2: #1e293b;
  --border: #263244;
  --text: #f1f5f9;
  --muted: #94a3b8;
  --up: #f87171;
  --down: #4ade80;
  --accent: #60a5fa;
  --buy: #2dd4bf;
  --buy-bg: rgba(13, 148, 136, 0.14);
  --buy-border: rgba(45, 212, 191, 0.35);
  --strong-buy: #34d399;
  --strong-buy-bg: rgba(16, 185, 129, 0.16);
  --strong-buy-border: rgba(52, 211, 153, 0.4);
  --warn: #fbbf24;
  --warn-bg: rgba(217, 119, 6, 0.15);
  --warn-border: rgba(251, 191, 36, 0.35);
  --risk: #fb7185;
  --risk-bg: rgba(225, 29, 72, 0.14);
  --risk-border: rgba(251, 113, 133, 0.35);
  --neutral-bg: rgba(37, 99, 235, 0.15);
  --neutral-border: rgba(96, 165, 250, 0.35);
  --grid: #263244;
  --shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans TC", "PingFang TC", "Microsoft JhengHei", sans-serif;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}}
.wrap {{
  max-width: 1120px;
  margin: 0 auto;
  padding: 20px 16px 40px;
}}
.topbar {{
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-end;
  gap: 12px;
  margin-bottom: 18px;
}}
.title-group h1 {{
  margin: 0;
  font-size: 1.45rem;
  letter-spacing: -0.01em;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}}
.subtitle {{
  color: var(--muted);
  font-size: 0.88rem;
  margin-top: 4px;
}}
.price-strip {{
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}}
.price-main {{
  font-size: 1.65rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}}
.price-chgs {{
  display: flex;
  gap: 10px;
  font-size: 0.86rem;
  font-variant-numeric: tabular-nums;
}}
.theme-btn {{
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 6px 10px;
  font-size: 0.82rem;
  cursor: pointer;
}}
.theme-btn:hover {{ background: var(--surface-2); }}
.up {{ color: var(--up); }}
.down {{ color: var(--down); }}
.flat {{ color: var(--muted); }}
.muted {{ color: var(--muted); }}
.num {{ font-variant-numeric: tabular-nums; text-align: right; }}
.center {{ text-align: center; }}

.grid-2 {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}}
.card {{
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 18px 20px;
  box-shadow: var(--shadow);
  margin-bottom: 16px;
}}
.grid-2 .card {{ margin-bottom: 0; }}
.card-head {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}}
.card-title {{
  margin: 0;
  font-size: 1rem;
  font-weight: 700;
}}
.badge {{
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  border: 1px solid transparent;
}}
.badge.buy {{ background: var(--buy-bg); color: var(--buy); border-color: var(--buy-border); }}
.badge.strong-buy {{ background: var(--strong-buy-bg); color: var(--strong-buy); border-color: var(--strong-buy-border); }}
.badge.warn {{ background: var(--warn-bg); color: var(--warn); border-color: var(--warn-border); }}
.badge.wait {{ background: var(--surface-2); color: var(--muted); border-color: var(--border); }}
.badge.risk {{ background: var(--risk-bg); color: var(--risk); border-color: var(--risk-border); }}
.badge.neutral {{ background: var(--neutral-bg); color: var(--accent); border-color: var(--neutral-border); }}
.badge.cool {{ background: var(--warn-bg); color: var(--warn); border-color: var(--warn-border); }}

.hero-mult {{
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin: 4px 0 8px;
  flex-wrap: wrap;
}}
.mult-big {{
  font-size: 2.3rem;
  font-weight: 800;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}}
.mult-big.strong-buy {{ color: var(--strong-buy); }}
.mult-big.buy {{ color: var(--buy); }}
.mult-big.neutral {{ color: var(--accent); }}
.mult-big.cool {{ color: var(--warn); }}

.verdict-text {{
  font-size: 0.98rem;
  font-weight: 600;
  margin: 6px 0 10px;
}}
.plain-list, .signal-list {{
  margin: 6px 0 0;
  padding-left: 18px;
  font-size: 0.9rem;
}}
.plain-list li, .signal-list li {{ margin-bottom: 4px; }}
.callout {{
  padding: 10px 12px;
  border-radius: 10px;
  font-size: 0.88rem;
  border: 1px solid var(--border);
  background: var(--surface-2);
}}
.callout.warn {{ background: var(--warn-bg); border-color: var(--warn-border); }}
.callout.buy {{ background: var(--buy-bg); border-color: var(--buy-border); }}

.kv-strip {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
  gap: 10px;
  margin-top: 12px;
}}
.kv {{
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 8px 10px;
}}
.kv-label {{ font-size: 0.75rem; color: var(--muted); }}
.kv-val {{ font-size: 0.92rem; font-weight: 600; font-variant-numeric: tabular-nums; margin-top: 2px; }}

/* Drawdown gauge */
.dd-gauge-wrap {{
  position: relative;
  padding: 26px 0 42px;
}}
.dd-track {{
  position: relative;
  height: 12px;
  border-radius: 999px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  overflow: hidden;
}}
.dd-fill {{
  height: 100%;
  background: linear-gradient(90deg, #60a5fa, #0d9488 55%, #047857);
  border-radius: 999px;
}}
.dd-pin {{
  position: absolute;
  top: 2px;
  transform: translateX(-50%);
  font-size: 0.78rem;
  font-weight: 700;
  color: var(--text);
  white-space: nowrap;
}}
.tier-mark {{
  position: absolute;
  top: 26px;
  transform: translateX(-50%);
  text-align: center;
}}
.tier-tick {{
  display: block;
  width: 2px;
  height: 14px;
  margin: 0 auto 4px;
  background: var(--muted);
  opacity: 0.65;
}}
.tier-mark.reached .tier-tick {{ background: var(--buy); opacity: 1; }}
.tier-label {{
  display: block;
  font-size: 0.73rem;
  color: var(--muted);
  line-height: 1.25;
  white-space: nowrap;
}}
.tier-mark.reached .tier-label {{ color: var(--text); font-weight: 600; }}

/* Charts */
.range-btns {{
  display: inline-flex;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 2px;
  gap: 2px;
}}
.range-btns button {{
  border: none;
  background: transparent;
  color: var(--muted);
  font-size: 0.8rem;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
}}
.range-btns button.active {{
  background: var(--surface);
  color: var(--text);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08);
}}
.legend {{
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 0.78rem;
  color: var(--muted);
  margin-bottom: 6px;
}}
.legend-item {{ display: inline-flex; align-items: center; gap: 5px; }}
.swatch {{ width: 12px; height: 3px; border-radius: 2px; display: inline-block; }}
.swatch.dashed {{ background: none !important; border-top: 2px dashed; height: 0; }}
.chart-box {{
  position: relative;
  width: 100%;
}}
.chart-box svg {{
  display: block;
  width: 100%;
  height: auto;
  overflow: visible;
}}
.tooltip {{
  position: absolute;
  pointer-events: none;
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 0.78rem;
  line-height: 1.45;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.16);
  z-index: 10;
  display: none;
  min-width: 170px;
  font-variant-numeric: tabular-nums;
}}

/* Tables */
.table-wrap {{ overflow-x: auto; }}
table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.86rem;
}}
th, td {{
  padding: 8px 10px;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}}
th {{
  color: var(--muted);
  font-weight: 600;
  font-size: 0.78rem;
  text-align: left;
  background: var(--surface-2);
}}
th.num {{ text-align: right; }}
th.center {{ text-align: center; }}
tr.signal-row {{ background: var(--buy-bg); }}
.sig-pill {{
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  background: var(--buy-bg);
  color: var(--buy);
  border: 1px solid var(--buy-border);
}}
.dot-tag {{
  display: inline-block;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 0.72rem;
  background: var(--warn-bg);
  color: var(--warn);
  border: 1px solid var(--warn-border);
}}

/* Similar history bars */
.win-cell {{ display: flex; align-items: center; gap: 8px; min-width: 110px; }}
.win-bar {{
  flex: 1;
  height: 7px;
  background: var(--surface-2);
  border-radius: 999px;
  overflow: hidden;
  border: 1px solid var(--border);
}}
.win-bar span {{ display: block; height: 100%; background: var(--buy); border-radius: 999px; }}
.range-col {{ min-width: 240px; }}
.range-wrap {{ display: flex; align-items: center; gap: 8px; }}
.range-track {{
  position: relative;
  flex: 1;
  height: 10px;
  background: var(--surface-2);
  border-radius: 999px;
  border: 1px solid var(--border);
}}
.range-zero {{
  position: absolute;
  left: 50%;
  top: -3px;
  bottom: -3px;
  width: 1.5px;
  background: var(--muted);
  opacity: 0.6;
}}
.range-span {{
  position: absolute;
  top: 1px;
  bottom: 1px;
  background: rgba(37, 99, 235, 0.28);
  border-radius: 999px;
}}
.range-med {{
  position: absolute;
  top: 50%;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--accent);
  transform: translate(-50%, -50%);
}}

.pro-con-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}}
.box-pro {{
  background: var(--buy-bg);
  border: 1px solid var(--buy-border);
  border-radius: 10px;
  padding: 12px 14px;
}}
.box-con {{
  background: var(--risk-bg);
  border: 1px solid var(--risk-border);
  border-radius: 10px;
  padding: 12px 14px;
}}
.box-pro h3, .box-con h3 {{
  margin: 0 0 6px;
  font-size: 0.88rem;
}}
.box-pro h3 {{ color: var(--buy); }}
.box-con h3 {{ color: var(--risk); }}

.footer {{
  margin-top: 22px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-size: 0.82rem;
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}}
@media (max-width: 780px) {{
  .grid-2, .pro-con-grid {{ grid-template-columns: 1fr; }}
  .wrap {{ padding: 14px 12px 32px; }}
  .price-main {{ font-size: 1.4rem; }}
}}
</style>
</head>
<body>
<div class="wrap">
  <header class="topbar">
    <div class="title-group">
      <h1>TWII 加權指數投資儀表板 {intraday_badge}</h1>
      <div class="subtitle">
        資料日期 {_esc(meta['as_of'])} · 週K {_esc(weekly['week_date'])} · 只買不賣（0050 / 006208）
      </div>
    </div>
    <div class="price-strip">
      <div>
        <div class="price-main">{daily['close']:,.2f}</div>
        <div class="price-chgs">
          <span>日 <strong class="{_chg_class(daily['chg'])}">{_fmt_pct(daily['chg'], 2)}</strong></span>
          <span>週 <strong class="{_chg_class(weekly['chg'])}">{_fmt_pct(weekly['chg'], 2)}</strong></span>
          {f"<span>月 <strong class='{_chg_class(monthly['month_chg'])}'>{_fmt_pct(monthly['month_chg'], 1)}</strong></span>" if monthly['has_stats'] else ""}
        </div>
      </div>
      <button class="theme-btn" id="themeToggle" type="button">深色模式</button>
    </div>
  </header>

  <!-- 1. 頂部決策卡片：本月倍數 + 今日買點 -->
  <section class="grid-2">
    <div class="card">
      <div class="card-head">
        <h2 class="card-title">本月正式投入倍數（{_esc(monthly['month_label'])}）</h2>
        <span class="badge {mult_tone}">週線規則</span>
      </div>
      <div class="hero-mult">
        <span class="mult-big {mult_tone}">{mult_str}</span>
        <span class="muted">{_esc(monthly['basis'])}</span>
      </div>
      <ul class="plain-list">{reasons_html}</ul>
      <div class="callout" style="margin-top:12px">
        <strong>操作建議：</strong>{_esc(weekly['action'])}
      </div>
      {latest_diff_html}
    </div>

    <div class="card">
      <div class="card-head">
        <h2 class="card-title">今日買進判斷</h2>
        <span class="badge {daily_tone}">{_esc(daily_badge)}</span>
      </div>
      <div class="verdict-text">{_esc(daily['verdict'])}</div>
      {signals_html}
      <div class="kv-strip">
        <div class="kv">
          <div class="kv-label">{_esc(daily['base_label'])}</div>
          <div class="kv-val">{daily['base']:,.0f}（<span class="{_chg_class(daily['vs_base'])}">{_fmt_pct(daily['vs_base'], 1)}</span>）</div>
        </div>
        <div class="kv">
          <div class="kv-label">近 {daily['low_days']} 日最低收盤</div>
          <div class="kv-val">{daily['low_n']:,.0f}</div>
        </div>
        <div class="kv">
          <div class="kv-label">本月剩餘交易日</div>
          <div class="kv-val">約 {daily['days_left']} 天</div>
        </div>
      </div>
    </div>
  </section>

  <!-- 2. 回檔進度與下一個觸發點 -->
  <section class="card">
    <div class="card-head">
      <h2 class="card-title">回檔位置與下一個觸發點</h2>
      <span class="muted" style="font-size:0.86rem">
        52 週高點 <strong>{weekly['high_52w']:,.2f}</strong> · 目前回檔 <strong>{weekly['drawdown']:.1%}</strong>
      </span>
    </div>
    <div class="dd-gauge-wrap">
      <div class="dd-pin" style="left:{dd_fill:.2f}%">目前 {weekly['drawdown']:.1%}</div>
      <div class="dd-track"><div class="dd-fill" style="width:{dd_fill:.2f}%"></div></div>
      {tier_markers_html}
    </div>
    <ul class="plain-list">{triggers_html}</ul>
  </section>

  <!-- 3. 週線走勢與週 KD 互動圖 -->
  <section class="card">
    <div class="card-head">
      <h2 class="card-title">週線走勢與技術指標</h2>
      <div class="range-btns" id="rangeBtns">
        <button type="button" data-weeks="52">1 年</button>
        <button type="button" data-weeks="104" class="active">2 年</button>
        <button type="button" data-weeks="260">5 年</button>
      </div>
    </div>
    <div class="legend">
      <span class="legend-item"><span class="swatch" style="background:#2563eb"></span>收盤</span>
      <span class="legend-item"><span class="swatch" style="background:#f59e0b"></span>{weekly['ma_weeks'][0]}週均線</span>
      <span class="legend-item"><span class="swatch" style="background:#a855f7"></span>{weekly['ma_weeks'][1]}週均線</span>
      <span class="legend-item"><span class="swatch" style="background:#0d9488"></span>{weekly['ma_weeks'][2]}週均線</span>
      <span class="legend-item"><span class="swatch dashed" style="border-color:#94a3b8"></span>52週高點</span>
      {('<span class="legend-item"><span class="swatch dashed" style="border-color:#059669"></span>下一加碼價</span>' if weekly['next_down_price'] else '')}
    </div>
    <div class="chart-box" id="weeklyChartBox">
      <svg id="weeklySvg" viewBox="0 0 1000 390" preserveAspectRatio="xMidYMid meet"></svg>
      <div class="tooltip" id="weeklyTooltip"></div>
    </div>
    <div class="kv-strip">
      <div class="kv">
        <div class="kv-label">{weekly['ma_weeks'][0]} / {weekly['ma_weeks'][1]} / {weekly['ma_weeks'][2]} 週均線</div>
        <div class="kv-val">{weekly['ma13']:,.0f} / {weekly['ma26']:,.0f} / {weekly['ma52']:,.0f}</div>
      </div>
      <div class="kv">
        <div class="kv-label">週 Stoch({weekly['stoch_label']})</div>
        <div class="kv-val">K {weekly['k']:.2f} / D {weekly['d']:.2f}</div>
      </div>
      <div class="kv">
        <div class="kv-label">週 MACD({weekly['macd_label']})</div>
        <div class="kv-val">DIF {weekly['macd']:.1f} / Sig {weekly['macd_signal']:.1f} / Hist {weekly['macd_hist']:.1f}</div>
      </div>
    </div>
  </section>

  <!-- 4. 偏多與風險 + 月線大方向 -->
  <section class="grid-2">
    <div class="card">
      <div class="card-head">
        <h2 class="card-title">目前偏多因素與風險提醒</h2>
      </div>
      <div class="pro-con-grid">
        <div class="box-pro">
          <h3>偏多因素</h3>
          <ul class="plain-list">{pros_html}</ul>
        </div>
        <div class="box-con">
          <h3>風險提醒</h3>
          <ul class="plain-list">{cons_html}</ul>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <h2 class="card-title">月線大方向</h2>
        {month_bull_badge}
      </div>
      <p style="margin:4px 0 12px;font-size:0.93rem">{_esc(monthly['trend_text'])}</p>
      <div class="callout">
        月線僅供大方向判讀，<strong>不影響</strong>每月投入倍數。
      </div>
    </div>
  </section>

  <!-- 5. 近 12 個月倍數紀錄 -->
  <section class="card">
    <div class="card-head">
      <h2 class="card-title">近 12 個月倍數紀錄</h2>
      <span class="muted" style="font-size:0.86rem">{_md_bold(history['summary'])}</span>
    </div>
    <div class="chart-box" id="histChartBox">
      <svg id="histSvg" viewBox="0 0 1000 200" preserveAspectRatio="xMidYMid meet"></svg>
      <div class="tooltip" id="histTooltip"></div>
    </div>
  </section>

  <!-- 6. 本月交易日與低價訊號 -->
  <section class="card">
    <div class="card-head">
      <h2 class="card-title">本月交易日與低價訊號（{_esc(monthly['month_label'])}）</h2>
      <span class="muted" style="font-size:0.85rem">{monthly_summary}</span>
    </div>
    <div class="chart-box" id="dailyChartBox" style="margin-bottom:12px">
      <svg id="dailySvg" viewBox="0 0 1000 165" preserveAspectRatio="xMidYMid meet"></svg>
      <div class="tooltip" id="dailyTooltip"></div>
    </div>
    <p class="muted" style="font-size:0.8rem;margin:0 0 8px">
      低價訊號（任一成立）：日 K &lt; {daily['kd_oversold']}、收盤創近 {daily['low_days']} 日新低、比月初低 {daily['dip_pct']:.0%} 以上
    </p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>日期</th>
            <th class="num">收盤</th>
            <th class="num">漲跌</th>
            <th class="num">日K</th>
            <th class="num">比月初</th>
            <th class="center">{daily['low_days']}日新低</th>
            <th class="center">低價訊號</th>
          </tr>
        </thead>
        <tbody>{month_rows_html}</tbody>
      </table>
    </div>
  </section>

  <!-- 7. 歷史類似情況統計 -->
  <section class="card">
    <div class="card-head">
      <h2 class="card-title">歷史類似情況統計</h2>
      <span class="muted" style="font-size:0.85rem">
        {_esc(similar['cond'])}（2000 年以來，約 <strong>{similar['episodes']}</strong> 段獨立行情）
      </span>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>期間</th>
            <th class="num">樣本週數</th>
            <th>上漲機率</th>
            <th class="num">中位數</th>
            <th>最差 ～ 最好（藍點為中位數）</th>
          </tr>
        </thead>
        <tbody>{similar_body_html}</tbody>
      </table>
    </div>
    <p class="muted" style="font-size:0.8rem;margin:10px 0 0">
      同一段行情的連續週會重複計入樣本週數，實際獨立事件以「段」數為準。
    </p>
  </section>

  <footer class="footer">
    <span>以 0050 / 006208 等追蹤大盤 ETF 執行。加權指數不含股息，ETF 實際報酬較高。</span>
    <span>僅供個人研究參考，非投資建議。</span>
  </footer>
</div>

<script id="twii-data" type="application/json">{chart_json}</script>
<script>
(function() {{
  const DATA = JSON.parse(document.getElementById("twii-data").textContent);
  const NS = "http://www.w3.org/2000/svg";
  const fmtNum = (v, d = 0) => v == null ? "—" : Number(v).toLocaleString("en-US", {{ minimumFractionDigits: d, maximumFractionDigits: d }});
  const fmtPct = (v, d = 1) => v == null ? "—" : (v >= 0 ? "+" : "") + (v * 100).toFixed(d) + "%";

  function el(tag, attrs, parent) {{
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {{}})) node.setAttribute(k, v);
    if (parent) parent.appendChild(node);
    return node;
  }}

  function cssVar(name) {{
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }}

  // 主題切換
  const toggleBtn = document.getElementById("themeToggle");
  function applyTheme(t) {{
    document.documentElement.setAttribute("data-theme", t);
    toggleBtn.textContent = t === "dark" ? "淺色模式" : "深色模式";
    renderAllCharts();
  }}
  const savedTheme = localStorage.getItem("twii-theme") ||
    (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  toggleBtn.addEventListener("click", () => {{
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    localStorage.setItem("twii-theme", next);
    applyTheme(next);
  }});

  let currentWeeks = 104;
  document.querySelectorAll("#rangeBtns button").forEach(btn => {{
    btn.addEventListener("click", () => {{
      document.querySelectorAll("#rangeBtns button").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      currentWeeks = Number(btn.dataset.weeks);
      renderWeekly();
    }});
  }});

  function positionTip(box, tip, clientX, clientY) {{
    const rect = box.getBoundingClientRect();
    let x = clientX - rect.left + 14;
    let y = clientY - rect.top - 12;
    tip.style.display = "block";
    if (x + tip.offsetWidth > rect.width - 8) x = clientX - rect.left - tip.offsetWidth - 14;
    if (x < 4) x = 4;
    if (y + tip.offsetHeight > rect.height) y = rect.height - tip.offsetHeight - 4;
    if (y < 4) y = 4;
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  }}

  // 1) 週線走勢 + 週 KD 圖
  function renderWeekly() {{
    const svg = document.getElementById("weeklySvg");
    const box = document.getElementById("weeklyChartBox");
    const tip = document.getElementById("weeklyTooltip");
    svg.innerHTML = "";
    const pts = DATA.weekly.slice(-currentWeeks);
    if (pts.length < 2) return;

    const W = 1000, H1 = 250, GAP = 24, H2 = 96;
    const padL = 62, padR = 18, padT = 14;
    const plotW = W - padL - padR;
    const gridCol = cssVar("--grid");
    const mutedCol = cssVar("--muted");

    const vals = [];
    pts.forEach(p => {{
      [p.c, p.ma13, p.ma26, p.ma52].forEach(v => {{ if (v != null) vals.push(v); }});
    }});
    if (DATA.high_52w) vals.push(DATA.high_52w);
    if (DATA.next_down_price && DATA.next_down_price > Math.min(...vals) * 0.75) vals.push(DATA.next_down_price);
    let yMin = Math.min(...vals), yMax = Math.max(...vals);
    const yPad = (yMax - yMin) * 0.08 || 100;
    yMin -= yPad; yMax += yPad;

    const xOf = i => padL + (i / (pts.length - 1)) * plotW;
    const yOf = v => padT + (1 - (v - yMin) / (yMax - yMin)) * (H1 - padT - 12);

    // 水平格線
    for (let k = 0; k <= 4; k++) {{
      const v = yMin + (yMax - yMin) * k / 4;
      const y = yOf(v);
      el("line", {{ x1: padL, y1: y, x2: W - padR, y2: y, stroke: gridCol, "stroke-width": 1 }}, svg);
      const t = el("text", {{ x: padL - 8, y: y + 4, "text-anchor": "end", fill: mutedCol, "font-size": 11 }}, svg);
      t.textContent = fmtNum(v, 0);
    }}

    // 參考線：52週高點 & 下一加碼價
    if (DATA.high_52w != null) {{
      const y = yOf(DATA.high_52w);
      el("line", {{ x1: padL, y1: y, x2: W - padR, y2: y, stroke: "#94a3b8", "stroke-width": 1.2, "stroke-dasharray": "5 4" }}, svg);
      const lbl = el("text", {{ x: W - padR - 4, y: y - 4, "text-anchor": "end", fill: "#94a3b8", "font-size": 10.5 }}, svg);
      lbl.textContent = "52W高 " + fmtNum(DATA.high_52w, 0);
    }}
    if (DATA.next_down_price != null && DATA.next_down_price >= yMin && DATA.next_down_price <= yMax) {{
      const y = yOf(DATA.next_down_price);
      el("line", {{ x1: padL, y1: y, x2: W - padR, y2: y, stroke: "#059669", "stroke-width": 1.2, "stroke-dasharray": "5 4" }}, svg);
      const lbl = el("text", {{ x: W - padR - 4, y: y - 4, "text-anchor": "end", fill: "#059669", "font-size": 10.5 }}, svg);
      lbl.textContent = "下一加碼 " + fmtNum(DATA.next_down_price, 0);
    }}

    const makePath = key => {{
      let d = "";
      pts.forEach((p, i) => {{
        if (p[key] == null) return;
        d += (d ? "L" : "M") + xOf(i).toFixed(1) + "," + yOf(p[key]).toFixed(1);
      }});
      return d;
    }};

    // 收盤面積填色
    const areaD = makePath("c") + `L${{xOf(pts.length - 1).toFixed(1)}},${{(H1 - 12).toFixed(1)}}L${{xOf(0).toFixed(1)}},${{(H1 - 12).toFixed(1)}}Z`;
    const defs = el("defs", {{}}, svg);
    const grad = el("linearGradient", {{ id: "closeGrad", x1: "0", y1: "0", x2: "0", y2: "1" }}, defs);
    el("stop", {{ offset: "0%", "stop-color": "#2563eb", "stop-opacity": "0.18" }}, grad);
    el("stop", {{ offset: "100%", "stop-color": "#2563eb", "stop-opacity": "0.0" }}, grad);
    el("path", {{ d: areaD, fill: "url(#closeGrad)" }}, svg);

    // 均線與收盤線
    [
      ["ma52", "#0d9488", 1.4],
      ["ma26", "#a855f7", 1.3],
      ["ma13", "#f59e0b", 1.3],
      ["c", "#2563eb", 2.1],
    ].forEach(([k, col, sw]) => {{
      const d = makePath(k);
      if (d) el("path", {{ d, fill: "none", stroke: col, "stroke-width": sw }}, svg);
    }});

    // 下方週 KD 子圖
    const kdTop = H1 + GAP;
    const kdH = H2;
    const yKD = v => kdTop + (1 - v / 100) * kdH;
    const ob = DATA.kd_overbought, os = DATA.kd_oversold;
    el("rect", {{ x: padL, y: yKD(100), width: plotW, height: yKD(ob) - yKD(100), fill: "rgba(225, 29, 72, 0.08)" }}, svg);
    el("rect", {{ x: padL, y: yKD(os), width: plotW, height: yKD(0) - yKD(os), fill: "rgba(13, 148, 136, 0.10)" }}, svg);
    [0, os, 50, ob, 100].forEach(v => {{
      const y = yKD(v);
      el("line", {{ x1: padL, y1: y, x2: W - padR, y2: y, stroke: gridCol, "stroke-width": 1, "stroke-dasharray": (v === os || v === ob) ? "3 3" : "" }}, svg);
      if (v === os || v === ob || v === 50) {{
        const t = el("text", {{ x: padL - 8, y: y + 3.5, "text-anchor": "end", fill: mutedCol, "font-size": 10.5 }}, svg);
        t.textContent = v;
      }}
    }});
    const kdTitle = el("text", {{ x: padL + 4, y: kdTop - 6, fill: mutedCol, "font-size": 11 }}, svg);
    kdTitle.textContent = "週 KD（藍 K / 橘 D）";

    const makeKD = key => {{
      let d = "";
      pts.forEach((p, i) => {{
        if (p[key] == null) return;
        d += (d ? "L" : "M") + xOf(i).toFixed(1) + "," + yKD(p[key]).toFixed(1);
      }});
      return d;
    }};
    el("path", {{ d: makeKD("d"), fill: "none", stroke: "#f97316", "stroke-width": 1.3 }}, svg);
    el("path", {{ d: makeKD("k"), fill: "none", stroke: "#2563eb", "stroke-width": 1.6 }}, svg);

    // X 軸日期標籤
    const step = Math.max(1, Math.floor(pts.length / 6));
    for (let i = 0; i < pts.length; i += step) {{
      const t = el("text", {{ x: xOf(i), y: kdTop + kdH + 16, "text-anchor": "middle", fill: mutedCol, "font-size": 10.5 }}, svg);
      t.textContent = pts[i].t.slice(0, 7);
    }}

    // 互動十字線
    const hoverLine = el("line", {{ x1: 0, y1: padT, x2: 0, y2: kdTop + kdH, stroke: mutedCol, "stroke-width": 1, "stroke-dasharray": "3 3", display: "none" }}, svg);
    const dotC = el("circle", {{ r: 4, fill: "#2563eb", stroke: "#fff", "stroke-width": 1.5, display: "none" }}, svg);
    const dotK = el("circle", {{ r: 3.5, fill: "#2563eb", stroke: "#fff", "stroke-width": 1.2, display: "none" }}, svg);

    const overlay = el("rect", {{ x: padL, y: padT, width: plotW, height: kdTop + kdH - padT, fill: "transparent", style: "cursor:crosshair" }}, svg);
    overlay.addEventListener("mousemove", e => {{
      const rect = svg.getBoundingClientRect();
      const sx = (e.clientX - rect.left) / rect.width * W;
      const idx = Math.max(0, Math.min(pts.length - 1, Math.round((sx - padL) / plotW * (pts.length - 1))));
      const p = pts[idx];
      const cx = xOf(idx);
      hoverLine.setAttribute("x1", cx); hoverLine.setAttribute("x2", cx); hoverLine.setAttribute("display", "");
      dotC.setAttribute("cx", cx); dotC.setAttribute("cy", yOf(p.c)); dotC.setAttribute("display", "");
      if (p.k != null) {{ dotK.setAttribute("cx", cx); dotK.setAttribute("cy", yKD(p.k)); dotK.setAttribute("display", ""); }}
      tip.innerHTML =
        `<div><strong>${{p.t}}</strong></div>` +
        `<div>收盤：<strong>${{fmtNum(p.c, 2)}}</strong>（回檔 ${{(p.dd * 100).toFixed(1)}}%）</div>` +
        `<div>均線：${{fmtNum(p.ma13)}} / ${{fmtNum(p.ma26)}} / ${{fmtNum(p.ma52)}}</div>` +
        `<div>週 KD：K ${{p.k != null ? p.k.toFixed(1) : "—"}} / D ${{p.d != null ? p.d.toFixed(1) : "—"}}</div>` +
        `<div>MACD Hist：${{p.mh != null ? p.mh.toFixed(1) : "—"}}</div>`;
      positionTip(box, tip, e.clientX, e.clientY);
    }});
    overlay.addEventListener("mouseleave", () => {{
      hoverLine.setAttribute("display", "none");
      dotC.setAttribute("display", "none");
      dotK.setAttribute("display", "none");
      tip.style.display = "none";
    }});
  }}

  // 2) 近 12 個月倍數長條圖
  function renderHistory() {{
    const svg = document.getElementById("histSvg");
    const box = document.getElementById("histChartBox");
    const tip = document.getElementById("histTooltip");
    svg.innerHTML = "";
    const items = DATA.history;
    if (!items.length) return;

    const W = 1000, H = 200, padL = 44, padR = 16, padT = 24, padB = 30;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const maxM = Math.max(3.5, ...items.map(x => x.m + 0.5));
    const yOf = v => padT + (1 - v / maxM) * plotH;
    const gridCol = cssVar("--grid"), mutedCol = cssVar("--muted");

    [0, 1, 2, 3].filter(v => v <= maxM).forEach(v => {{
      const y = yOf(v);
      el("line", {{
        x1: padL, y1: y, x2: W - padR, y2: y,
        stroke: v === 1 ? "#64748b" : gridCol,
        "stroke-width": v === 1 ? 1.4 : 1,
        "stroke-dasharray": v === 1 ? "5 4" : ""
      }}, svg);
      const t = el("text", {{ x: padL - 8, y: y + 4, "text-anchor": "end", fill: mutedCol, "font-size": 11 }}, svg);
      t.textContent = v + "x";
    }});

    const slot = plotW / items.length;
    const barW = Math.min(46, slot * 0.56);
    items.forEach((it, i) => {{
      const cx = padL + slot * (i + 0.5);
      const y = yOf(it.m);
      const h = yOf(0) - y;
      const color = it.m >= 2.5 ? "#047857" : it.m > 1 ? "#0d9488" : it.m < 1 ? "#f59e0b" : "#3b82f6";
      const rect = el("rect", {{ x: cx - barW / 2, y, width: barW, height: h, rx: 6, fill: color, style: "cursor:pointer" }}, svg);
      const valTxt = el("text", {{ x: cx, y: y - 6, "text-anchor": "middle", fill: cssVar("--text"), "font-size": 12, "font-weight": 700 }}, svg);
      valTxt.textContent = it.m + "x";
      const lbl = el("text", {{ x: cx, y: H - 10, "text-anchor": "middle", fill: mutedCol, "font-size": 11 }}, svg);
      lbl.textContent = it.label;

      rect.addEventListener("mousemove", e => {{
        const diff = it.m - 1;
        const desc = diff > 0 ? `加碼 +${{diff}} 份` : diff < 0 ? `減碼 ${{diff}} 份` : "正常 1 份";
        tip.innerHTML = `<strong>${{it.ym}}</strong><div>投入倍數：<strong>${{it.m}}x</strong>（${{desc}}）</div>`;
        positionTip(box, tip, e.clientX, e.clientY);
      }});
      rect.addEventListener("mouseleave", () => {{ tip.style.display = "none"; }});
    }});
  }}

  // 3) 本月每日走勢與低價買點標記
  function renderDaily() {{
    const svg = document.getElementById("dailySvg");
    const box = document.getElementById("dailyChartBox");
    const tip = document.getElementById("dailyTooltip");
    svg.innerHTML = "";
    const pts = DATA.month_days;
    if (!pts.length) {{
      box.style.display = "none";
      return;
    }}
    const W = 1000, H = 165, padL = 62, padR = 20, padT = 18, padB = 28;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const vals = pts.map(p => p.c);
    if (DATA.month_base) vals.push(DATA.month_base);
    let yMin = Math.min(...vals), yMax = Math.max(...vals);
    const yPad = (yMax - yMin) * 0.18 || 50;
    yMin -= yPad; yMax += yPad;

    const xOf = i => pts.length === 1 ? padL + plotW / 2 : padL + (i / (pts.length - 1)) * plotW;
    const yOf = v => padT + (1 - (v - yMin) / (yMax - yMin)) * plotH;
    const gridCol = cssVar("--grid"), mutedCol = cssVar("--muted");

    for (let k = 0; k <= 2; k++) {{
      const v = yMin + (yMax - yMin) * k / 2;
      const y = yOf(v);
      el("line", {{ x1: padL, y1: y, x2: W - padR, y2: y, stroke: gridCol, "stroke-width": 1 }}, svg);
      const t = el("text", {{ x: padL - 8, y: y + 4, "text-anchor": "end", fill: mutedCol, "font-size": 11 }}, svg);
      t.textContent = fmtNum(v, 0);
    }}
    if (DATA.month_base) {{
      const y = yOf(DATA.month_base);
      el("line", {{ x1: padL, y1: y, x2: W - padR, y2: y, stroke: "#94a3b8", "stroke-width": 1.1, "stroke-dasharray": "4 4" }}, svg);
      const lbl = el("text", {{ x: W - padR - 4, y: y - 4, "text-anchor": "end", fill: "#94a3b8", "font-size": 10.5 }}, svg);
      lbl.textContent = "月初基準 " + fmtNum(DATA.month_base, 0);
    }}

    if (pts.length > 1) {{
      const d = pts.map((p, i) => (i ? "L" : "M") + xOf(i).toFixed(1) + "," + yOf(p.c).toFixed(1)).join("");
      el("path", {{ d, fill: "none", stroke: "#2563eb", "stroke-width": 2 }}, svg);
    }}

    const labelStep = Math.max(1, Math.ceil(pts.length / 8));
    pts.forEach((p, i) => {{
      const cx = xOf(i), cy = yOf(p.c);
      const dot = el("circle", {{
        cx, cy,
        r: p.sig ? 6 : 4,
        fill: p.sig ? "#0d9488" : "#2563eb",
        stroke: "#ffffff",
        "stroke-width": 1.8,
        style: "cursor:pointer"
      }}, svg);
      if (i % labelStep === 0 || i === pts.length - 1) {{
        const t = el("text", {{ x: cx, y: H - 8, "text-anchor": "middle", fill: mutedCol, "font-size": 10.5 }}, svg);
        t.textContent = p.t.slice(5);
      }}
      dot.addEventListener("mousemove", e => {{
        tip.innerHTML =
          `<strong>${{p.t}}</strong> ${{p.sig ? '<span style="color:#0d9488;font-weight:700">✓ 低價訊號</span>' : ''}}` +
          `<div>收盤：<strong>${{fmtNum(p.c, 0)}}</strong>（${{fmtPct(p.chg, 2)}}）</div>` +
          `<div>日 K：${{p.k.toFixed(0)}} · 比月初：${{fmtPct(p.vs, 1)}}</div>`;
        positionTip(box, tip, e.clientX, e.clientY);
      }});
      dot.addEventListener("mouseleave", () => {{ tip.style.display = "none"; }});
    }});
  }}

  function renderAllCharts() {{
    renderWeekly();
    renderHistory();
    renderDaily();
  }}

  applyTheme(savedTheme);
}})();
</script>
</body>
</html>
"""
