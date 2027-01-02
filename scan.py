#!/usr/bin/env python3
"""只读备用扫描: EMA13/55/144/169 隧道回踩, 严格8/8。
口径与交易工作台一致: 回踩近3根、止损距离0.6%-3%、A股只做多、加密/美股/外盘期货/国内期货多空。
生成 candidates_8of8.json; 新正式8/8(仅加密+A股)可用 Gmail SMTP 发邮件提醒。
不下单、不含持仓/账户信息。邮件凭据只读环境变量, 无密钥时跳过不报错。"""
import json, os, smtplib, threading, time, urllib.request, urllib.parse
from email.message import EmailMessage
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

BJ = timezone(timedelta(hours=8))
CRYPTO = ["BTC","ETH","SOL","XRP","DOGE","ADA","AVAX","LINK","LTC","BCH",
          "DOT","NEAR","ATOM","APT","ARB","OP","INJ","SUI","PEPE","BNB","TRX"]
ASHARE = [("sh000001","上证指数"),("sz399001","深证成指"),("sz399006","创业板指"),
          ("sh000688","科创50"),("sh000300","沪深300"),("sh000905","中证500"),
          ("sh000016","上证50"),("sh510300","沪深300ETF"),("sh510500","中证500ETF"),
          ("sh510050","上证50ETF"),("sz159915","创业板ETF"),("sh588000","科创50ETF"),
          ("sh512100","中证1000ETF")]
