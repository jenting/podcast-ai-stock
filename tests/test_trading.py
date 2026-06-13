from datetime import date, datetime, timezone, timedelta

from podcast_ai_stock.trading import is_trading_day, us_market_holidays, latest_session

_ET = timezone(timedelta(hours=-4))  # EDT(夏令)


def test_weekends_are_not_trading():
    assert not is_trading_day(date(2026, 6, 6))  # 週六
    assert not is_trading_day(date(2026, 6, 7))  # 週日
    assert is_trading_day(date(2026, 6, 8))      # 週一


def test_known_us_holidays_2026():
    h = us_market_holidays(2026)
    assert date(2026, 1, 1) in h     # New Year
    assert date(2026, 7, 3) in h     # Independence Day observed(7/4 為週六→7/3)
    assert date(2026, 12, 25) in h   # Christmas
    assert date(2026, 11, 26) in h   # Thanksgiving(11月第4個週四)
    assert not is_trading_day(date(2026, 1, 1))


def test_latest_session_after_close_is_today():
    now = datetime(2026, 6, 8, 18, 0, tzinfo=_ET)  # 週一 18:00 ET(已收盤)
    assert latest_session(now) == date(2026, 6, 8)


def test_latest_session_before_close_is_prev_trading_day():
    now = datetime(2026, 6, 8, 9, 0, tzinfo=_ET)  # 週一 09:00 ET(未收盤)
    assert latest_session(now) == date(2026, 6, 5)  # 上週五


def test_latest_session_weekend_maps_to_friday():
    sun = datetime(2026, 6, 7, 18, 0, tzinfo=_ET)  # 週日
    assert latest_session(sun) == date(2026, 6, 5)


def test_latest_session_skips_holiday():
    # 2026-07-03 為獨立紀念日觀察日(休市),前一交易日為 7/2(週四)
    now = datetime(2026, 7, 3, 18, 0, tzinfo=_ET)
    assert latest_session(now) == date(2026, 7, 2)
