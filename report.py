"""TWII 投資儀表板：更新資料、計算指標並產生單一視覺化報告 docs/index.html。

用法：uv run report.py [--no-update]
"""
import sys
from pathlib import Path

import pandas as pd

from twii import analysis, config, dashboard, data, indicators, strategy

OUT_PATH = Path(__file__).parent / "docs" / "index.html"
WEEKLY_CHART_WEEKS = 260  # 週線圖最多保留約 5 年資料供切換檢視


def _num(val, digits=2):
    if pd.isna(val):
        return None
    return round(float(val), digits)


def _hist_summary(hist):
    """近 12 個月累計多投 / 少投份數與連續加碼月數。"""
    extra = sum(m - 1 for _, m in hist)
    streak = 0
    for _, m in reversed(hist):
        if m <= 1:
            break
        streak += 1
    if extra > 0:
        text = f"比正常定期定額**多投 {extra:g} 份**（1x = 1 份），需要額外準備這麼多資金"
    elif extra < 0:
        text = f"比正常定期定額**少投 {-extra:g} 份**（1x = 1 份），過熱減碼省下的錢可留給加碼"
    else:
        text = "與正常定期定額持平"
    return text + (f"；目前已連續加碼 {streak} 個月。" if streak else "。")


def build_payload(get):
    """抓／讀日、週、月線資料，組裝儀表板所需的全部結構化數據。"""
    ddf = indicators.add_all(get("D"))
    wdf = indicators.add_all(get("W"))
    mdf = indicators.add_all(get("M"))

    now = pd.Timestamp.now(tz="Asia/Taipei").tz_localize(None)
    drow, dprev = ddf.iloc[-1], ddf.iloc[-2]
    day = drow.name
    intraday = day.date() == now.date() and now.time() < pd.Timestamp("13:30").time()
    dchg = float(drow["close"] / dprev["close"] - 1)

    wrow, wprev = wdf.iloc[-1], wdf.iloc[-2]
    wchg = float(wrow["close"] / wprev["close"] - 1)
    latest_mult, _ = strategy.multiplier(wrow, wprev)
    action, pros, cons = strategy.assess(wrow, wprev, latest_mult)

    # 本月正式倍數（以本月第一週判斷，與回測一致）
    hist = analysis.multiplier_history(wdf)
    cur = day.to_period("M")
    in_month = wdf[wdf.index.to_period("M") == cur]
    if not in_month.empty:
        first = in_month.index[0]
        i = wdf.index.get_loc(first)
        formal_mult, formal_reasons = strategy.multiplier(wdf.iloc[i], wdf.iloc[i - 1])
        basis = f"以 {first.date()} 當週判斷"
    else:
        formal_mult, formal_reasons = latest_mult, strategy.multiplier(wrow, wprev)[1]
        basis = f"暫以跨月週 {wdf.index[-1].date()} 判斷，本月第一週開始後改以第一週為準"
        hist = (hist + [(cur, formal_mult)])[-len(hist):]

    # 今日買進判斷（不影響倍數）
    signals, base, base_label = analysis.buy_signals(ddf, day)
    low_n = float(ddf["close"].iloc[-config.DAILY_LOW_DAYS:].min())
    days_left = len(pd.bdate_range(day + pd.Timedelta(days=1), day + pd.offsets.MonthEnd(0)))
    if signals:
        verdict = "今天相對低價，可以買進本月份額"
        if formal_mult > 1:
            verdict += "（加碼月建議分次買，今天先買一部分）"
        status_tone, status_badge = "buy", "相對低價 · 可買進"
    elif days_left <= config.MONTH_END_BUY_DAYS:
        verdict = f"本月只剩約 {days_left} 個交易日，還沒買的話就照常買進，不要再等"
        status_tone, status_badge = "warn", "月底將至 · 照常買進"
    else:
        verdict = (f"今天沒有明顯低價，可以再觀察；本月還剩約 {days_left} 個交易日，"
                   f"最後 {config.MONTH_END_BUY_DAYS} 個交易日還沒遇到低價就照常買進")
        status_tone, status_badge = "wait", "暫時觀察"

    # 回檔分級與下一個加碼價位
    high_52w = float(wrow["high_52w"])
    dd_tiers = [
        {"dd": float(dd), "mult": float(m), "price": float(high_52w * (1 - dd))}
        for dd, m in sorted(config.DRAWDOWN_TIERS)
    ]
    below_prices = [t["price"] for t in dd_tiers if t["price"] < float(wrow["close"])]
    next_down_price = max(below_prices) if below_prices else None

    # 歷史類似情況
    cond, stats, episodes = analysis.similar_history(wdf)
    similar_rows = [
        {
            "period": str(s["期間"]),
            "samples": int(s["樣本週數"]),
            "win_rate": float(s["上漲機率"]),
            "median": float(s["中位數"]),
            "worst": float(s["最差"]),
            "best": float(s["最好"]),
        }
        for _, s in stats.iterrows()
    ]

    # 月線大方向
    trend_text, trend_bull = analysis.monthly_trend(mdf)

    # 本月每日統計與訊號
    cdays = ddf[ddf.index.to_period("M") == cur]
    prev_days = ddf[ddf.index.to_period("M") < cur]
    pct = ddf["close"].pct_change()
    month_days = []
    month_chart_days = []
    has_stats = not cdays.empty and not prev_days.empty
    month_base = None
    if has_stats:
        cclose = float(cdays["close"].iloc[-1])
        month_chg = float(cclose / prev_days["close"].iloc[-1] - 1)
        month_high = float(cdays["high"].max())
        month_low = float(cdays["low"].min())
        low_day = cdays["close"].idxmin()
        min_close = float(cdays["close"].min())
        min_close_date = str(low_day.date())
        month_base = float(cdays["close"].iloc[0]) if len(cdays) > 1 else float(prev_days["close"].iloc[-1])
        for ts in cdays.index:
            k, vs, low = analysis.signal_values(ddf, ts)[:3]
            sig = bool(analysis.is_signal(k, vs, low))
            cval = float(ddf.loc[ts, "close"])
            chg_v = float(pct[ts]) if pd.notna(pct[ts]) else 0.0
            month_days.append({
                "date": str(ts.date()),
                "close": cval,
                "chg": chg_v,
                "k": float(k),
                "vs_base": float(vs),
                "new_low": bool(low),
                "is_signal": sig,
            })
            month_chart_days.append({
                "t": str(ts.date()),
                "c": round(cval, 2),
                "chg": round(chg_v, 4),
                "k": round(float(k), 1),
                "vs": round(float(vs), 4),
                "sig": sig,
            })
    else:
        cclose = month_chg = month_high = month_low = min_close = 0.0
        min_close_date = ""

    # 週線圖表資料（最近約 5 年）
    wslice = wdf.iloc[-WEEKLY_CHART_WEEKS:]
    ma13_col, ma26_col, ma52_col = [f"ma{w}" for w in config.MA_WEEKS]
    weekly_pts = [
        {
            "t": str(ts.date()),
            "c": _num(r["close"], 2),
            "dd": _num(r["drawdown"], 4),
            "ma13": _num(r[ma13_col], 1),
            "ma26": _num(r[ma26_col], 1),
            "ma52": _num(r[ma52_col], 1),
            "k": _num(r["k"], 1),
            "d": _num(r["d"], 1),
            "mh": _num(r["macd_hist"], 1),
        }
        for ts, r in wslice.iterrows()
    ]

    hist_chart = [
        {"ym": f"{p.year}-{p.month:02d}", "label": f"{p.month}月", "m": float(m)}
        for p, m in hist
    ]

    return {
        "meta": {
            "as_of": str(day.date()),
            "intraday": intraday,
        },
        "daily": {
            "close": float(drow["close"]),
            "chg": dchg,
            "base": float(base),
            "base_label": base_label,
            "vs_base": float(drow["close"] / base - 1),
            "low_n": low_n,
            "low_days": config.DAILY_LOW_DAYS,
            "kd_oversold": config.KD_OVERSOLD,
            "dip_pct": config.DAILY_DIP_FROM_MONTH,
            "days_left": days_left,
            "signals": signals,
            "verdict": verdict,
            "status_tone": status_tone,
            "status_badge": status_badge,
        },
        "weekly": {
            "week_date": str(wrow.name.date()),
            "close": float(wrow["close"]),
            "chg": wchg,
            "high_52w": high_52w,
            "drawdown": float(wrow["drawdown"]),
            "ma_weeks": list(config.MA_WEEKS),
            "ma13": float(wrow[ma13_col]),
            "ma26": float(wrow[ma26_col]),
            "ma52": float(wrow[ma52_col]),
            "k": float(wrow["k"]),
            "d": float(wrow["d"]),
            "macd": float(wrow["macd"]),
            "macd_signal": float(wrow["macd_signal"]),
            "macd_hist": float(wrow["macd_hist"]),
            "stoch_label": f"{config.STOCH_K},{config.STOCH_SMOOTH},{config.STOCH_D}",
            "macd_label": f"{config.MACD_FAST},{config.MACD_SLOW},{config.MACD_SIGNAL}",
            "action": action,
            "pros": pros,
            "cons": cons,
            "dd_tiers": dd_tiers,
            "next_down_price": next_down_price,
            "triggers": analysis.triggers(wdf),
        },
        "monthly": {
            "month_label": f"{cur.year}-{cur.month:02d}",
            "formal_mult": float(formal_mult),
            "formal_reasons": formal_reasons,
            "basis": basis,
            "latest_mult": float(latest_mult),
            "trend_text": trend_text,
            "trend_bull": bool(trend_bull),
            "has_stats": has_stats,
            "close": cclose,
            "month_chg": month_chg,
            "month_high": month_high,
            "month_low": month_low,
            "min_close": min_close,
            "min_close_date": min_close_date,
            "days": month_days,
        },
        "history": {
            "summary": _hist_summary(hist),
        },
        "similar": {
            "cond": cond,
            "episodes": int(episodes),
            "rows": similar_rows,
        },
        "charts": {
            "weekly": weekly_pts,
            "high_52w": round(high_52w, 2),
            "next_down_price": round(next_down_price, 2) if next_down_price else None,
            "kd_oversold": config.KD_OVERSOLD,
            "kd_overbought": config.KD_OVERBOUGHT,
            "history": hist_chart,
            "month_days": month_chart_days,
            "month_base": round(month_base, 2) if month_base else None,
        },
    }


def generate(get, out_path=OUT_PATH):
    payload = build_payload(get)
    html_text = dashboard.render(payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_text, encoding="utf-8")

    m = payload["meta"]
    d = payload["daily"]
    w = payload["weekly"]
    mo = payload["monthly"]
    print(f"TWII 儀表板 ({m['as_of']}{'，盤中' if m['intraday'] else ''})")
    print(f"收盤：{d['close']:,.2f}（日 {d['chg']:+.2%} / 週 {w['chg']:+.2%}），回檔 {w['drawdown']:.1%}")
    print(f"本月正式倍數：{mo['formal_mult']:g}x（{mo['basis']}）")
    print(f"今日判斷：{d['verdict']}")
    print(f"已存檔：{out_path}")
    return out_path


def main():
    unknown = [a for a in sys.argv[1:] if a != "--no-update"]
    if unknown:
        sys.exit("用法：uv run report.py [--no-update]")
    get = data.load if "--no-update" in sys.argv else (lambda r: data.update(r)[0])
    generate(get)


if __name__ == "__main__":
    main()
