"""Unit tests for twii.data with mocked HTTP and local filesystem."""
from unittest.mock import MagicMock

import pandas as pd
import pytest
import requests

from twii import config, data


def _mock_response(status_code=200, json_payload=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_payload
    if status_code >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status_code}")
    else:
        resp.raise_for_status.return_value = None
    return resp


def test_fetch_chunk_parses_valid_payload(monkeypatch):
    payload = {
        "data": {
            "s": "ok",
            "t": [1735862400, 1735776000],  # 2025-01-03, 2025-01-02 UTC
            "o": [23000.0, 22900.0],
            "h": [23100.0, 23050.0],
            "l": [22850.0, 22800.0],
            "c": [23050.0, 22950.0],
            "v": [100.0, 90.0],
        }
    }
    monkeypatch.setattr(data.requests, "get", MagicMock(return_value=_mock_response(200, payload)))

    df = data._fetch_chunk("D", 1735862400, 1735689600)

    assert len(df) == 2
    assert list(df.columns) == ["date", "open", "high", "low", "close", "volume"]
    assert df["close"].tolist() == [23050.0, 22950.0]


def test_fetch_chunk_retries_on_502_and_invalid_body(monkeypatch):
    good_payload = {
        "data": {
            "s": "ok",
            "t": [1735862400],
            "o": [23000.0],
            "h": [23100.0],
            "l": [22900.0],
            "c": [23050.0],
            "v": [100.0],
        }
    }
    responses = [
        _mock_response(502),
        _mock_response(200, {"data": []}),  # transient non-dict data
        _mock_response(200, good_payload),
    ]
    mock_get = MagicMock(side_effect=responses)
    mock_sleep = MagicMock()
    monkeypatch.setattr(data.requests, "get", mock_get)
    monkeypatch.setattr(data.time, "sleep", mock_sleep)

    df = data._fetch_chunk("W", 1735862400, 1735000000)

    assert len(df) == 1
    assert mock_get.call_count == 3
    assert mock_sleep.call_count == 2


def test_fetch_chunk_raises_after_exhausting_retries(monkeypatch):
    monkeypatch.setattr(data.requests, "get", MagicMock(side_effect=requests.Timeout("timed out")))
    monkeypatch.setattr(data.time, "sleep", MagicMock())

    with pytest.raises(requests.Timeout):
        data._fetch_chunk("W", 1735862400, 1735000000)


def test_fetch_chunk_returns_empty_on_no_data_status(monkeypatch):
    monkeypatch.setattr(
        data.requests,
        "get",
        MagicMock(return_value=_mock_response(200, {"data": {"s": "no_data", "t": []}})),
    )

    df = data._fetch_chunk("W", 1735862400, 1735000000)
    assert df.empty


def test_fetch_stitches_chunks_deduplicates_and_sorts(monkeypatch):
    chunk1 = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-01-10", "2025-01-03"]),
            "open": [23100.0, 23000.0],
            "high": [23200.0, 23100.0],
            "low": [23000.0, 22900.0],
            "close": [23150.0, 23050.0],
            "volume": [120.0, 100.0],
        }
    )
    chunk2 = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-01-03", "2024-12-27"]),
            "open": [23000.0, 22800.0],
            "high": [23100.0, 22900.0],
            "low": [22900.0, 22700.0],
            "close": [23050.0, 22850.0],
            "volume": [100.0, 95.0],
        }
    )
    monkeypatch.setattr(data, "_fetch_chunk", MagicMock(side_effect=[chunk1, chunk2, pd.DataFrame()]))
    monkeypatch.setattr(data.time, "sleep", MagicMock())

    df = data.fetch(resolution="W", start="2024-12-01")

    assert list(df.index) == list(pd.to_datetime(["2024-12-27", "2025-01-03", "2025-01-10"]))
    assert df["close"].tolist() == [22850.0, 23050.0, 23150.0]


def test_fetch_raises_when_api_returns_empty(monkeypatch):
    monkeypatch.setattr(data, "_fetch_chunk", MagicMock(return_value=pd.DataFrame()))

    with pytest.raises(RuntimeError, match="鉅亨 API 沒有回傳資料"):
        data.fetch(resolution="W", start=config.HISTORY_START)


def test_update_and_load_cache_behavior(tmp_path, monkeypatch):
    sample = pd.DataFrame(
        {"open": [100.0], "high": [110.0], "low": [90.0], "close": [105.0], "volume": [50.0]},
        index=pd.DatetimeIndex(["2025-01-03"], name="date"),
    )
    mock_fetch = MagicMock(return_value=sample)
    monkeypatch.setattr(data, "DATA_DIR", tmp_path)
    monkeypatch.setattr(data, "fetch", mock_fetch)

    # First load: cache miss -> calls fetch and writes CSV
    loaded_first = data.load("W")
    assert mock_fetch.call_count == 1
    assert (tmp_path / "twii_w.csv").exists()
    assert loaded_first["close"].iloc[0] == pytest.approx(105.0)

    # Second load: cache hit -> does NOT call fetch again
    loaded_second = data.load("W")
    assert mock_fetch.call_count == 1
    assert loaded_second["close"].iloc[0] == pytest.approx(105.0)
