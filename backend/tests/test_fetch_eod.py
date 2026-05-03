"""Unit tests for fetch_eod parsers + retry (no network — synthetic JSON)."""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

import pytest
import requests

from scripts.fetch_eod import _get_json_with_retry, parse_tpex, parse_twse


# --- TWSE ---


def _twse_payload(rows: list[list]) -> dict:
    return {
        "stat": "OK",
        "tables": [
            {"title": "115年04月30日 價格指數(臺灣證券交易所)", "data": [], "fields": []},
            {
                "title": "115年04月30日 每日收盤行情(全部(不含權證、牛熊證、可展延牛熊證))",
                "fields": [
                    "證券代號", "證券名稱",
                    "成交股數", "成交筆數", "成交金額",
                    "開盤價", "最高價", "最低價", "收盤價",
                    "漲跌(+/-)", "漲跌價差",
                    "最後揭示買價", "最後揭示買量", "最後揭示賣價", "最後揭示賣量",
                    "本益比",
                ],
                "data": rows,
            },
        ],
    }


def test_parse_twse_basic():
    payload = _twse_payload([
        # 2330 共同股
        ["2330", "台積電", "59,584,011", "290,470", "129,082,703,075",
         "2,205.00", "2,215.00", "2,135.00", "2,135.00",
         "<p>-</p>", "45.00", "2135", "1", "2140", "1", "32.23"],
    ])
    quotes = parse_twse(payload)
    assert len(quotes) == 1
    q = quotes[0]
    assert q.symbol == "2330"
    assert q.name == "台積電"
    assert q.market == "TWSE"
    assert q.close_px == Decimal("2135.00")
    assert q.open_px == Decimal("2205.00")
    assert q.high_px == Decimal("2215.00")
    assert q.low_px == Decimal("2135.00")
    assert q.volume == 59_584_011
    assert q.turnover_twd == Decimal("129082703075")


def test_parse_twse_filters_warrants_and_letter_suffix():
    payload = _twse_payload([
        ["2330", "台積電",          "1", "1", "1", "100", "100", "100", "100", "<p>-</p>", "0", "100", "1", "100", "1", "0"],
        ["00400A", "權證",           "1", "1", "1", "10",  "10",  "10",  "10",  "<p>-</p>", "0", "10",  "1", "10",  "1", "0"],
        ["031234", "6 位純數字權證",  "1", "1", "1", "10",  "10",  "10",  "10",  "<p>-</p>", "0", "10",  "1", "10",  "1", "0"],
        ["27801", "5 位特別股",       "1", "1", "1", "10",  "10",  "10",  "10",  "<p>-</p>", "0", "10",  "1", "10",  "1", "0"],
        ["0050", "元大台灣50",        "1", "1", "1", "90",  "92",  "89",  "91",  "<p>+</p>", "1", "91",  "1", "91",  "1", "0"],
    ])
    quotes = parse_twse(payload)
    assert {q.symbol for q in quotes} == {"2330", "0050"}


def test_parse_twse_skips_non_trading_rows():
    """Stock with empty / dash close didn't trade — skip."""
    payload = _twse_payload([
        ["2330", "台積電", "1", "1", "1", "100", "100", "100", "100", "<p>-</p>", "0", "100", "1", "100", "1", "0"],
        ["1234", "未交易股", "0", "0", "0", "--",  "--",  "--",  "--",  "",         "",  "--",  "0", "--",  "0", "0"],
        ["5678", "空字串股", "0", "0", "0", "",    "",    "",    "",    "",         "",  "",    "0", "",    "0", "0"],
    ])
    quotes = parse_twse(payload)
    assert {q.symbol for q in quotes} == {"2330"}


def test_parse_twse_holiday_returns_empty():
    assert parse_twse({"stat": "很抱歉，沒有符合條件的資料!"}) == []


# --- TPEx ---


def _tpex_payload(rows: list[list]) -> dict:
    return {
        "stat": "ok",
        "date": "20260430",
        "tables": [
            {
                "title": "上櫃股票行情",
                "fields": [
                    "代號", "名稱",
                    "收盤", "漲跌", "開盤", "最高", "最低", "均價",
                    "成交股數", "成交金額(元)", "成交筆數",
                    "最後買價", "最後買量(張數)", "最後賣價", "最後賣量(張數)",
                    "發行股數", "次日 參考價", "次日 漲停價", "次日 跌停價",
                ],
                "data": rows,
            },
            {"title": "管理股票", "data": [], "fields": []},
        ],
    }


