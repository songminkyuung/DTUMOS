"""
DTUMOS Data Module

시뮬레이션 데이터를 자동으로 다운로드/생성/변환하는 모듈.

Usage:
    from dtumos.data import DataManager

    dm = DataManager("seongnam")
    dm.prepare()  # OSM + boundary 캐시
    dm.load_demand("raw/taxi.csv")  # 수요 데이터 로드
    dm.generate_vehicles(100)  # 차량 생성
"""

from .manager import DataManager

__all__ = ["DataManager"]