# 沪深300成分过滤后261只, 与工作台A股池一致(261+7指数+6ETF=274)
ASHARE_STOCKS = [
    ("sz000001","平安银行"), ("sz000063","中兴通讯"), ("sz000100","TCL科技"), ("sz000157","中联重科"),
    ("sz000166","申万宏源"), ("sz000301","东方盛虹"), ("sz000333","美的集团"), ("sz000338","潍柴动力"),
    ("sz000408","藏格矿业"), ("sz000425","徐工机械"), ("sz000538","云南白药"), ("sz000568","泸州老窖"),
    ("sz000617","中油资本"), ("sz000625","长安汽车"), ("sz000630","铜陵有色"), ("sz000651","格力电器"),
    ("sz000657","中钨高新"), ("sz000708","中信特钢"), ("sz000725","京东方A"), ("sz000768","中航西飞"),
    ("sz000776","广发证券"), ("sz000807","云铝股份"), ("sz000858","五 粮 液"), ("sz000895","双汇发展"),
    ("sz000938","紫光股份"), ("sz000958","电投产融"), ("sz000963","华东医药"), ("sz000975","山金国际"),
    ("sz000977","浪潮信息"), ("sz000988","华工科技"), ("sz001965","招商公路"), ("sz001979","招商蛇口"),
    ("sz002001","新和成"), ("sz002008","大族激光"), ("sz002027","分众传媒"), ("sz002028","思源电气"),
    ("sz002049","紫光国微"), ("sz002050","三花智控"), ("sz002074","国轩高科"), ("sz002080","中材科技"),
    ("sz002128","电投能源"), ("sz002142","宁波银行"), ("sz002156","通富微电"), ("sz002179","中航光电"),
    ("sz002202","金风科技"), ("sz002230","科大讯飞"), ("sz002236","大华股份"), ("sz002241","歌尔股份"),
    ("sz002281","光迅科技"), ("sz002294","信立泰"), ("sz002304","洋河股份"), ("sz002311","海大集团"),
    ("sz002352","顺丰控股"), ("sz002353","杰瑞股份"), ("sz002371","北方华创"), ("sz002379","宏桥控股"),
    ("sz002384","东山精密"), ("sz002415","海康威视"), ("sz002422","科伦药业"), ("sz002460","赣锋锂业"),
    ("sz002463","沪电股份"), ("sz002466","天齐锂业"), ("sz002475","立讯精密"), ("sz002493","荣盛石化"),
    ("sz002532","天山铝业"), ("sz002558","巨人网络"), ("sz002594","比亚迪"), ("sz002600","领益智造"),
    ("sz002602","世纪华通"), ("sz002625","光启技术"), ("sz002648","卫星化学"), ("sz002709","天赐材料"),
    ("sz002714","牧原股份"), ("sz002736","国信证券"), ("sz002837","英维克"), ("sz002916","深南电路"),
    ("sz002920","德赛西威"), ("sz002938","鹏鼎控股"), ("sz003816","中国广核"), ("sz300014","亿纬锂能"),
    ("sz300015","爱尔眼科"), ("sz300033","同花顺"), ("sz300059","东方财富"), ("sz300124","汇川技术"),
    ("sz300274","阳光电源"), ("sz300308","中际旭创"), ("sz300316","晶盛机电"), ("sz300394","天孚通信"),
    ("sz300408","三环集团"), ("sz300418","昆仑万维"), ("sz300433","蓝思科技"), ("sz300442","润泽科技"),
    ("sz300450","先导智能"), ("sz300476","胜宏科技"), ("sz300498","温氏股份"), ("sz300502","新易盛"),
    ("sz300604","长川科技"), ("sz300661","圣邦股份"), ("sz300750","宁德时代"), ("sz300760","迈瑞医疗"),
    ("sz300803","指南针"), ("sz300857","协创数据"), ("sz300866","安克创新"), ("sz300999","金龙鱼"),
    ("sz302132","中航成飞"), ("sh600000","浦发银行"), ("sh600009","上海机场"), ("sh600010","包钢股份"),
    ("sh600011","华能国际"), ("sh600015","华夏银行"), ("sh600016","民生银行"), ("sh600018","上港集团"),
    ("sh600019","宝钢股份"), ("sh600023","浙能电力"), ("sh600025","华能水电"), ("sh600026","中远海能"),
    ("sh600027","华电国际"), ("sh600028","中国石化"), ("sh600029","南方航空"), ("sh600030","中信证券"),
    ("sh600031","三一重工"), ("sh600036","招商银行"), ("sh600039","四川路桥"), ("sh600048","保利发展"),
    ("sh600050","中国联通"), ("sh600066","宇通客车"), ("sh600089","特变电工"), ("sh600104","上汽集团"),
    ("sh600111","北方稀土"), ("sh600115","中国东航"), ("sh600118","中国卫星"), ("sh600150","中国船舶"),
    ("sh600160","巨化股份"), ("sh600176","中国巨石"), ("sh600183","生益科技"), ("sh600188","兖矿能源"),
    ("sh600196","复星医药"), ("sh600219","南山铝业"), ("sh600221","海航控股"), ("sh600233","圆通速递"),
    ("sh600236","桂冠电力"), ("sh600276","恒瑞医药"), ("sh600309","万华化学"), ("sh600346","恒力石化"),
    ("sh600362","江西铜业"), ("sh600372","中航机载"), ("sh600406","国电南瑞"), ("sh600415","小商品城"),
    ("sh600426","华鲁恒升"), ("sh600436","片仔癀"), ("sh600438","通威股份"), ("sh600460","士兰微"),
    ("sh600482","中国动力"), ("sh600489","中金黄金"), ("sh600519","贵州茅台"), ("sh600522","中天科技"),
    ("sh600547","山东黄金"), ("sh600549","厦门钨业"), ("sh600584","长电科技"), ("sh600585","海螺水泥"),
    ("sh600660","福耀玻璃"), ("sh600674","川投能源"), ("sh600690","海尔智家"), ("sh600741","华域汽车"),
    ("sh600760","中航沈飞"), ("sh600795","国电电力"), ("sh600803","新奥股份"), ("sh600809","山西汾酒"),
    ("sh600875","东方电气"), ("sh600886","国投电力"), ("sh600887","伊利股份"), ("sh600893","航发动力"),
    ("sh600900","长江电力"), ("sh600919","江苏银行"), ("sh600926","杭州银行"), ("sh600958","东方证券"),
    ("sh600989","宝丰能源"), ("sh600999","招商证券"), ("sh601006","大秦铁路"), ("sh601009","南京银行"),
    ("sh601012","隆基绿能"), ("sh601018","宁波港"), ("sh601066","中信建投"), ("sh601077","渝农商行"),
    ("sh601088","中国神华"), ("sh601100","恒立液压"), ("sh601111","中国国航"), ("sh601127","赛力斯"),
    ("sh601138","工业富联"), ("sh601166","兴业银行"), ("sh601168","西部矿业"), ("sh601169","北京银行"),
    ("sh601186","中国铁建"), ("sh601211","国泰海通"), ("sh601225","陕西煤业"), ("sh601229","上海银行"),
    ("sh601238","广汽集团"), ("sh601288","农业银行"), ("sh601318","中国平安"), ("sh601319","中国人保"),
    ("sh601328","交通银行"), ("sh601336","新华保险"), ("sh601360","三六零"), ("sh601377","兴业证券"),
    ("sh601390","中国中铁"), ("sh601398","工商银行"), ("sh601456","国联民生"), ("sh601600","中国铝业"),
    ("sh601601","中国太保"), ("sh601618","中国中冶"), ("sh601628","中国人寿"), ("sh601633","长城汽车"),
    ("sh601658","邮储银行"), ("sh601668","中国建筑"), ("sh601669","中国电建"), ("sh601688","华泰证券"),
    ("sh601689","拓普集团"), ("sh601698","中国卫通"), ("sh601727","上海电气"), ("sh601766","中国中车"),
    ("sh601788","光大证券"), ("sh601800","中国交建"), ("sh601816","京沪高铁"), ("sh601818","光大银行"),
    ("sh601838","成都银行"), ("sh601857","中国石油"), ("sh601869","长飞光纤"), ("sh601872","招商轮船"),
    ("sh601877","正泰电器"), ("sh601881","中国银河"), ("sh601888","中国中免"), ("sh601898","中煤能源"),
    ("sh601899","紫金矿业"), ("sh601901","方正证券"), ("sh601916","浙商银行"), ("sh601919","中远海控"),
    ("sh601939","建设银行"), ("sh601985","中国核电"), ("sh601988","中国银行"), ("sh601995","中金公司"),
    ("sh601998","中信银行"), ("sh603019","中科曙光"), ("sh603228","景旺电子"), ("sh603256","宏和科技"),
    ("sh603259","药明康德"), ("sh603260","合盛硅业"), ("sh603288","海天味业"), ("sh603501","豪威集团"),
    ("sh603799","华友钴业"), ("sh603893","瑞芯微"), ("sh603986","兆易创新"), ("sh603993","洛阳钼业"),
    ("sh688008","澜起科技"), ("sh688012","中微公司"), ("sh688036","传音控股"), ("sh688111","金山办公"),
    ("sh688126","沪硅产业"), ("sh688256","寒武纪"), ("sh688396","华润微"), ("sh688521","芯原股份"),
    ("sh688981","中芯国际"),
]
ASHARE_ALL = ASHARE_STOCKS + ASHARE
# A股龙头股扫描: 73只/30行业, 与龙头空间同名单; 70只已在274全池, 另补中国移动/中国海油/万科A
LEADERS = [
    ("sz002027","分众传媒","传媒"), ("sh601318","中国平安","保险"), ("sh601601","中国太保","保险"),
    ("sh601628","中国人寿","保险"), ("sh600150","中国船舶","军工"), ("sh600760","中航沈飞","军工"),
    ("sh600893","航发动力","军工"), ("sz300498","温氏股份","农业"), ("sh600030","中信证券","券商"),
    ("sh601688","华泰证券","券商"), ("sz300059","东方财富","券商"), ("sh600309","万华化学","化工"),
    ("sh600346","恒力石化","化工"), ("sh600276","恒瑞医药","医药"), ("sh600436","片仔癀","医药"),
    ("sh603259","药明康德","医药"), ("sz300760","迈瑞医疗","医药"), ("sh603501","豪威集团","半导体"),
    ("sh688256","寒武纪","半导体"), ("sh688981","中芯国际","半导体"), ("sz002371","北方华创","半导体"),
    ("sh600048","保利发展","地产链"), ("sh600585","海螺水泥","地产链"), ("sh601668","中国建筑","地产链"),
    ("sz000002","万科A","地产链"), ("sh600690","海尔智家","家电"), ("sz000333","美的集团","家电"),
    ("sz000651","格力电器","家电"), ("sh601012","隆基绿能","新能源"), ("sz300274","阳光电源","新能源"),
    ("sz300750","宁德时代","新能源"), ("sh600547","山东黄金","有色"), ("sh601899","紫金矿业","有色"),
    ("sh603993","洛阳钼业","有色"), ("sh600031","三一重工","机械"), ("sz000425","徐工机械","机械"),
    ("sz300124","汇川技术","机械"), ("sh601127","赛力斯","汽车"), ("sh601633","长城汽车","汽车"),
    ("sz002594","比亚迪","汽车"), ("sh601888","中国中免","消费"), ("sh601138","工业富联","消费电子"),
    ("sz002241","歌尔股份","消费电子"), ("sz002475","立讯精密","消费电子"), ("sh601088","中国神华","煤炭"),
    ("sh601225","陕西煤业","煤炭"), ("sz002352","顺丰控股","物流"), ("sh600011","华能国际","电力"),
    ("sh600900","长江电力","电力"), ("sh601985","中国核电","电力"), ("sh600089","特变电工","电网设备"),
    ("sh600406","国电南瑞","电网设备"), ("sh600519","贵州茅台","白酒"), ("sh600809","山西汾酒","白酒"),
    ("sz000858","五粮液","白酒"), ("sh600938","中国海油","石油石化"), ("sh601857","中国石油","石油石化"),
    ("sh601111","中国国航","航空"), ("sh601919","中远海控","航运"), ("sh688111","金山办公","软件"),
    ("sz002230","科大讯飞","软件"), ("sh600941","中国移动","通信"), ("sz000063","中兴通讯","通信"),
    ("sh600019","宝钢股份","钢铁"), ("sh600036","招商银行","银行"), ("sh601166","兴业银行","银行"),
    ("sh601288","农业银行","银行"), ("sh601398","工商银行","银行"), ("sh601939","建设银行","银行"),
    ("sz002466","天齐锂业","锂电"), ("sh600887","伊利股份","食品"), ("sh603288","海天味业","食品"),
    ("sz002714","牧原股份","食品"),
]
LEADER_INDUSTRY = {c: ind for c, _, ind in LEADERS}
ASHARE_EXTRA = [(c, n) for c, n, _ in LEADERS if c not in {x for x, _ in ASHARE_ALL}]