def test_parse_tpex_basic():
    payload = _tpex_payload([
        # 共同股 4 碼
        ["3008", "大立光", "2500.00", "+10.00", "2490.00", "2510.00", "2480.00", "2495.00",
         "100,000", "250,000,000", "500", "2500", "10", "2510", "5", "100,000,000",
         "2500", "2750", "2250"],
    ])
    quotes = parse_tpex(payload)
    assert len(quotes) == 1
    q = quotes[0]
    assert q.symbol == "3008"
    assert q.name == "大立光"
    assert q.market == "TPEx"
    assert q.close_px == Decimal("2500.00")
    assert q.open_px == Decimal("2490.00")
    assert q.high_px == Decimal("2510.00")
    assert q.low_px == Decimal("2480.00")
    assert q.volume == 100_000
    assert q.turnover_twd == Decimal("250000000")


def test_parse_tpex_filters_etfs_and_warrants():
    payload = _tpex_payload([
        ["3008",   "大立光",         "100", "0", "100", "100", "100", "100", "1", "100", "1", "100", "1", "100", "1", "1", "100", "110", "90"],
        ["006201", "元大富櫃50",       "42",  "0", "42",  "42",  "42",  "42",  "1", "42",  "1", "42",  "1", "42",  "1", "1", "42",  "46",  "38"],
        ["00679B", "元大美債20年",     "26",  "0", "26",  "26",  "26",  "26",  "1", "26",  "1", "26",  "1", "26",  "1", "1", "26",  "29",  "23"],
    ])
    quotes = parse_tpex(payload)
    assert {q.symbol for q in quotes} == {"3008"}


def test_parse_tpex_holiday_returns_empty():
    """spec 11: API on holiday → 0 listed companies, totalCount=0."""
    payload = {
        "stat": "ok",
        "date": "20260501",
        "tables": [
            {"title": "上櫃股票行情", "fields": [], "data": []},
            {"title": "管理股票", "fields": [], "data": []},
        ],
    }
    assert parse_tpex(payload) == []


def test_parse_tpex_bad_stat_returns_empty():
    assert parse_tpex({"stat": "error"}) == []


# --- retry ---


def _resp(json_value=None, json_raises=None):
    r = MagicMock()
    r.raise_for_status.return_value = None
    if json_raises is not None:
        r.json.side_effect = json_raises
    else:
        r.json.return_value = json_value
    return r


def test_retry_succeeds_after_transient_failure(monkeypatch):
    """Retry on JSONDecodeError, then succeed."""
    monkeypatch.setattr("scripts.fetch_eod.time.sleep", lambda *_: None)
    sess = MagicMock(spec=requests.Session)
    sess.get.side_effect = [
        _resp(json_raises=ValueError("Expecting value: line 1 column 1 (char 0)")),
        _resp(json_value={"stat": "OK", "tables": []}),
    ]
    out = _get_json_with_retry(sess, "https://example.invalid", {}, "TEST")
    assert out == {"stat": "OK", "tables": []}
    assert sess.get.call_count == 2


def test_retry_gives_up_after_attempts(monkeypatch):
    """After RETRY_COUNT+1 attempts, raise the last error."""
    monkeypatch.setattr("scripts.fetch_eod.time.sleep", lambda *_: None)
    sess = MagicMock(spec=requests.Session)
    sess.get.side_effect = [
        _resp(json_raises=ValueError("err1")),
        _resp(json_raises=ValueError("err2")),
        _resp(json_raises=ValueError("err3")),
    ]
    with pytest.raises(ValueError, match="err3"):
        _get_json_with_retry(sess, "https://example.invalid", {}, "TEST")
    assert sess.get.call_count == 3  # 1 + RETRY_COUNT (=2)


def test_retry_passes_through_request_exception(monkeypatch):
    """Connection errors retry too, then raise."""
    monkeypatch.setattr("scripts.fetch_eod.time.sleep", lambda *_: None)
    sess = MagicMock(spec=requests.Session)
    sess.get.side_effect = requests.ConnectionError("network down")
    with pytest.raises(requests.ConnectionError):
        _get_json_with_retry(sess, "https://example.invalid", {}, "TEST")
    assert sess.get.call_count == 3
