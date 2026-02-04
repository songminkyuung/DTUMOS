"""
Vehicle data handling - 차량 데이터 생성.
"""

from typing import Tuple, Optional
import pandas as pd
import numpy as np
import geopandas as gpd


def generate_vehicles(
    edges: gpd.GeoDataFrame,
    count: int,
    time_range: Tuple[int, int] = (1080, 1440),
    seed: Optional[int] = None,
    use_shift: bool = True,
) -> pd.DataFrame:
    """
    도로망 위에 차량 초기 위치 생성.

    Args:
        edges: OSM 도로 GeoDataFrame
        count: 차량 수
        time_range: (근무시작, 근무종료)
        seed: 랜덤 시드
        use_shift: 교대 스케줄 사용 여부

    Returns:
        표준 포맷 DataFrame
    """
    from .network import generate_random_points_on_network

    if seed is not None:
        np.random.seed(seed)

    # 도로 위 초기 위치 생성
    points = generate_random_points_on_network(edges, count, seed)

    # 스케줄 생성
    if use_shift:
        schedules = _generate_shift_schedule(count, time_range)
    else:
        schedules = pd.DataFrame({
            "work_start": [time_range[0]] * count,
            "work_end": [time_range[1]] * count,
        })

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


def _generate_shift_schedule(
    count: int,
    time_range: Tuple[int, int],
) -> pd.DataFrame:
    """
    교대 스케줄 생성.

    시뮬레이션 시간대에 맞춰 자동으로 교대 패턴 결정.
    """
    start_h = time_range[0] // 60
    end_h = time_range[1] // 60
    duration = (time_range[1] - time_range[0]) / 60

    # 시간대별 패턴
    if duration <= 3:
        patterns = [(max(start_h - 2, 0), end_h + 4, 1.0)]
    elif duration <= 6:
        patterns = [
            (max(start_h - 2, 0), end_h + 2, 0.6),
            (start_h, end_h + 3, 0.4),
        ]
    else:
        patterns = [
            (max(start_h - 3, 0), end_h + 2, 0.4),
            (start_h, end_h + 4, 0.4),
            (start_h + 2, end_h + 6, 0.2),
        ]

    # 차량 분배
    rows = []
    remaining = count

    for start_h, end_h, ratio in patterns:
        n = int(round(count * ratio))
        if patterns.index((start_h, end_h, ratio)) == len(patterns) - 1:
            n = remaining  # 마지막 패턴에 나머지 할당

        for _ in range(n):
            rows.append({
                "work_start": start_h * 60,
                "work_end": min(end_h * 60, 1440),  # 24시간 초과 방지
            })

        remaining -= n

    return pd.DataFrame(rows)