# 热点板块: 池内261只+龙头补充3只按行业分组(自算, 不依赖外部板块接口)
# 板块涨幅=池内成分股当日涨跌幅均值, 成交额=池内成分股成交额合计; 只作优先参考, 不改8/8判定
SECTOR_GROUPS = {
 "银行":"sz000001 sz002142 sh600000 sh600015 sh600016 sh600036 sh600919 sh600926 sh601009 sh601077 sh601166 sh601169 sh601229 sh601288 sh601328 sh601398 sh601658 sh601818 sh601838 sh601916 sh601939 sh601988 sh601998",
 "券商":"sz000166 sz000776 sz002736 sz300059 sh600030 sh600958 sh600999 sh601066 sh601211 sh601377 sh601456 sh601688 sh601788 sh601881 sh601901 sh601995",
 "保险":"sh601318 sh601319 sh601336 sh601601 sh601628",
 "白酒":"sz000568 sz000858 sz002304 sh600519 sh600809",
 "食品":"sz000895 sz002714 sh600887 sh603288 sz300999",
 "农业":"sz002311 sz300498",
 "医药":"sz000538 sz000963 sz002001 sz002294 sz002422 sz300015 sz300760 sh600196 sh600276 sh600436 sh603259",
 "半导体":"sz002049 sz002156 sz002371 sz300316 sz300604 sz300661 sh600460 sh600584 sh603501 sh603893 sh603986 sh688008 sh688012 sh688126 sh688256 sh688396 sh688521 sh688981",
 "消费电子":"sz000100 sz000725 sz002236 sz002241 sz002384 sz002415 sz002463 sz002475 sz002600 sz002916 sz002938 sz300408 sz300433 sz300476 sz300857 sz300866 sh600183 sh601138 sh603228 sh603256 sh688036",
 "通信":"sz000988 sz000063 sz000938 sz002281 sz300308 sz300394 sz300442 sz300502 sh600050 sh600522 sh600941 sh601869",
 "软件":"sz000977 sz002230 sz300033 sz300418 sz300803 sh601360 sh603019 sh688111",
 "传媒":"sz002027 sz002558 sz002602",
 "新能源":"sz002202 sz300274 sh600438 sh601012",
 "锂电":"sz002074 sz002460 sz002466 sz002709 sz300014 sz300450 sz300750",
 "汽车":"sz000625 sz002594 sz002920 sh600066 sh600104 sh600660 sh600741 sh601127 sh601238 sh601633 sh601689",
 "家电":"sz000333 sz000651 sz002050 sh600690",
 "电力":"sz000958 sz002128 sz003816 sh600011 sh600023 sh600025 sh600027 sh600236 sh600674 sh600795 sh600886 sh600900 sh601985",
 "电网设备":"sz002028 sh600089 sh600406 sh600875 sh601727 sh601877",
 "煤炭":"sh600188 sh601088 sh601225 sh601898",
 "石油石化":"sz000617 sh600028 sh600803 sh600938 sh601857",
 "有色":"sz000408 sz000630 sz000657 sz000807 sz000975 sz002379 sz002532 sh600111 sh600219 sh600362 sh600489 sh600547 sh600549 sh601168 sh601600 sh601899 sh603799 sh603993",
 "钢铁":"sz000708 sh600010 sh600019",
 "化工":"sz000301 sz002080 sz002493 sz002648 sh600160 sh600176 sh600309 sh600346 sh600426 sh600989 sh603260",
 "机械":"sz002837 sz000157 sz000338 sz000425 sz002008 sz002353 sz300124 sh600031 sh601100 sh601766",
 "军工":"sz000768 sz002179 sz002625 sz302132 sh600118 sh600150 sh600372 sh600482 sh600760 sh600893 sh601698",
 "地产链":"sz001979 sz000002 sh600039 sh600048 sh600585 sh601186 sh601390 sh601618 sh601668 sh601669 sh601800",
 "交通航运":"sz001965 sh600009 sh600018 sh600026 sh601006 sh601018 sh601816 sh601872 sh601919",
 "航空":"sh600029 sh600115 sh600221 sh601111",
 "物流":"sz002352 sh600233",
 "消费":"sh600415 sh601888",
}
SECTOR = {c: name for name, codes in SECTOR_GROUPS.items() for c in codes.split()}

def compute_sectors(realtime, name_of):
    """用新浪实时涨跌/成交额自算板块排名。返回(板块列表, 日期)。
    热点=涨幅前5且均值>0的板块。无实时数据返回([], None), 页面不显示板块区。"""
    agg = {}
    date = None
    for code, sector in SECTOR.items():
        rt = realtime.get(code)
        if not rt or not rt.get("prev_close"):
            continue
        date = rt["date"]
        pct = (rt["price"] / rt["prev_close"] - 1) * 100
        a = agg.setdefault(sector, {"name": sector, "n": 0, "up": 0,
                                    "pct_sum": 0.0, "amount": 0.0,
                                    "top": None, "top_pct": -999})
        a["n"] += 1
        a["up"] += 1 if pct > 0 else 0
        a["pct_sum"] += pct
        a["amount"] += rt.get("amount") or 0
        if pct > a["top_pct"]:
            a["top_pct"] = pct
            a["top"] = name_of.get(code, code)
    rows = []
    for a in agg.values():
        if a["n"] < 2:
            continue
        rows.append({"name": a["name"], "n": a["n"], "up": a["up"],
                     "avg_pct": round(a["pct_sum"] / a["n"], 2),
                     "amount_yi": round(a["amount"] / 1e8, 1),
                     "top": a["top"], "top_pct": round(a["top_pct"], 2)})
    rows.sort(key=lambda r: -r["avg_pct"])
    for i, r in enumerate(rows):
        r["rank"] = i + 1
        r["hot"] = i < 5 and r["avg_pct"] > 0
    return rows, date

# 美股20/外盘期货8/国内期货21, 与工作台池一致(2026-12-31 getscan核对)
US = [("^NDX","纳斯达克100"),("^DJI","道琼斯"),("SPY","SPY"),("DIA","DIA"),("^GSPC","标普500"),
      ("NVDA","英伟达"),("MSFT","微软"),("AMZN","亚马逊"),("AAPL","苹果"),("QQQ","QQQ"),
      ("META","Meta"),("GOOGL","谷歌"),("AMD","AMD"),("TSLA","特斯拉"),("NFLX","奈飞"),
      ("AVGO","博通"),("COST","好市多"),("JPM","摩根大通"),("XOM","埃克森美孚"),("UNH","联合健康")]
FUTURES = [("GC=F","黄金期货"),("SI=F","白银期货"),("HG=F","铜期货"),("CL=F","原油期货"),
           ("NG=F","天然气期货"),("ZC=F","玉米期货"),("ZS=F","大豆期货"),("ZW=F","小麦期货")]
CNFUTURES = [("RB0","螺纹钢主力"),("HC0","热卷主力"),("I0","铁矿石主力"),("J0","焦炭主力"),
             ("JM0","焦煤主力"),("AU0","沪金主力"),("AG0","沪银主力"),("CU0","沪铜主力"),
             ("AL0","沪铝主力"),("SC0","原油主力"),("MA0","甲醇主力"),("TA0","PTA主力"),
             ("M0","豆粕主力"),("P0","棕榈油主力"),("SA0","纯碱主力"),("FG0","玻璃主力"),
             ("RU0","橡胶主力"),("IF0","沪深300股指主力"),("IC0","中证500股指主力"),
             ("IM0","中证1000股指主力"),("IH0","上证50股指主力")]

def get_json(url, headers=None, timeout=25):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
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
    # 副图序列(全历史算, 与工作台一致): RSI14逐根 + MACD(12,26,9), 柱=2*(DIF-DEA)
    rsi_series = [50.0] + [100 - 100/(1 + gg/ll) if ll else 100.0
                           for gg, ll in zip(g, l)]
    e12, e26 = ema(c, 12), ema(c, 26)
    dif = [a - b for a, b in zip(e12, e26)]
    dea = ema(dif, 9)
    macd = (dif, dea, [2 * (a - b) for a, b in zip(dif, dea)])
    return e, rsi, atr[-1], rsi_series, macd

