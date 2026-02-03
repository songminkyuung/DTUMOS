"""
Multi-level caching system for OSRM routing results.

L1: In-memory LRU cache (fast, limited size)
L2: Disk-based pickle cache (persistent, 24hr TTL)

Spatial bucketing rounds coordinates to ~100m for better cache hit rates.
"""

import hashlib
import pickle
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Optional, Tuple
from functools import wraps


# Spatial bucketing precision (~100m resolution)
COORD_PRECISION = 3  # 3 decimal places ≈ 111m


def round_coords(lat: float, lon: float, precision: int = COORD_PRECISION) -> Tuple[float, float]:
    """Round coordinates for spatial bucketing."""
    return round(lat, precision), round(lon, precision)


def make_cache_key(origin: Tuple[float, float], destination: Tuple[float, float]) -> str:
    """Create a cache key from origin and destination coordinates."""
    o_lat, o_lon = round_coords(origin[0], origin[1])
    d_lat, d_lon = round_coords(destination[0], destination[1])
    key_str = f"{o_lat},{o_lon};{d_lat},{d_lon}"
    return hashlib.md5(key_str.encode()).hexdigest()


class LRUCache:
    """In-memory LRU cache (L1)."""

    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self._cache: OrderedDict = OrderedDict()
        self._hits = 0
        self._misses = 0

    def get(self, key: str) -> Optional[Any]:
        """Get item from cache, moving it to end (most recently used)."""
        if key in self._cache:
            self._cache.move_to_end(key)
            self._hits += 1
            return self._cache[key]
        self._misses += 1
        return None

    def set(self, key: str, value: Any) -> None:
        """Set item in cache, evicting oldest if full."""
        if key in self._cache:
            self._cache.move_to_end(key)
        else:
            if len(self._cache) >= self.max_size:
                self._cache.popitem(last=False)
        self._cache[key] = value

    def clear(self) -> None:
        """Clear the cache."""
        self._cache.clear()
        self._hits = 0
        self._misses = 0

    @property
    def stats(self) -> dict:
        """Return cache statistics."""
        total = self._hits + self._misses
        hit_rate = self._hits / total if total > 0 else 0
        return {
            'size': len(self._cache),
            'max_size': self.max_size,
            'hits': self._hits,
            'misses': self._misses,
            'hit_rate': hit_rate
        }


class DiskCache:
    """Disk-based pickle cache (L2) with TTL."""

    def __init__(self, cache_dir: str = ".osrm_cache", ttl_hours: int = 24):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self.ttl_seconds = ttl_hours * 3600
        self._hits = 0
        self._misses = 0

    def _get_path(self, key: str) -> Path:
        """Get file path for a cache key."""
        # Use subdirectories based on first 2 chars to avoid too many files in one dir
        subdir = self.cache_dir / key[:2]
        subdir.mkdir(exist_ok=True)
        return subdir / f"{key}.pkl"

    def get(self, key: str) -> Optional[Any]:
        """Get item from disk cache if not expired."""
        path = self._get_path(key)
        if not path.exists():
            self._misses += 1
            return None

        # Check TTL
        file_age = time.time() - path.stat().st_mtime
        if file_age > self.ttl_seconds:
            path.unlink()  # Delete expired file
            self._misses += 1
            return None

        try:
            with open(path, 'rb') as f:
                self._hits += 1
                return pickle.load(f)
        except (pickle.PickleError, IOError):
            self._misses += 1
            return None

    def set(self, key: str, value: Any) -> None:
        """Save item to disk cache."""
        path = self._get_path(key)
        try:
            with open(path, 'wb') as f:
                pickle.dump(value, f)
        except (pickle.PickleError, IOError):
            pass  # Silently fail on cache write errors

    def clear(self) -> None:
        """Clear all cached files."""
        import shutil
        if self.cache_dir.exists():
            shutil.rmtree(self.cache_dir)
            self.cache_dir.mkdir(exist_ok=True)
        self._hits = 0
        self._misses = 0

    def cleanup_expired(self) -> int:
        """Remove expired cache files. Returns number of files removed."""
        removed = 0
        current_time = time.time()
        for pkl_file in self.cache_dir.rglob("*.pkl"):
            file_age = current_time - pkl_file.stat().st_mtime
            if file_age > self.ttl_seconds:
                pkl_file.unlink()
                removed += 1
        return removed

    @property
    def stats(self) -> dict:
        """Return cache statistics."""
        total = self._hits + self._misses
        hit_rate = self._hits / total if total > 0 else 0
        # Count files
        file_count = sum(1 for _ in self.cache_dir.rglob("*.pkl"))
        return {
            'size': file_count,
            'hits': self._hits,
            'misses': self._misses,
            'hit_rate': hit_rate,
            'cache_dir': str(self.cache_dir)
        }


class MultiLevelCache:
    """Two-level cache: L1 (memory) + L2 (disk)."""

    def __init__(
        self,
        l1_max_size: int = 10000,
        l2_cache_dir: str = ".osrm_cache",
        l2_ttl_hours: int = 24,
        enabled: bool = True
    ):
        self.l1 = LRUCache(max_size=l1_max_size)
        self.l2 = DiskCache(cache_dir=l2_cache_dir, ttl_hours=l2_ttl_hours)
        self.enabled = enabled

    def get(self, key: str) -> Optional[Any]:
        """Get from L1, then L2 if not found."""
        if not self.enabled:
            return None

        # Try L1 first
        value = self.l1.get(key)
        if value is not None:
            return value

        # Try L2
        value = self.l2.get(key)
        if value is not None:
            # Promote to L1
            self.l1.set(key, value)
            return value

        return None

    def set(self, key: str, value: Any) -> None:
        """Set in both L1 and L2."""
        if not self.enabled:
            return

        self.l1.set(key, value)
        self.l2.set(key, value)

    def clear(self) -> None:
        """Clear both cache levels."""
        self.l1.clear()
        self.l2.clear()

    @property
    def stats(self) -> dict:
        """Return combined cache statistics."""
        return {
            'enabled': self.enabled,
            'l1': self.l1.stats,
            'l2': self.l2.stats
        }


# Global cache instance
_route_cache: Optional[MultiLevelCache] = None


def get_route_cache() -> MultiLevelCache:
    """Get or create the global route cache."""
    global _route_cache
    if _route_cache is None:
        _route_cache = MultiLevelCache()
    return _route_cache


def configure_cache(
    enabled: bool = True,
    l1_max_size: int = 10000,
    l2_cache_dir: str = ".osrm_cache",
    l2_ttl_hours: int = 24
) -> MultiLevelCache:
    """Configure the global route cache."""
    global _route_cache
    _route_cache = MultiLevelCache(
        l1_max_size=l1_max_size,
        l2_cache_dir=l2_cache_dir,
        l2_ttl_hours=l2_ttl_hours,
        enabled=enabled
    )
    return _route_cache


def cached_route(func):
    """Decorator to cache routing function results."""
    @wraps(func)
    def wrapper(OD_coords, *args, **kwargs):
        cache = get_route_cache()

        # Create cache key from origin-destination coordinates
        origin = (OD_coords[0], OD_coords[1])
        destination = (OD_coords[2], OD_coords[3])
        key = make_cache_key(origin, destination)

        # Try to get from cache
        cached_result = cache.get(key)
        if cached_result is not None:
            return cached_result

        # Call original function
        result = func(OD_coords, *args, **kwargs)

        # Cache the result (only if successful)
        if result is not None:
            cache.set(key, result)

        return result

    return wrapper
