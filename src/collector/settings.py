"""Load collector settings from the TOML config and the DATA_DIR env var."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG_PATH = Path("config/collector.toml")


@dataclass(frozen=True)
class ConnectionConfig:
    """One WebSocket connection carrying several combined streams."""

    name: str
    venue: str
    base_url: str
    streams: list[str]

    def url(self, symbol: str) -> str:
        """Build the combined-stream URL, e.g. ...?streams=btcusdt@bookTicker/..."""
        # Binance stream names use the lower-case symbol.
        names = [f"{symbol.lower()}@{stream}" for stream in self.streams]
        return self.base_url + "/".join(names)

    def has_depth(self) -> bool:
        """Return True if this connection carries a depth diff stream."""
        return any(table_name(stream) == "depth" for stream in self.streams)


@dataclass(frozen=True)
class Settings:
    """Everything the collector needs to run."""

    data_dir: Path
    symbol: str
    flush_interval_s: float
    snapshot_interval_s: float
    snapshot_limit: int
    health_interval_s: float
    default_silence_warn_s: float
    silence_warn_s: dict[str, float]
    connections: list[ConnectionConfig]
    snapshot_urls: dict[str, str]

    def silence_threshold_s(self, stream: str) -> float:
        """Return how long a stream may be silent before we warn."""
        return self.silence_warn_s.get(stream, self.default_silence_warn_s)


def table_name(stream: str) -> str:
    """Map a stream suffix to its table name: 'depth@100ms' -> 'depth'."""
    return stream.split("@")[0]


def load_settings(config_path: Path = DEFAULT_CONFIG_PATH) -> Settings:
    """Read the config file and DATA_DIR; refuse to start without DATA_DIR."""
    data_dir = os.environ.get("DATA_DIR")
    if not data_dir:
        raise SystemExit("DATA_DIR is not set. Raw data must live outside the repo.")

    with open(config_path, "rb") as f:
        raw = tomllib.load(f)

    connections = [ConnectionConfig(**c) for c in raw["connections"]]
    return Settings(
        data_dir=Path(data_dir),
        symbol=raw["symbol"],
        flush_interval_s=raw["flush_interval_s"],
        snapshot_interval_s=raw["snapshot_interval_s"],
        snapshot_limit=raw["snapshot_limit"],
        health_interval_s=raw["health_interval_s"],
        default_silence_warn_s=raw["default_silence_warn_s"],
        silence_warn_s=raw.get("silence_warn_s", {}),
        connections=connections,
        snapshot_urls=raw["snapshot_urls"],
    )