def judge(rows, allow_short, slope_lookback):
    """rows: [(o,h,l,c),...] 已收盘K线。返回评分明细。"""
    e, rsi, atr, rsi_series, macd = indicators(rows)
    i = len(rows) - 1
    o, h, l, c = rows[i][:4]; ph, pl = rows[i-1][1], rows[i-1][2]
    e13, e55, e144, e169 = e[13][i], e[55][i], e[144][i], e[169][i]
    top, bot = max(e144, e169), min(e144, e169)
    slope = e144 - e[144][i - slope_lookback]
    results = []
    for side in (["long", "short"] if allow_short else ["long"]):
        s = 1 if side == "long" else -1
        # 八项与工作台一致(2027-01-02 ADA对账): 隧道外/快线排列/中线排列/
        # 隧道排列/回踩/触发K线 为结构6, RSI/止损距离为过滤2。
        # 隧道斜率/未连续破EMA55/不追价(1.5ATR)不在工作台八项内,
        # 保留为正式8/8的额外门槛(extra_ok), 只影响正式信号不影响预警列出。
        if s == 1:
            cond = [
                c > top,
                e13 > e55,
                e55 > top,
                e144 > e169,
                min(r[2] for r in rows[i-2:i+1]) <= max(e13, e55) * 1.002,
                c > o and c > e13 and c > ph,
                45 <= rsi <= 68,
            ]
            extra = [("隧道方向", slope > 0),
                     ("未破EMA55", sum(1 for j in range(i-2, i+1) if rows[j][3] < e[55][j]) < 2),
                     ("不追价", c <= e13 + 1.5 * atr)]
            swing = min(r[2] for r in rows[i-7:i+1])  # 与工作台一致: 近8根回踩低点
            stop = swing - 0.2 * atr
            if abs(c - top) / c <= 0.01:
                stop = min(stop, e169 - 0.3 * atr)
        else:
            cond = [
                c < bot,
                e13 < e55,
                e55 < bot,
                e144 < e169,
                max(r[1] for r in rows[i-2:i+1]) >= min(e13, e55) * 0.998,
                c < o and c < e13 and c < pl,
                32 <= rsi <= 55,
            ]
            extra = [("隧道方向", slope < 0),
                     ("未破EMA55", sum(1 for j in range(i-2, i+1) if rows[j][3] > e[55][j]) < 2),
                     ("不追价", c >= e13 - 1.5 * atr)]
            swing = max(r[1] for r in rows[i-7:i+1])  # 与工作台一致: 近8根回踩高点
            stop = swing + 0.2 * atr
            if abs(c - bot) / c <= 0.01:
                stop = max(stop, e169 + 0.3 * atr)
        dist = abs(c - stop)
        cond.append(0.006 <= dist / c <= 0.03)
        # 与工作台一致分组: 结构6项(cond0-5) + 过滤2项(RSI/止损距离)
        names = ["隧道外", "快线排列", "中线排列", "隧道排列", "回踩", "触发K线", "RSI", "止损距离"]
        extra_missing = [n for n, ok in extra if not ok]
        # 八项全齐但额外门槛(斜率/未破EMA55/不追价)未过: 不算正式8/8, 降为7/8预警并标明
        score = sum(cond)
        if score == 8 and extra_missing:
            score = 7
        trigger_price = max(e13, ph) if s == 1 else min(e13, pl)
        def g(x, n=6): return float(f"{x:.{n}g}")
        item = {"side": side, "score": score, "close": g(c),
                        "struct": sum(cond[:6]), "filt": sum(cond[6:]),
                        "missing": [names[j] for j, ok in enumerate(cond) if not ok]
                                   + (extra_missing if sum(cond) == 8 else []),
                        "only_trigger": (not cond[5]) and all(cond[j] for j in range(8) if j != 5),
                        "trigger_price": g(trigger_price),
                        "trigger_gap_pct": round(abs(trigger_price - c) / c * 100, 2),
                        "stop_ok": bool(cond[7]),
                        "rsi": round(rsi, 1), "stop": g(stop),
                        "stop_pct": round(dist / c * 100, 2),
                        "tp1": g(c + s * 2 * dist), "tp2": g(c + s * 3.5 * dist)}
        if item["score"] >= 6:
            # 预警口径与工作台一致: 6-7/8都列(止损超限靠过滤项标出, 不剔除)
            # 只给6/8及以上带最近120根K线(与工作台一致)并压精度, 控制JSON体积(看板加载慢)
            # 行=[开,高,低,收,EMA13,55,144,169,量,DIF,DEA,MACD柱,RSI]
            item["chart"] = [[g(rows[j][0]), g(rows[j][1]), g(rows[j][2]), g(rows[j][3]),
                              g(e[13][j]), g(e[55][j]), g(e[144][j]), g(e[169][j]),
                              g(rows[j][4], 3) if len(rows[j]) > 4 else 0,
                              g(macd[0][j], 4), g(macd[1][j], 4), g(macd[2][j], 4),
                              round(rsi_series[j], 1)]
                             for j in range(max(0, i - 119), i + 1)]
        results.append(item)
    return max(results, key=lambda r: (r["score"], r["struct"], r["filt"]))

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
        candles = [(float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])) for r in rows]
        last_close = datetime.fromtimestamp(int(rows[-1][0])/1000, BJ) + timedelta(hours=4)
        return candles, last_close, "OKX"
    except Exception:
        data = get_json("https://api.gateio.ws/api/v4/futures/usdt/candlesticks"
                        f"?contract={sym}_USDT&interval=4h&limit=400", UA)
        now_ts = int(time.time())
        rows = [r for r in data if int(r["t"]) + 4*3600 <= now_ts]  # 只用已收盘
        rows.sort(key=lambda r: int(r["t"]))
        candles = [(float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"]), float(r.get("v") or 0)) for r in rows]
        last_close = datetime.fromtimestamp(int(rows[-1]["t"]), BJ) + timedelta(hours=4)
        return candles, last_close, "Gate.io备用"

_THS_LOCK = threading.Lock()
_THS_LAST = [0.0]
def fetch_ashare_ths(code):
    """同花顺官方日K(不复权 adjust=none 锁死, 与工作台口径一致)。
    Key只读环境变量 HITHINK_FINANCE_API_KEY, 不写代码/日志/页面。无Key抛错走新浪备用。
    ETF(510/512/588/159开头)官方A股接口不认, 直接抛错走新浪。"""
    key = os.environ.get("HITHINK_FINANCE_API_KEY")
    if not key:
        raise ValueError("无同花顺Key")
    num = code[2:]
    if num[:3] in ("510", "512", "588", "159"):
        raise ValueError("ETF走新浪")
    thscode = num + (".SH" if code.startswith("sh") else ".SZ")
    end = int(time.time() * 1000)
    start = end - 700 * 86400 * 1000
    url = ("https://fuyao.aicubes.cn/api/a-share/prices/historical?"
           + urllib.parse.urlencode({"thscode": thscode, "start": start, "end": end,
                                     "interval": "1d", "adjust": "none"}))
    with _THS_LOCK:  # 官方接口对QPS敏感: 请求间隔至少0.25秒
        wait = 0.25 - (time.time() - _THS_LAST[0])
        if wait > 0:
            time.sleep(wait)
        _THS_LAST[0] = time.time()
    req = urllib.request.Request(url, headers={"X-api-key": key,
                                               "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        d = json.loads(resp.read().decode("utf-8", "ignore"))
    if d.get("code") != 0:
        raise ValueError(f"同花顺业务码{d.get('code')}")
    items = (d.get("data") or {}).get("item") or []
    now = datetime.now(BJ)
    rows = []
    for r in items:
        day = datetime.fromtimestamp(r["date_ms"] / 1000, BJ).strftime("%Y-%m-%d")
        # 盘中当日未收盘K不判定(口径不变): 工作日15:05前剔除当日根, 收盘拼K逻辑照旧
        if day == now.strftime("%Y-%m-%d") and now.weekday() < 5 \
                and (now.hour, now.minute) < (15, 5):
            continue
        rows.append((day, (float(r["open_price"]), float(r["high_price"]),
                           float(r["low_price"]), float(r["close_price"]),
                           float(r.get("volume") or 0))))
    rows = rows[-400:]  # 与新浪datalen=400一致, EMA种子口径不变
    if len(rows) < 200:
        raise ValueError(f"同花顺K线不足{len(rows)}")
    return [c for _, c in rows], rows[-1][0], "同花顺"

def fetch_ashare(code):
    try:
        return fetch_ashare_ths(code)
    except Exception:
        pass  # 无Key/失败/ETF: 回退新浪并标注来源
    rows = get_json("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
                    f"CN_MarketData.getKLineData?symbol={code}&scale=240&ma=no&datalen=400",
                    {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}, timeout=12)
    candles = [(float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]),
                float(r.get("volume") or 0)) for r in rows]
    return candles, str(rows[-1]["day"])[:10], "新浪备用"

def fetch_ashare_realtime(codes):
    """新浪实时行情批量取价。新浪日K接口盘中不发布当日K(实测09:50仍是昨日),
    故盘中用实时价拼今日盘中K展示; 收盘后日K未发布时用实时收盘价拼当日K判定。
    返回 {code: {date,time,open,high,low,price,prev_close}}; 失败返回{}不报错。"""
    out = {}
    hdr = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}
    for i in range(0, len(codes), 60):
        chunk = codes[i:i + 60]
        try:
            req = urllib.request.Request(
                "https://hq.sinajs.cn/list=" + ",".join(chunk), headers=hdr)
            with urllib.request.urlopen(req, timeout=15) as resp:
                text = resp.read().decode("gbk", "ignore")
        except Exception:
            continue
        for line in text.strip().splitlines():
            # var hq_str_sz000895="名称,今开,昨收,现价,最高,最低,...,日期,时间,00";
            try:
                code = line.split("hq_str_")[1].split("=")[0]
                f = line.split('"')[1].split(",")
                price = float(f[3])
                if price <= 0 or len(f) < 32:
                    continue
                out[code] = {"open": float(f[1]), "prev_close": float(f[2]),
                             "price": price, "high": float(f[4]),
                             "low": float(f[5]), "volume": float(f[8] or 0), "amount": float(f[9] or 0),
                             "date": f[30], "time": f[31]}
            except Exception:
                continue
    return out

NY = ZoneInfo("America/New_York")
def prev_weekday(d):
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d
def expected_us():
    n = datetime.now(NY)
    if n.weekday() < 5 and n.hour >= 17:
        return n.date()
    d = n.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d
def expected_futures():
    # Yahoo外盘日线到纽约午夜才收盘: 应有日期=纽约昨日(跳周末)
    d = datetime.now(NY).date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d
def fetch_yahoo(sym, market):
    q = urllib.parse.quote(sym, safe="")
    d = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{q}?range=2y&interval=1d", UA, timeout=20)
    res = d["chart"]["result"][0]
    ts, qd = res["timestamp"], res["indicators"]["quote"][0]
    nyny = datetime.now(NY)
    rows = []
    for i, t in enumerate(ts):
        vals = [qd[k][i] for k in ("open","high","low","close")]
        if any(v is None for v in vals):
            continue
        vals.append((qd.get("volume") or [0]*len(ts))[i] or 0)
        day = datetime.fromtimestamp(t, NY).date()
        if day >= nyny.date():
            # 当日未收盘K线不判: 美股16:00收盘后才算, 外盘午夜才算
            if market == "us" and nyny.hour >= 17 and day == nyny.date():
                pass
            else:
                continue
        rows.append((str(day), tuple(float(v) for v in vals)))
    rows = rows[-400:]
    return [r[1] for r in rows], rows[-1][0]
def fetch_cnfutures(code):
    rows = get_json("https://stock2.finance.sina.com.cn/futures/api/json_v2.php/"
                    f"InnerFuturesNewService.getDailyKLine?symbol={code}",
                    {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}, timeout=25)
    rows = rows[-400:]
    candles = [(float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"]), float(r.get("v") or 0)) for r in rows]
    return candles, str(rows[-1]["d"])[:10]

def fetch_cnfutures_live(code, today):
    """新浪国内期货日K盘中同样不发布当日K(实测12-31 11:25仍停12-30)。
    用1分钟线聚合今日交易时段(含昨夜盘21:00后)拼盘中K展示/收盘后拼K判定。
    返回 {open,high,low,price,volume,time} 或 None。"""
    try:
        rows = get_json("https://stock2.finance.sina.com.cn/futures/api/json_v2.php/"
                        f"InnerFuturesNewService.getFewMinLine?symbol={code}&type=1",
                        {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"},
                        timeout=25)
    except Exception:
        return None
    if not rows or str(rows[-1]["d"])[:10] != today:
        return None
    prev = str(prev_weekday(datetime.strptime(today, "%Y-%m-%d").date()))
    seg = [r for r in rows if str(r["d"])[:10] == today
           or (str(r["d"])[:10] == prev and str(r["d"])[11:16] >= "21:00")]
    if not seg:
        return None
    return {"open": float(seg[0]["o"]),
            "high": max(float(r["h"]) for r in seg),
            "low": min(float(r["l"]) for r in seg),
            "price": float(seg[-1]["c"]),
            "volume": sum(float(r.get("v") or 0) for r in seg),
            "time": str(seg[-1]["d"])[11:16]}

def scan():
    now = datetime.now(BJ)
    out = {"updated_at": now.strftime("%Y-%m-%d %H:%M:%S") + " 北京时间",
           "note": "只读备用看板: 严格8/8才算正式信号, 6-7/8预警只观察(结构6+过滤2)。不含持仓/账户, 不下单。",
           "crypto": [], "ashare": [], "cnfutures": [], "us": [], "futures": [], "errors": []}
    def one_crypto(sym):
        candles, last_close, source = fetch_crypto(sym)
        if len(candles) < 200:
            raise ValueError(f"{sym}: K线不足{len(candles)}")
        r = judge(candles, allow_short=True, slope_lookback=6)
        stale = (now - last_close) > timedelta(hours=5)
        return {"symbol": sym, "candle_close": last_close.strftime("%m-%d %H:%M"),
                "stale": stale, "source": source, **r}
    with ThreadPoolExecutor(max_workers=7) as ex:
        futs = {ex.submit(one_crypto, s): s for s in CRYPTO}
        for fut in as_completed(futs):
            try:
                out["crypto"].append(fut.result())
            except Exception as ex:
                out["errors"].append(f"{futs[fut]}: {ex}")
    today = now.strftime("%Y-%m-%d")
    realtime = fetch_ashare_realtime([c for c, _ in ASHARE_ALL + ASHARE_EXTRA])
    def one_ashare(item):
        code, name = item
        last = None
        for attempt in range(2):
            try:
                candles, last_day, source = fetch_ashare(code)
                if len(candles) < 200:
                    raise ValueError(f"K线不足{len(candles)}")
                rt = realtime.get(code)
                extra = {"source": source}
                # 收盘后(15:05起)新浪日K还没发布当日K时, 用实时收盘价拼当日K判定,
                # 避免15:10扫描还判昨日K; 盘中绝不拿未收盘K判定(口径不变)
                if (rt and rt["date"] == today and last_day < today
                        and now.weekday() < 5
                        and (now.hour, now.minute) >= (15, 5)):
                    candles = candles + [(rt["open"], rt["high"],
                                          rt["low"], rt["price"], rt["volume"])]
                    last_day = today
                    extra["source"] = source + "+收盘拼K"
                r = judge(candles, allow_short=False, slope_lookback=5)
                stale = now.weekday() < 5 and now.hour >= 15 and last_day != today
                # 盘中: 判定仍用已收盘K, 另带实时现价+今日盘中K(图上半透明)展示
                if (rt and rt["date"] == today and last_day < today
                        and now.weekday() < 5):
                    extra.update({
                        "live_price": rt["price"],
                        "live_time": f"{today[5:]} {rt['time'][:5]}",
                        "live_pct": round((rt["price"] / rt["prev_close"] - 1) * 100, 2)
                        if rt["prev_close"] else None,
                        "intraday": True})
                    if r.get("chart"):
                        prev = r["chart"][-1]
                        def g(x): return float(f"{x:.6g}")
                        emas = [g(rt["price"] * 2 / (n + 1)
                                  + prev[4 + j] * (1 - 2 / (n + 1)))
                                for j, n in enumerate((13, 55, 144, 169))]
                        # 盘中K副图值用上一根延续(未收盘不判定, 仅展示)
                        r["chart"] = r["chart"] + [[g(rt["open"]), g(rt["high"]),
                                                     g(rt["low"]), g(rt["price"])] + emas
                                                    + [float(f"{rt['volume']:.3g}"), prev[9], prev[10],
                                                       prev[11], prev[12]]]
                return {"symbol": name, "code": code, "candle_close": last_day,
                        "stale": stale, "leader": code in LEADER_INDUSTRY,
                        "industry": LEADER_INDUSTRY.get(code), "in_pool": code in {c for c,_ in ASHARE_ALL}, **r, **extra}
            except Exception as ex:
                last = ex
                time.sleep(1 + attempt)
        raise RuntimeError(f"{name}({code}): {last}")
    with ThreadPoolExecutor(max_workers=20) as ex:
        futs = {ex.submit(one_ashare, it): it for it in ASHARE_ALL + ASHARE_EXTRA}
        for fut in as_completed(futs):
            try:
                out["ashare"].append(fut.result())
            except Exception as ex:
                out["errors"].append(str(ex))

    # 热点板块(池内自算): 标注每只A股所属板块/排名/是否热点, 只作优先参考不改判定
    name_of = dict(ASHARE_ALL + ASHARE_EXTRA)
    sectors, sector_date = compute_sectors(realtime, name_of)
    sec_by_name = {r["name"]: r for r in sectors}
    for r in out["ashare"]:
        sec = SECTOR.get(r.get("code"))
        info = sec_by_name.get(sec) if sec else None
        r["sector"] = sec
        r["sector_rank"] = info["rank"] if info else None
        r["sector_pct"] = info["avg_pct"] if info else None
        r["hot"] = bool(info and info["hot"])
    out["sectors"] = sectors[:10]
    out["sector_date"] = sector_date

    def scan_daily(key, pool, fetcher, stale_fn, source):
        def one(item):
            code, name = item
            last = None
            for attempt in range(2):
                try:
                    candles, last_day = fetcher(code)
                    if len(candles) < 200:
                        raise ValueError(f"K线不足{len(candles)}")
                    r = judge(candles, allow_short=True, slope_lookback=5)
                    return {"symbol": name, "code": code, "candle_close": last_day,
                            "stale": stale_fn(last_day), "source": source, **r}
                except Exception as ex:
                    last = ex
                    time.sleep(1 + attempt)
            raise RuntimeError(f"{name}({code}): {last}")
        with ThreadPoolExecutor(max_workers=10) as ex:
            futs = {ex.submit(one, it): it for it in pool}
            for fut in as_completed(futs):
                try:
                    out[key].append(fut.result())
                except Exception as ex:
                    out["errors"].append(str(ex))
    def one_cnfutures(item):
        code, name = item
        last = None
        for attempt in range(2):
            try:
                candles, last_day = fetch_cnfutures(code)
                if len(candles) < 200:
                    raise ValueError(f"K线不足{len(candles)}")
                extra = {}
                live = None
                if last_day < today and now.weekday() < 5:
                    live = fetch_cnfutures_live(code, today)
                # 收盘后(15:05起)日K未发布时用分钟聚合收盘价拼当日K判定; 盘中不判未收盘K
                if live and (now.hour, now.minute) >= (15, 5):
                    candles = candles + [(live["open"], live["high"],
                                          live["low"], live["price"], live["volume"])]
                    last_day = today
                    extra["source"] = "新浪收盘拼K"
                    live = None
                r = judge(candles, allow_short=True, slope_lookback=5)
                stale = now.weekday() < 5 and now.hour >= 15 and last_day != today
                if live:
                    prev_close = candles[-1][3]
                    extra.update({
                        "live_price": live["price"],
                        "live_time": f"{today[5:]} {live['time']}",
                        "live_pct": round((live["price"] / prev_close - 1) * 100, 2)
                        if prev_close else None,
                        "intraday": True})
                    if r.get("chart"):
                        prev = r["chart"][-1]
                        def g(x): return float(f"{x:.6g}")
                        emas = [g(live["price"] * 2 / (n + 1)
                                  + prev[4 + j] * (1 - 2 / (n + 1)))
                                for j, n in enumerate((13, 55, 144, 169))]
                        r["chart"] = r["chart"] + [[g(live["open"]), g(live["high"]),
                                                     g(live["low"]), g(live["price"])] + emas
                                                    + [float(f"{live['volume']:.3g}"), prev[9], prev[10],
                                                       prev[11], prev[12]]]
                return {"symbol": name, "code": code, "candle_close": last_day,
                        "stale": stale, "source": extra.pop("source", "新浪期货"),
                        **r, **extra}
            except Exception as ex:
                last = ex
                time.sleep(1 + attempt)
        raise RuntimeError(f"{name}({code}): {last}")
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(one_cnfutures, it): it for it in CNFUTURES}
        for fut in as_completed(futs):
            try:
                out["cnfutures"].append(fut.result())
            except Exception as ex:
                out["errors"].append(str(ex))
    scan_daily("us", US, lambda c: fetch_yahoo(c, "us"),
               lambda d: d < str(expected_us()), "Yahoo")
    scan_daily("futures", FUTURES, lambda c: fetch_yahoo(c, "futures"),
               lambda d: d < str(expected_futures()), "Yahoo")
    enrich_charts(out)
    for key in ("crypto", "ashare", "cnfutures", "us", "futures"):
        # 与工作台一致排序: 正式信号在前, 只差触发优先, 再按分数/离触发价近
        # A股额外: 同档内热点板块优先(只排顺序, 不改判定)
        if key == "ashare":
            out[key].sort(key=lambda r: (0 if r["score"] == 8 else 1,
                                         0 if (r["score"] == 8 and r.get("hot")) else 1,
                                         0 if r.get("only_trigger") else 1,
                                         0 if r.get("hot") else 1,
                                         -r["score"], r.get("trigger_gap_pct", 99)))
        else:
            out[key].sort(key=lambda r: (0 if r["score"] == 8 else 1,
                                         0 if r.get("only_trigger") else 1,
                                         -r["score"], r.get("trigger_gap_pct", 99)))
    return out


# ---- 多周期K线(只看图不判定; 判定仍加密4h/其余日线) ----
# 图表行第14位=1 表示当前未收盘K(前端半透明+标注盘中未收盘·不判定)。
# judge() 始终只吃已收盘K, 这里带当前根仅为展示, 不影响8/8/止损/信号。
def chart_rows(candles, live_flags=None):
    if not candles or len(candles) < 30:
        return None
    e, rsi, atr, rsi_series, macd = indicators(candles)
    def g(x, n=6): return float(f"{x:.{n}g}")
    i = len(candles) - 1
    flags = live_flags or [False] * len(candles)
    return [[g(candles[j][0]), g(candles[j][1]), g(candles[j][2]), g(candles[j][3]),
             g(e[13][j]), g(e[55][j]), g(e[144][j]), g(e[169][j]),
             g(candles[j][4], 3) if len(candles[j]) > 4 else 0,
             g(macd[0][j], 4), g(macd[1][j], 4), g(macd[2][j], 4),
             round(rsi_series[j], 1), 1 if flags[j] else 0]
            for j in range(max(0, i - 119), i + 1)]

def agg_n_dated(dated, n):
    """dated=[(label,candle,live)]; 从尾部每n根聚合, label取段首, live取段尾。"""
    out, buf = [], []
    for item in reversed(dated):
        buf.append(item)
        if len(buf) == n:
            seg = list(reversed(buf)); buf = []
            out.append((seg[0][0],
                        (seg[0][1][0], max(x[1][1] for x in seg), min(x[1][2] for x in seg),
                         seg[-1][1][3], sum(x[1][4] for x in seg if len(x[1]) > 4)),
                        seg[-1][2]))
    return list(reversed(out))

def agg_week_dated(dated):
    groups = {}
    for label, c, live in dated:
        d = datetime.strptime(label[:10], "%Y-%m-%d").date()
        key = d - timedelta(days=d.weekday())
        groups.setdefault(key, []).append((label, c, live))
    return [(str(key),
             (seg[0][1][0], max(x[1][1] for x in seg), min(x[1][2] for x in seg),
              seg[-1][1][3], sum(x[1][4] for x in seg if len(x[1]) > 4)),
             seg[-1][2])
            for key, seg in sorted(groups.items())]

def okx_candles(sym, bar):
    """返回 dated, 含当前未收盘根(confirm=0 标live)。"""
    d = get_json(f"https://www.okx.com/api/v5/market/candles"
                 f"?instId={sym}-USDT-SWAP&bar={bar}&limit=300", UA, timeout=15)
    rows = sorted(d.get("data") or [], key=lambda r: int(r[0]))
    fmt = "%Y-%m-%d" if bar in ("1D", "1W") else "%m-%d %H:%M"
    return [(datetime.fromtimestamp(int(r[0]) / 1000, BJ).strftime(fmt),
             (float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5])),
             r[8] != "1") for r in rows]

def gate_candles(sym, interval, secs):
    data = get_json("https://api.gateio.ws/api/v4/futures/usdt/candlesticks"
                    f"?contract={sym}_USDT&interval={interval}&limit=300", UA, timeout=15)
    rows = sorted(data, key=lambda r: int(r["t"]))
    now_ts = int(time.time())
    fmt = "%Y-%m-%d" if secs >= 86400 else "%m-%d %H:%M"
    return [(datetime.fromtimestamp(int(r["t"]), BJ).strftime(fmt),
             (float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"]),
              float(r.get("v") or 0)),
             int(r["t"]) + secs > now_ts) for r in rows]

def sina_ashare_tf(code, scale, datalen):
    rows = get_json("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
                    f"CN_MarketData.getKLineData?symbol={code}&scale={scale}&ma=no&datalen={datalen}",
                    {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}, timeout=12)
    now = datetime.now(BJ)
    out = []
    for r in rows:
        day = str(r["day"])
        live = False
        if scale == 60:  # 时间戳为该小时K的结束时刻; 未到结束=盘中当前根
            try:
                end = datetime.strptime(day[:16], "%Y-%m-%d %H:%M").replace(tzinfo=BJ)
                live = end > now and end.date() == now.date()
            except Exception:
                pass
        out.append((day[:16] if scale == 60 else day[:10],
                    (float(r["open"]), float(r["high"]), float(r["low"]),
                     float(r["close"]), float(r.get("volume") or 0)), live))
    return out

def yahoo_tf(sym, interval, rng, market=None):
    """返回 dated, 含当前未收盘根; live按交易时段判(休市时最后一根不标盘中)。"""
    q = urllib.parse.quote(sym, safe="")
    d = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{q}?range={rng}&interval={interval}", UA, timeout=15)
    res = d["chart"]["result"][0]
    ts, qd = res.get("timestamp") or [], res["indicators"]["quote"][0]
    now_ny = datetime.now(NY)
    def market_open():
        wd, mins = now_ny.weekday(), now_ny.hour * 60 + now_ny.minute
        if market == "futures":  # 外盘近24h: 周日18:00至周五17:00(纽约)
            return wd < 4 or (wd == 4 and mins < 1020) or (wd == 6 and mins >= 1080)
        return wd < 5 and 570 <= mins < 960  # 美股9:30-16:00
    secs = {"60m": 3600, "1d": 86400, "1wk": 604800}.get(interval, 3600)
    out = []
    for i, t in enumerate(ts):
        vals = [qd[k][i] for k in ("open", "high", "low", "close")]
        if any(v is None for v in vals):
            continue
        vals.append((qd.get("volume") or [0] * len(ts))[i] or 0)
        dt = datetime.fromtimestamp(t, NY)
        label = dt.strftime("%Y-%m-%d") if interval in ("1d", "1wk") \
            else dt.astimezone(BJ).strftime("%m-%d %H:%M")
        live = (i == len(ts) - 1 and market_open()
                and t + secs > int(time.time()))
        out.append((label, tuple(float(v) for v in vals), live))
    return out

def fetch_charts(market, r):
    judge_tf = "4h" if market == "crypto" else "1d"
    charts = {judge_tf: r.get("chart")}
    meta = {}
    # 判定周期已有盘中拼接(A股/国内期货): 给最后一根打live标记并记时间
    if charts.get(judge_tf):
        rows = [list(x) + [0] * (14 - len(x)) for x in charts[judge_tf]]
        if r.get("intraday"):
            rows[-1][13] = 1
        charts[judge_tf] = rows
        meta[judge_tf] = {"times": [None] * (len(rows) - 1) + [r.get("live_time") or r.get("candle_close")],
                          "live": bool(r.get("intraday"))}
    def put(tf, dated):
        try:
            rows = chart_rows([c for _, c, _ in dated], [lv for _, _, lv in dated])
            if rows:
                charts[tf] = rows
                meta[tf] = {"times": [lb for lb, _, _ in dated[-len(rows):]],
                            "live": bool(dated[-1][2])}
                return dated[-1]
        except Exception:
            pass
        return None
    try:
        if market == "crypto":
            last = None
            for tf, bar, gint, secs in (("1h", "1H", "1h", 3600), ("4h", "4H", "4h", 14400),
                                        ("1d", "1D", "1d", 86400), ("1w", "1W", "7d", 604800)):
                try:
                    got = put(tf, okx_candles(r["symbol"], bar))
                except Exception:
                    try: got = put(tf, gate_candles(r["symbol"], gint, secs))
                    except Exception: got = None
                if tf == "4h":
                    last = got
            if last and last[2]:  # 当前4h未收盘根的现价
                r["live_price"] = last[1][3]
                r["live_time"] = last[0]
                r["intraday"] = True
        elif market == "ashare":
            hourly = sina_ashare_tf(r["code"], 60, 640)
            # 盘中但新浪60分还没出当前根时, 用实时价补一根当前小时K
            if r.get("intraday") and hourly and not hourly[-1][2]:
                now = datetime.now(BJ)
                prev = hourly[-1][1]
                lp = r["live_price"]
                hourly.append((now.strftime("%Y-%m-%d %H:%M"),
                               (prev[3], max(prev[3], lp), min(prev[3], lp), lp, 0), True))
            elif r.get("intraday") and hourly and hourly[-1][2]:
                lb, c, _ = hourly[-1]; lp = r["live_price"]
                hourly[-1] = (lb, (c[0], max(c[1], lp), min(c[2], lp), lp, c[4]), True)
            put("1h", hourly)
            by_day = {}
            for item in hourly:
                by_day.setdefault(item[0][:10], []).append(item)
            put("4h", [(day, (seg[0][1][0], max(x[1][1] for x in seg),
                              min(x[1][2] for x in seg), seg[-1][1][3],
                              sum(x[1][4] for x in seg)), seg[-1][2])
                       for day, seg in sorted(by_day.items())])
            daily = sina_ashare_tf(r["code"], 240, 400)
            if r.get("intraday") and r.get("chart"):
                a = r["chart"][-1]
                daily.append((datetime.now(BJ).strftime("%Y-%m-%d"),
                              (a[0], a[1], a[2], a[3], a[8]), True))
            put("1w", agg_week_dated(daily))
        elif market == "cnfutures":
            rows = get_json("https://stock2.finance.sina.com.cn/futures/api/json_v2.php/"
                            f"InnerFuturesNewService.getFewMinLine?symbol={r['code']}&type=60",
                            {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}, timeout=15)
            now = datetime.now(BJ)
            hourly = []
            for x in rows:
                day = str(x["d"])
                live = False
                try:
                    end = datetime.strptime(day[:16], "%Y-%m-%d %H:%M").replace(tzinfo=BJ)
                    live = end > now
                except Exception:
                    pass
                hourly.append((day[:16], (float(x["o"]), float(x["h"]), float(x["l"]),
                                          float(x["c"]), float(x.get("v") or 0)), live))
            if r.get("intraday") and hourly and not hourly[-1][2]:
                prev = hourly[-1][1]; lp = r["live_price"]
                hourly.append((now.strftime("%Y-%m-%d %H:%M"),
                               (prev[3], max(prev[3], lp), min(prev[3], lp), lp, 0), True))
            elif r.get("intraday") and hourly and hourly[-1][2]:
                lb, c, _ = hourly[-1]; lp = r["live_price"]
                hourly[-1] = (lb, (c[0], max(c[1], lp), min(c[2], lp), lp, c[4]), True)
            put("1h", hourly); put("4h", agg_n_dated(hourly, 4))
            daily = get_json("https://stock2.finance.sina.com.cn/futures/api/json_v2.php/"
                             f"InnerFuturesNewService.getDailyKLine?symbol={r['code']}",
                             {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}, timeout=15)
            dated_daily = [(str(x["d"])[:10], (float(x["o"]), float(x["h"]),
                            float(x["l"]), float(x["c"]), float(x.get("v") or 0)), False)
                           for x in daily]
            if r.get("intraday") and r.get("chart"):
                a = r["chart"][-1]
                dated_daily.append((now.strftime("%Y-%m-%d"),
                                    (a[0], a[1], a[2], a[3], a[8]), True))
            put("1w", agg_week_dated(dated_daily))
        else:
            hourly = yahoo_tf(r["code"], "60m", "6mo", market)
            put("1h", hourly); put("4h", agg_n_dated(hourly, 4))
            daily_last = put("1d", yahoo_tf(r["code"], "1d", "2y", market))
            put("1w", yahoo_tf(r["code"], "1wk", "5y", market))
            if daily_last and daily_last[2]:
                r["live_price"] = daily_last[1][3]
                r["live_time"] = daily_last[0]
                r["intraday"] = True
    except Exception:
        pass
    r["judge_tf"] = judge_tf
    r["charts"] = {k: v for k, v in charts.items() if v}
    r["charts_meta"] = {k: v for k, v in meta.items() if k in r["charts"]}

def enrich_charts(out):
    jobs = [(k, r) for k in ("crypto", "ashare", "cnfutures", "us", "futures")
            for r in out[k] if r["score"] >= 6]
    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(lambda j: fetch_charts(j[0], j[1]), jobs))

