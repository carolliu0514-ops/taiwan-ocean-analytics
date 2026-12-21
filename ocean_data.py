"""Open-Meteo Marine API access and analysis helpers."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any

import pandas as pd
import requests

API_URL = "https://marine-api.open-meteo.com/v1/marine"
LOCATIONS: dict[str, dict[str, Any]] = {
    "基隆近海": {"latitude": 25.15, "longitude": 121.85, "region": "北部"},
    "花蓮近海": {"latitude": 23.95, "longitude": 121.75, "region": "東部"},
    "高雄近海": {"latitude": 22.55, "longitude": 120.35, "region": "南部"},
}
VARIABLES = {
    "wave_height": "海浪高度（m）",
    "wave_period": "海浪週期（秒）",
    "sea_surface_temperature": "海表溫度（°C）",
}


def fetch_location(name: str, session: Any = requests) -> pd.DataFrame:
    """Fetch one location's hourly forecast. Raises clear exceptions on bad responses."""
    if name not in LOCATIONS:
        raise ValueError(f"未知地區：{name}")
    point = LOCATIONS[name]
    response = session.get(
        API_URL,
        params={
            "latitude": point["latitude"],
            "longitude": point["longitude"],
            "hourly": ",".join(VARIABLES),
            "forecast_days": 7,
            "timezone": "Asia/Taipei",
        },
        timeout=12,
    )
    response.raise_for_status()
    payload = response.json()
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict) or "time" not in hourly:
        raise ValueError("API 回傳格式缺少 hourly.time。")
    times = hourly["time"]
    if not isinstance(times, list):
        raise ValueError("API 回傳的時間資料格式不正確。")
    columns: dict[str, Any] = {"時間": pd.to_datetime(times, errors="coerce")}
    for api_name, label in VARIABLES.items():
        values = hourly.get(api_name)
        if values is None:
            columns[label] = [float("nan")] * len(times)
        elif len(values) != len(times):
            raise ValueError(f"API 欄位 {api_name} 的資料長度與時間不一致。")
        else:
            columns[label] = pd.to_numeric(values, errors="coerce")
    result = pd.DataFrame(columns)
    result["地區"] = name
    result["緯度"] = point["latitude"]
    result["經度"] = point["longitude"]
    return result


def fetch_locations(names: list[str]) -> tuple[pd.DataFrame, dict[str, str]]:
    """Fetch selected places concurrently, returning rows and per-place errors.

    Requests are bounded by ``fetch_location``'s 12-second timeout. Parallel
    requests keep a slow location from multiplying the dashboard's wait time.
    """
    frames_by_name: dict[str, pd.DataFrame] = {}
    errors: dict[str, str] = {}
    if not names:
        return pd.DataFrame(), errors

    with ThreadPoolExecutor(max_workers=min(3, len(names))) as executor:
        futures = {executor.submit(fetch_location, name): name for name in names}
        for future in as_completed(futures):
            name = futures[future]
            try:
                frames_by_name[name] = future.result()
            except requests.RequestException as exc:
                errors[name] = f"連線失敗：{exc}"
            except (ValueError, KeyError, TypeError) as exc:
                errors[name] = f"資料格式或處理錯誤：{exc}"
            except Exception as exc:
                errors[name] = f"資料取得失敗：{exc}"

    frames = [frames_by_name[name] for name in names if name in frames_by_name]
    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(), errors)


def summarize(data: pd.DataFrame) -> pd.DataFrame:
    """Calculate per-location means, maxima, and standard deviations for all variables."""
    metrics = list(VARIABLES.values())
    if data.empty or "地區" not in data:
        return pd.DataFrame(columns=["地區"] + [f"{label}{suffix}" for label in metrics for suffix in ("平均", "最大", "標準差")])
    rows: list[dict[str, Any]] = []
    for name, group in data.groupby("地區", sort=False):
        row: dict[str, Any] = {"地區": name}
        for label in metrics:
            series = pd.to_numeric(group.get(label), errors="coerce")
            row[f"{label}平均"] = series.mean()
            row[f"{label}最大"] = series.max()
            row[f"{label}標準差"] = series.std()
        rows.append(row)
    return pd.DataFrame(rows)


def make_insights(summary: pd.DataFrame) -> list[str]:
    """Build cautious, descriptive statements from the same summary shown in the UI."""
    insights: list[str] = []
    if summary.empty:
        return ["目前沒有可用數值，無法產生地區比較摘要。"]
    for label in VARIABLES.values():
        mean_col = f"{label}平均"
        valid = summary.dropna(subset=[mean_col])
        if valid.empty:
            insights.append(f"{label}：所選地區目前均無可用預報值。")
            continue
        high = valid.loc[valid[mean_col].idxmax()]
        low = valid.loc[valid[mean_col].idxmin()]
        if high["地區"] == low["地區"]:
            insights.append(f"{label}：目前只有一個地區有有效資料，不能比較區域差異。")
        else:
            unit = " m" if label.startswith("海浪高度") else (" 秒" if label.startswith("海浪週期") else " °C")
            insights.append(
                f"{label}平均值：{high['地區']}最高（{high[mean_col]:.2f}{unit}），"
                f"{low['地區']}最低（{low[mean_col]:.2f}{unit}）。"
            )
    return insights


def fetched_at_label(now: datetime | None = None) -> str:
    now = now or datetime.now().astimezone()
    return now.strftime("%Y-%m-%d %H:%M:%S %Z")
