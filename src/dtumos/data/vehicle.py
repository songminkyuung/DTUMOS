"""
Vehicle data handling - 차량 데이터 생성.
"""

from typing import Tuple, Optional, Dict, List
import pandas as pd
import numpy as np
import geopandas as gpd


def generate_vehicles(
    edges: gpd.GeoDataFrame,
    count: int,
    time_range: Tuple[int, int] = (1080, 1440),
    seed: Optional[int] = None,
    fleet_schedule: Optional[Dict] = None,
) -> pd.DataFrame:
    """
    도로망 위에 차량 초기 위치 생성.

    Args:
        edges: OSM 도로 GeoDataFrame
        count: 차량 수
        time_range: (근무시작, 근무종료)
        seed: 랜덤 시드
        fleet_schedule: 시간대별 fleet 비율 (None이면 전 시간 100%)
            예: {"interval": 30, "ratios": [0.3, 0.5, 0.8, 1.0, 0.8, 0.5]}

    Returns:
        표준 포맷 DataFrame
    """
    from .network import generate_random_points_on_network

    if seed is not None:
        np.random.seed(seed)

    # 도로 위 초기 위치 생성
    points = generate_random_points_on_network(edges, count, seed)

    # 스케줄 생성
    schedules = _generate_fleet_schedule(count, time_range, fleet_schedule)

    # 결합
    result = pd.DataFrame({
        "id": range(count),
        "type": "taxi",
        "capacity": 4,
        "work_start": schedules["work_start"].values,
        "work_end": schedules["work_end"].values,
        "lat": points["lat"].values,
        "lon": points["lon"].values,
    })

    return result


def _generate_fleet_schedule(
    count: int,
    time_range: Tuple[int, int],
    fleet_schedule: Optional[Dict] = None,
) -> pd.DataFrame:
    """
    시간대별 fleet 비율에 맞춰 work_start/work_end 할당.

    Args:
        count: 총 차량 수
        time_range: (시뮬레이션 시작, 종료) 분 단위
        fleet_schedule: None이면 전 시간 100%, dict면 시간대별 비율 적용
    """
    start_min, end_min = time_range

    if fleet_schedule is None:
        # 전 시간 100%
        return pd.DataFrame({
            "work_start": [start_min] * count,
            "work_end": [end_min] * count,
        })

    interval = fleet_schedule["interval"]
    ratios = np.array(fleet_schedule["ratios"], dtype=float)

    duration = end_min - start_min
    n_intervals = max(1, duration // interval)

    # ratios 길이 조정: interpolate
    if len(ratios) != n_intervals:
        ratios = np.interp(
            np.linspace(0, 1, n_intervals),
            np.linspace(0, 1, len(ratios)),
            ratios
        )

    # 각 구간별 목표 차량 수
    targets = [int(round(count * r)) for r in ratios]

    # 차량별 활성 구간 결정
    rows = []
    for vid in range(count):
        active_intervals = [i for i, target in enumerate(targets) if vid < target]

        if active_intervals:
            work_start = start_min + min(active_intervals) * interval
            work_end = start_min + (max(active_intervals) + 1) * interval
        else:
            work_start = end_min
            work_end = end_min

        rows.append({
            "work_start": work_start,
            "work_end": min(work_end, end_min),  # 종료 시간 초과 방지
        })

    return pd.DataFrame(rows)
