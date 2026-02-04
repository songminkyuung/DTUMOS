"""
DataManager - 시뮬레이션 데이터 관리

도시별로 데이터를 캐시하고 관리합니다.
"""

import os
from pathlib import Path
from typing import Optional, Tuple
import pandas as pd


class DataManager:
    """
    시뮬레이션 데이터 관리자.

    Usage:
        dm = DataManager("seongnam")
        dm.prepare()  # OSM 도로망 + 경계 캐시
        demand = dm.load_demand()  # 수요 데이터
        vehicles = dm.generate_vehicles(100)  # 차량 생성
    """

    def __init__(self, city: str, data_root: str = "data/cities"):
        """
        Args:
            city: 도시 이름 (예: "seongnam", "seoul")
            data_root: 데이터 루트 경로
        """
        self.city = city.lower().replace(" ", "_").replace(",", "")
        self.data_root = Path(data_root)
        self.city_dir = self.data_root / self.city

        # 디렉토리 생성
        self.city_dir.mkdir(parents=True, exist_ok=True)

    @property
    def network_path(self) -> Path:
        return self.city_dir / "network.pkl"

    @property
    def boundary_path(self) -> Path:
        return self.city_dir / "boundary.geojson"

    @property
    def demand_path(self) -> Path:
        return self.city_dir / "demand.csv"

    @property
    def vehicles_path(self) -> Path:
        return self.city_dir / "vehicles.csv"

    def is_prepared(self) -> bool:
        """데이터가 준비되었는지 확인."""
        return self.network_path.exists() and self.boundary_path.exists()

    def status(self) -> dict:
        """데이터 상태 반환."""
        return {
            "city": self.city,
            "path": str(self.city_dir),
            "network": self.network_path.exists(),
            "boundary": self.boundary_path.exists(),
            "demand": self.demand_path.exists(),
            "vehicles": self.vehicles_path.exists(),
        }

    def prepare(self, place_name: Optional[str] = None, force: bool = False) -> bool:
        """
        도시 데이터 준비 (OSM 도로망 + 경계).

        Args:
            place_name: OSM 검색용 장소 이름 (예: "Seongnam, South Korea")
            force: True면 캐시 무시하고 재다운로드

        Returns:
            성공 여부
        """
        from .network import download_network, load_cached_network

        if self.is_prepared() and not force:
            print(f"[Data] {self.city} already prepared. Use force=True to re-download.")
            return True

        # 장소 이름 기본값
        if place_name is None:
            place_name = self.city.replace("_", " ").title()

        print(f"[Data] Preparing {place_name}...")

        try:
            edges, boundary = download_network(place_name)

            # 저장
            edges.to_pickle(self.network_path)
            boundary_gdf = __import__("geopandas").GeoDataFrame(
                {"geometry": [boundary]}, crs="EPSG:4326"
            )
            boundary_gdf.to_file(self.boundary_path, driver="GeoJSON")

            print(f"[Data] Saved to {self.city_dir}")
            return True

        except Exception as e:
            print(f"[Data] Error: {e}")
            return False

    def load_network(self):
        """캐시된 도로망 로드."""
        from .network import load_cached_network
        return load_cached_network(self.network_path, self.boundary_path)

    def load_demand(self, source_path: Optional[str] = None) -> pd.DataFrame:
        """
        수요 데이터 로드.

        Args:
            source_path: 원본 데이터 경로 (없으면 캐시에서 로드)
        """
        from .demand import load_demand, convert_seongnam_taxi

        if source_path:
            # 원본에서 변환
            demand = convert_seongnam_taxi(source_path)
            demand.to_csv(self.demand_path, index=False)
            return demand

        if self.demand_path.exists():
            return pd.read_csv(self.demand_path)

        raise FileNotFoundError(f"No demand data at {self.demand_path}")

    def generate_demand(
        self,
        count: int,
        time_range: Tuple[int, int] = (1080, 1200),
        seed: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        합성 수요 데이터 생성.

        Args:
            count: 생성할 수요 개수
            time_range: (시작분, 종료분)
            seed: 랜덤 시드
        """
        from .demand import generate_synthetic_demand

        if not self.boundary_path.exists():
            raise FileNotFoundError("Run prepare() first to download boundary.")

        boundary = __import__("geopandas").read_file(self.boundary_path).geometry[0]
        demand = generate_synthetic_demand(boundary, count, time_range, seed)
        demand.to_csv(self.demand_path, index=False)
        return demand

    def generate_vehicles(
        self,
        count: int,
        time_range: Tuple[int, int] = (1080, 1440),
        seed: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        차량 데이터 생성.

        Args:
            count: 차량 수
            time_range: 근무 시간 범위
            seed: 랜덤 시드
        """
        from .vehicle import generate_vehicles

        if not self.network_path.exists():
            raise FileNotFoundError("Run prepare() first to download network.")

        edges = pd.read_pickle(self.network_path)
        vehicles = generate_vehicles(edges, count, time_range, seed)
        vehicles.to_csv(self.vehicles_path, index=False)
        return vehicles

    def load_vehicles(self) -> pd.DataFrame:
        """캐시된 차량 데이터 로드."""
        if self.vehicles_path.exists():
            return pd.read_csv(self.vehicles_path)
        raise FileNotFoundError(f"No vehicle data at {self.vehicles_path}")

    def get_simulation_data(
        self,
        time_range: Tuple[int, int] = (1080, 1200),
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        시뮬레이션에 필요한 데이터 반환.

        Returns:
            (demand_df, vehicles_df) - 바로 Simulator에 전달 가능
        """
        demand = self.load_demand()
        vehicles = self.load_vehicles()

        # 시간 필터링
        demand = demand[
            (demand["request_time"] >= time_range[0])
            & (demand["request_time"] < time_range[1])
        ].reset_index(drop=True)

        return demand, vehicles
