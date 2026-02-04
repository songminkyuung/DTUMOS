"""
Network data handling - OSM 도로망 다운로드 및 캐시.
"""

from pathlib import Path
from typing import Tuple, Optional
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union


def download_network(place_name: str) -> Tuple[gpd.GeoDataFrame, Polygon]:
    """
    OSM에서 도로망 다운로드.

    Args:
        place_name: OSM 검색용 장소 이름 (예: "Seongnam, South Korea")

    Returns:
        (edges_gdf, boundary_polygon)
    """
    import osmnx as ox

    print(f"[Network] Downloading road network for {place_name}...")

    # 도로망 다운로드
    G = ox.graph_from_place(place_name, network_type="drive", simplify=True)
    _, edges = ox.graph_to_gdfs(G)
    edges = edges.reset_index(drop=True)

    # 도로 타입 필터링
    edges = _filter_edges(edges)

    # 경계 추출
    gdf = ox.geocode_to_gdf(place_name)
    boundary = unary_union(gdf.geometry.values)

    print(f"[Network] Downloaded {len(edges)} road segments.")
    return edges, boundary


def _filter_edges(edges: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """도로 타입별 필터링 (고속도로 제외, 일정 길이 이상)."""
    # highway 타입 정리
    edges["highway"] = [
        i if not isinstance(i, list) else "-".join(i)
        for i in edges["highway"]
    ]

    # 고속도로 제외
    exclude = ["motorway", "motorway_link", "trunk", "trunk_link"]
    edges = edges[~edges["highway"].isin(exclude)]

    # 최소 길이 필터
    edges = edges[edges["length"] >= 10]

    return edges.reset_index(drop=True)


def load_cached_network(
    network_path: Path, boundary_path: Path
) -> Tuple[gpd.GeoDataFrame, Polygon]:
    """
    캐시된 도로망 로드.

    Returns:
        (edges_gdf, boundary_polygon)
    """
    edges = pd.read_pickle(network_path)
    boundary_gdf = gpd.read_file(boundary_path)
    boundary = boundary_gdf.geometry[0]
    return edges, boundary


def generate_random_points_on_network(
    edges: gpd.GeoDataFrame, count: int, seed: Optional[int] = None
) -> gpd.GeoDataFrame:
    """
    도로망 위에 랜덤 포인트 생성.

    Args:
        edges: 도로 GeoDataFrame
        count: 생성할 포인트 수
        seed: 랜덤 시드

    Returns:
        GeoDataFrame with lat, lon columns
    """
    import numpy as np

    if seed is not None:
        np.random.seed(seed)

    points = []
    n_edges = len(edges)

    for _ in range(count):
        # 랜덤 도로 선택
        idx = np.random.randint(n_edges)
        edge = edges.iloc[idx]

        # 도로 위 랜덤 위치
        ratio = np.random.uniform(0.1, 0.9)
        line = edge.geometry

        # CRS 변환하여 거리 계산
        if edges.crs and edges.crs.to_epsg() == 4326:
            # WGS84 -> UTM 변환 (한국 기준)
            line_proj = gpd.GeoSeries([line], crs="EPSG:4326").to_crs("EPSG:5174").iloc[0]
            point_proj = line_proj.interpolate(line_proj.length * ratio)
            point = gpd.GeoSeries([point_proj], crs="EPSG:5174").to_crs("EPSG:4326").iloc[0]
        else:
            point = line.interpolate(line.length * ratio)

        points.append(point)

    gdf = gpd.GeoDataFrame({"geometry": points}, crs="EPSG:4326")
    gdf["lon"] = gdf.geometry.x
    gdf["lat"] = gdf.geometry.y

    return gdf
