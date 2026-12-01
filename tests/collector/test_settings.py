from pathlib import Path

import pytest

from collector.settings import load_settings, table_name

CONFIG = Path(__file__).parents[2] / "config" / "collector.toml"


def test_perp_streams_use_routed_paths(monkeypatch):
    monkeypatch.setenv("DATA_DIR", "/tmp/x")
    settings = load_settings(CONFIG)
    urls = {c.name: c.url(settings.symbol) for c in settings.connections}
    assert urls["um_public"] == (
        "wss://fstream.binance.com/public/stream?streams="
        "btcusdt@bookTicker/btcusdt@depth@100ms"
    )
    assert "/market/stream?streams=btcusdt@aggTrade/" in urls["um_market"]


def test_missing_data_dir_refuses_to_start(monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    with pytest.raises(SystemExit):
        load_settings(CONFIG)


def test_table_name_strips_speed_suffix():
    assert table_name("depth@100ms") == "depth"
    assert table_name("markPrice@1s") == "markPrice"
    assert table_name("aggTrade") == "aggTrade"


def test_force_order_never_counts_as_silent(monkeypatch):
    monkeypatch.setenv("DATA_DIR", "/tmp/x")
    settings = load_settings(CONFIG)
    assert settings.silence_threshold_s("forceOrder") == float("inf")
    assert settings.silence_threshold_s("bookTicker") == 60
