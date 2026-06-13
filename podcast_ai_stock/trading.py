"""美股(NYSE)交易日判斷,確定性、不依賴 LLM。"""
from __future__ import annotations

from datetime import date, datetime, timedelta


def _easter(year: int) -> date:
    """Anonymous Gregorian algorithm 計算復活節星期日。"""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """該月第 n 個指定 weekday(weekday: 0=一 .. 6=日)。"""
    d = date(year, month, 1)
    offset = (weekday - d.weekday()) % 7
    return d + timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    if month == 12:
        d = date(year, 12, 31)
    else:
        d = date(year, month + 1, 1) - timedelta(days=1)
    offset = (d.weekday() - weekday) % 7
    return d - timedelta(days=offset)


def _observed(d: date) -> date:
    """固定日期假日的觀察日:週六→前一個週五,週日→次一個週一。"""
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


def us_market_holidays(year: int) -> set[date]:
    """NYSE 全日休市的固定假日(不含半日)。"""
    holidays = {
        _observed(date(year, 1, 1)),    # New Year's Day
        _nth_weekday(year, 1, 0, 3),    # MLK Day(1月第3個週一)
        _nth_weekday(year, 2, 0, 3),    # Washington's Birthday(2月第3個週一)
        _easter(year) - timedelta(days=2),  # Good Friday
        _last_weekday(year, 5, 0),      # Memorial Day(5月最後週一)
        _observed(date(year, 6, 19)),   # Juneteenth
        _observed(date(year, 7, 4)),    # Independence Day
        _nth_weekday(year, 9, 0, 1),    # Labor Day(9月第1個週一)
        _nth_weekday(year, 11, 3, 4),   # Thanksgiving(11月第4個週四)
        _observed(date(year, 12, 25)),  # Christmas
    }
    return holidays


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in us_market_holidays(d.year)


def latest_session(now_et: datetime) -> date:
    """最近一個「已收盤」的美股交易日。

    當天若為交易日且已過 16:00 ET 收盤,回傳當天;否則往前找最近的交易日。
    """
    d = now_et.date()
    if is_trading_day(d) and now_et.hour >= 16:
        return d
    d -= timedelta(days=1)
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d