ALERT_STATE = "alert_state.json"
MARKET_CN = {"crypto": "加密", "ashare": "A股"}

def signal_key(market, r):
    return "|".join([market, str(r.get("code") or r["symbol"]), r["side"],
                     str(r["candle_close"])])

def alert_new_signals(data):
    """新正式8/8(加密+A股, 非过期)发一封汇总邮件; 去重状态存 alert_state.json。
    无密钥/发送失败只打印不抛错, 且不记已发, 下轮可重试。6-7/8不发。"""
    try:
        with open(ALERT_STATE, encoding="utf-8") as f:
            sent = list(json.load(f).get("sent", []))
    except Exception:
        sent = []
    fresh = []
    for market in ("crypto", "ashare"):
        for r in data.get(market, []):
            if r.get("score") == 8 and not r.get("stale"):
                if signal_key(market, r) not in sent:
                    fresh.append((market, r))
    if not fresh:
        print("邮件: 无新正式8/8, 不发")
        return
    user = os.environ.get("GMAIL_USER", "").strip()
    password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    to = os.environ.get("ALERT_TO", "").strip()
    if not (user and password and to):
        print(f"邮件: {len(fresh)}个新正式8/8, 未配置密钥(GMAIL_USER/"
              "GMAIL_APP_PASSWORD/ALERT_TO), 跳过不报错")
        return
    now = datetime.now(BJ)
    lines = [f"备用看板扫到 {len(fresh)} 个新正式8/8信号(严格版), "
             f"发出时间 {now.strftime('%Y-%m-%d %H:%M:%S')} 北京时间。", ""]
    for market, r in fresh:
        side = "做多" if r["side"] == "long" else "做空"
        hot = (f" 🔥热点板块·{r['sector']}第{r['sector_rank']}名, 优先看"
               if r.get("hot") else "")
        lines += [f"【{MARKET_CN[market]}】{r['symbol']} {side} 8/8{hot}",
                  f"入场参考(收盘) {r['close']}  止损 {r['stop']:.6g}"
                  f"(距离{r['stop_pct']}%)",
                  f"止盈1(2R平半) {r['tp1']:.6g}  止盈2(3.5R) {r['tp2']:.6g}",
                  f"RSI {r['rsi']}  K线 {r['candle_close']}", ""]
    lines += ["这是GitHub备用看板的提醒, 判定以交易工作台为准;",
              "模拟盘开仓/跳过结果看工作台与Muse通知。QQ收信可能延迟, 以发出时间为准。"]
    msg = EmailMessage()
    first = fresh[0][1]
    msg["Subject"] = (f"【8/8信号】{first['symbol']} "
                      f"{'做多' if first['side']=='long' else '做空'}"
                      + (f" 等{len(fresh)}个" if len(fresh) > 1 else "")
                      + f" {now.strftime('%m-%d %H:%M')}")
    msg["From"] = user
    msg["To"] = to
    msg.set_content("\n".join(lines))
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
            s.login(user, password)
            s.send_message(msg)
    except Exception as ex:
        print(f"邮件: 发送失败({type(ex).__name__}), 不记已发, 下轮重试")
        return
    sent = (sent + [signal_key(m, r) for m, r in fresh])[-500:]
    with open(ALERT_STATE, "w", encoding="utf-8") as f:
        json.dump({"sent": sent}, f, ensure_ascii=False, indent=1)
    print(f"邮件: 已发 {len(fresh)} 个新正式8/8到 ALERT_TO")

