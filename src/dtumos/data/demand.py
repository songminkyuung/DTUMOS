"""
Demand data handling - 수요 데이터 로드/생성/변환.
"""

from typing import Tuple, Optional
import pandas as pd
import numpy as np
from shapely.geometry import Polygon, Point


def load_demand(path: str) -> pd.DataFrame:
    """표준 포맷 수요 데이터 로드."""
    return pd.read_csv(path)


def convert_seongnam_taxi(
    source_path: str,
    base_date: str = "2024-04-18",
    time_range: Optional[Tuple[int, int]] = None,
) -> pd.DataFrame:
    """
    성남 택시 데이터를 표준 포맷으로 변환.

    Input columns: 승차시간, 승차X좌표, 승차Y좌표, 하차X좌표, 하차Y좌표, 구분
    Output columns: id, request_time, origin_lat, origin_lon, dest_lat, dest_lon, mode
    """
    # 로드
    if source_path.endswith((".xlsx", ".xls")):
        df = pd.read_excel(source_path)
    else:
        df = pd.read_csv(source_path)

    # 좌표 유효성 검사
    valid_lat = (33, 39)
    valid_lon = (124, 132)

    mask = (
        df["승차Y좌표"].between(*valid_lat)
        & df["승차X좌표"].between(*valid_lon)
        & df["하차Y좌표"].between(*valid_lat)
        & df["하차X좌표"].between(*valid_lon)
        & (df["승차Y좌표"] != 0)
        & (df["승차X좌표"] != 0)
    )
    df = df[mask].copy()

    # 시간 변환
    df["승차시간"] = pd.to_datetime(df["승차시간"], errors="coerce")
    base = pd.Timestamp(base_date).normalize()
    df["request_time"] = ((df["승차시간"] - base).dt.total_seconds() // 60).astype(int)

    # 시간 필터
    if time_range:
        df = df[
            (df["request_time"] >= time_range[0])
            & (df["request_time"] < time_range[1])
        ]

    # 표준 포맷으로 변환
    result = pd.DataFrame({
        "id": range(len(df)),
        "request_time": df["request_time"].values,
        "origin_lat": df["승차Y좌표"].values,
        "origin_lon": df["승차X좌표"].values,
        "dest_lat": df["하차Y좌표"].values,
        "dest_lon": df["하차X좌표"].values,
        "mode": "taxi",
    })

    return result.reset_index(drop=True)


def generate_synthetic_demand(
    boundary: Polygon,
    count: int,
    time_range: Tuple[int, int] = (1080, 1200),
    seed: Optional[int] = None,
) -> pd.DataFrame:
    """
    경계 내에 합성 수요 생성.

    Args:
        boundary: 도시 경계 폴리곤
        count: 생성할 수요 수
        time_range: (시작분, 종료분)
        seed: 랜덤 시드

    Returns:
        표준 포맷 DataFrame
    """
    if seed is not None:
        np.random.seed(seed)

    minx, miny, maxx, maxy = boundary.bounds

    origins = []
    destinations = []

    # 경계 내 랜덤 포인트 생성
    while len(origins) < count:
        batch_size = (count - len(origins)) * 2

        # Origin 생성
        ox = np.random.uniform(minx, maxx, batch_size)
        oy = np.random.uniform(miny, maxy, batch_size)

        for x, y in zip(ox, oy):
            if len(origins) >= count:
                break
            if boundary.contains(Point(x, y)):
                origins.append((y, x))  # (lat, lon)

    while len(destinations) < count:
        batch_size = (count - len(destinations)) * 2

        # Destination 생성
        dx = np.random.uniform(minx, maxx, batch_size)
        dy = np.random.uniform(miny, maxy, batch_size)

        for x, y in zip(dx, dy):
            if len(destinations) >= count:
                break
            if boundary.contains(Point(x, y)):
                destinations.append((y, x))  # (lat, lon)

    # 시간 분포 (균등)
    times = np.random.randint(time_range[0], time_range[1], count)
    times = np.sort(times)

    # DataFrame 생성
    result = pd.DataFrame({
        "id": range(count),
        "request_time": times,
        "origin_lat": [o[0] for o in origins],
        "origin_lon": [o[1] for o in origins],
        "dest_lat": [d[0] for d in destinations],
        "dest_lon": [d[1] for d in destinations],
        "mode": "taxi",
    })

    return result
