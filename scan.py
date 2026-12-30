#!/usr/bin/env python3
"""只读备用扫描: EMA13/55/144/169 隧道回踩, 严格8/8。
口径与交易工作台一致: 回踩近3根、止损距离0.6%-3%、A股只做多、加密多空。
只生成 candidates_8of8.json, 不下单、不发邮件、不含持仓/账户信息。"""
import json, time, urllib.request
from datetime import datetime, timezone, timedelta

BJ = timezone(timedelta(hours=8))
CRYPTO = ["BTC","ETH","SOL","XRP","DOGE","ADA","AVAX","LINK","LTC","BCH",
          "DOT","NEAR","ATOM","APT","ARB","OP","INJ","SUI","PEPE","BNB","TRX"]
ASHARE = [("sh000001","上证指数"),("sz399001","深证成指"),("sz399006","创业板指"),
          ("sh000688","科创50"),("sh000300","沪深300"),("sh000905","中证500"),
          ("sh000016","上证50"),("sh510300","沪深300ETF"),("sh510500","中证500ETF"),
          ("sh510050","上证50ETF"),("sz159915","创业板ETF"),("sh588000","科创50ETF"),
          ("sh512100","中证1000ETF")]

def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))

def ema(vals, n):
    k = 2 / (n + 1); out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out

def indicators(rows):
    c = [r[3] for r in rows]
    e = {n: ema(c, n) for n in (13, 55, 144, 169)}
    # RSI14 (Wilder平滑, alpha=1/14) 与 ATR14, 与工作台脚本一致
    gains, losses, trs = [], [], []
    for i in range(1, len(rows)):
        d = c[i] - c[i-1]
        gains.append(max(d, 0)); losses.append(max(-d, 0))
        trs.append(max(rows[i][1]-rows[i][2], abs(rows[i][1]-c[i-1]), abs(rows[i][2]-c[i-1])))
    def smooth(vals):
        out = [vals[0]]
        for v in vals[1:]:
            out.append(v/14 + out[-1]*13/14)
        return out
    g, l, atr = smooth(gains), smooth(losses), smooth(trs)
    rsi = 100 - 100/(1 + g[-1]/l[-1]) if l[-1] else 100.0
    return e, rsi, atr[-1]

def judge(rows, allow_short, slope_lookback):
    """rows: [(o,h,l,c),...] 已收盘K线。返回评分明细。"""
    e, rsi, atr = indicators(rows)
    i = len(rows) - 1
    o, h, l, c = rows[i]; ph, pl = rows[i-1][1], rows[i-1][2]
    e13, e55, e144, e169 = e[13][i], e[55][i], e[144][i], e[169][i]
    top, bot = max(e144, e169), min(e144, e169)
    slope = e144 - e[144][i - slope_lookback]
    results = []
    for side in (["long", "short"] if allow_short else ["long"]):
        s = 1 if side == "long" else -1
        if s == 1:
            cond = [
                e13 > e55 > e144 > e169,
                slope > 0,
                c > top,
                min(r[2] for r in rows[i-2:i+1]) <= max(e13, e55) * 1.002,
                sum(1 for j in range(i-2, i+1) if rows[j][3] < e[55][j]) < 2,
                c > o and c > e13 and c > ph and c <= e13 + 1.5 * atr,
                45 <= rsi <= 68,
            ]
            swing = min(r[2] for r in rows[i-9:i+1])
            stop = swing - 0.2 * atr
            if abs(c - top) / c <= 0.01:
                stop = min(stop, e169 - 0.3 * atr)
        else:
            cond = [
                e13 < e55 < e144 < e169,
                slope < 0,
                c < bot,
                max(r[1] for r in rows[i-2:i+1]) >= min(e13, e55) * 0.998,
                sum(1 for j in range(i-2, i+1) if rows[j][3] > e[55][j]) < 2,
                c < o and c < e13 and c < pl and c >= e13 - 1.5 * atr,
                32 <= rsi <= 55,
            ]
            swing = max(r[1] for r in rows[i-9:i+1])
            stop = swing + 0.2 * atr
            if abs(c - bot) / c <= 0.01:
                stop = max(stop, e169 + 0.3 * atr)
        dist = abs(c - stop)
        cond.append(0.006 <= dist / c <= 0.03)
        results.append({"side": side, "score": sum(cond), "close": c,
                        "rsi": round(rsi, 1), "stop": stop,
                        "stop_pct": round(dist / c * 100, 2),
                        "tp1": c + s * 2 * dist, "tp2": c + s * 3.5 * dist})
    return max(results, key=lambda r: r["score"])

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
      "Accept": "application/json"}