if __name__ == "__main__":
    data = scan()
    # 拆分输出提速: candidates_8of8.json 只放汇总(几百字节),
    # 各市场6/8及以上行单独 data_<market>.json, 页面点哪个市场下哪个(懒加载)。
    # 分文件随 Pages artifact 一起部署(path:.), 不必提交进仓库。
    counts = {}
    for key in ("crypto", "ashare", "cnfutures", "us", "futures"):
        rows = [r for r in data[key] if r["score"] >= 6]
        counts[key] = {"scanned": len(data[key]),
                       "sig": sum(1 for r in data[key]
                                  if r["score"] == 8 and not r["stale"]),
                       "warn": sum(1 for r in data[key] if r["score"] in (6, 7))}
        # 瘦身: 列表文件只放行数据(几十KB, 手机秒开); K线四周期单独
        # charts_<market>.json, 页面点开卡片才下。判定口径不变。
        light = []
        for idx, r in enumerate(rows):
            lr = {k: v for k, v in r.items()
                  if k not in ("chart", "charts", "charts_meta")}
            ch = r.get("chart") or []
            lr["has_chart"] = bool(ch)
            if ch:
                lr["ema_last"] = ch[-1][4:8]
            if r.get("charts"):
                lr["chart_file"] = f"charts_{key}_{idx}.json"
                with open(lr["chart_file"], "w", encoding="utf-8") as f:
                    json.dump({"charts": r["charts"],
                               "charts_meta": r.get("charts_meta", {})},
                              f, ensure_ascii=False, separators=(",", ":"))
            light.append(lr)
        payload = {"updated_at": data["updated_at"], "rows": light}
        if key == "ashare":
            payload["sectors"] = data.get("sectors", [])
            payload["sector_date"] = data.get("sector_date")
        with open(f"data_{key}.json", "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    with open("candidates_8of8.json", "w", encoding="utf-8") as f:
        json.dump({"updated_at": data["updated_at"], "note": data["note"],
                   "counts": counts, "errors": data["errors"]},
                  f, ensure_ascii=False, separators=(",", ":"))
    alert_new_signals(data)
    for key in ("crypto", "ashare", "cnfutures", "us", "futures"):
        sig = [r for r in data[key] if r["score"] == 8 and not r["stale"]]
        warn = [r for r in data[key] if r["score"] in (6, 7)]
        print(key, "扫描", len(data[key]), "正式8/8", len(sig),
              [r["symbol"] for r in sig], "预警6-7/8", len(warn))
    print("errors:", data["errors"])