def fetch_crypto(sym):
    # 主源OKX(与工作台一致), 失败切Gate.io备用并标注来源
    try:
        rows, after = [], int(time.time() * 1000)
        for _ in range(4):
            d = get_json(f"https://www.okx.com/api/v5/market/history-candles"
                         f"?instId={sym}-USDT-SWAP&bar=4H&limit=100&after={after}", UA)
            data = d.get("data") or []
            if not data:
                break
            rows += data
            after = int(data[-1][0])
            time.sleep(0.15)
        rows = [r for r in rows if r[8] == "1"]  # 只用已收盘
        rows.sort(key=lambda r: int(r[0]))
        if len(rows) < 200:
            raise ValueError("OKX K线不足")
        candles = [(float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in rows]
        last_close = datetime.fromtimestamp(int(rows[-1][0])/1000, BJ) + timedelta(hours=4)
        return candles, last_close, "OKX"
    except Exception:
        data = get_json("https://api.gateio.ws/api/v4/futures/usdt/candlesticks"
                        f"?contract={sym}_USDT&interval=4h&limit=400", UA)
        now_ts = int(time.time())
        rows = [r for r in data if int(r["t"]) + 4*3600 <= now_ts]  # 只用已收盘
        rows.sort(key=lambda r: int(r["t"]))
        candles = [(float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in rows]
        last_close = datetime.fromtimestamp(int(rows[-1]["t"]), BJ) + timedelta(hours=4)
        return candles, last_close, "Gate.io备用"

def fetch_ashare(code):
    rows = get_json("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
                    f"CN_MarketData.getKLineData?symbol={code}&scale=240&ma=no&datalen=400",
                    {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"})
    candles = [(float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]))
               for r in rows]
    return candles, str(rows[-1]["day"])[:10]

def scan():
    now = datetime.now(BJ)
    out = {"updated_at": now.strftime("%Y-%m-%d %H:%M:%S") + " 北京时间",
           "note": "只读备用看板: 严格8/8才算正式信号, 7/8只观察。不含持仓/账户, 不下单。",
           "crypto": [], "ashare": [], "errors": []}
    for sym in CRYPTO:
        try:
            candles, last_close, source = fetch_crypto(sym)
            if len(candles) < 200:
                raise ValueError(f"K线不足{len(candles)}")
            r = judge(candles, allow_short=True, slope_lookback=6)
            stale = (now - last_close) > timedelta(hours=5)
            out["crypto"].append({"symbol": sym, "candle_close": last_close.strftime("%m-%d %H:%M"),
                                  "stale": stale, "source": source, **r})
        except Exception as ex:
            out["errors"].append(f"{sym}: {ex}")
        time.sleep(0.2)
    today = now.strftime("%Y-%m-%d")
    for code, name in ASHARE:
        try:
            candles, last_day = fetch_ashare(code)
            if len(candles) < 200:
                raise ValueError(f"K线不足{len(candles)}")
            r = judge(candles, allow_short=False, slope_lookback=5)
            # 休市守卫: 工作日15:10后最新日K不是今天 = 休市/过期, 不算正式信号
            stale = now.weekday() < 5 and now.hour >= 15 and last_day != today
            out["ashare"].append({"symbol": name, "code": code, "candle_close": last_day,
                                  "stale": stale, **r})
        except Exception as ex:
            out["errors"].append(f"{name}: {ex}")
        time.sleep(0.3)
    for key in ("crypto", "ashare"):
        out[key].sort(key=lambda r: -r["score"])
    return out

if __name__ == "__main__":
    data = scan()
    with open("candidates_8of8.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    for key in ("crypto", "ashare"):
        sig = [r for r in data[key] if r["score"] == 8 and not r["stale"]]
        warn = [r for r in data[key] if r["score"] == 7]
        print(key, "扫描", len(data[key]), "正式8/8", len(sig),
              [r["symbol"] for r in sig], "预警7/8", len(warn))
    print("errors:", data["errors"])
