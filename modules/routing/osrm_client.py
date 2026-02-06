import os
import numpy as np
import itertools
import asyncio
import requests
import polyline
import warnings
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from itertools import cycle
from typing import List, Optional, Dict, Any

from modules.utils.distance_utils import calculate_straight_distance
from modules.routing.cache import cached_route, get_route_cache, configure_cache

warnings.filterwarnings('ignore')

# Optional aiohttp for async routing
try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False

# Module-level session for connection reuse
_session = None

def get_session():
    """Get or create a reusable session with retry strategy."""
    global _session
    if _session is None:
        _session = requests.Session()
        retry = Retry(
            total=5,
            connect=3,
            backoff_factor=0.5,
            status_forcelist=[500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=20)
        _session.mount('http://', adapter)
        _session.mount('https://', adapter)
    return _session


def close_session():
    """Close the session and release resources."""
    global _session
    if _session is not None:
        _session.close()
        _session = None

# Main OSRM routing function
@cached_route
def osrm_routing_machine(OD_coords):
    osrm_base, status = get_res(OD_coords)

    if status == 'defined':
        duration, distance = extract_duration_distance(osrm_base)
        route = extract_route(osrm_base)
        timestamp = extract_timestamp(route, duration)

        result = {'route': route, 'timestamp': timestamp, 'duration': duration, 'distance': distance}

        # Handle edge case with NaN timestamp
        if np.isnan(result['timestamp'][-1]):
            result['timestamp'][-1] = 0.01
            result['duration'] = 0.01

        return result
    else:
        return None


def osrm_routing_batch(coords_list, max_workers=50):
    """
    Batch routing with parallel execution.

    Uses aiohttp with load balancing across multiple OSRM instances if available,
    falls back to ThreadPoolExecutor otherwise.

    Args:
        coords_list: List of [lat1, lon1, lat2, lon2] coordinates
        max_workers: Maximum concurrent requests (default: 50)

    Returns:
        List of routing results in same order as input
    """
    if not coords_list:
        return []

    # Use aiohttp if available (faster)
    if AIOHTTP_AVAILABLE:
        return asyncio.run(_osrm_routing_batch_async(coords_list, max_workers))

    # Fallback to ThreadPoolExecutor
    return _osrm_routing_batch_threads(coords_list, max_workers)


def _osrm_routing_batch_threads(coords_list, max_workers=50):
    """ThreadPoolExecutor fallback for batch routing."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    results = [None] * len(coords_list)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_idx = {
            executor.submit(osrm_routing_machine, coords): idx
            for idx, coords in enumerate(coords_list)
        }

        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            try:
                results[idx] = future.result()
            except Exception as e:
                print(f"[OSRM] Route {idx} failed: {e}")
                results[idx] = None

    return results


# Load-balanced OSRM servers for async routing
OSRM_SERVERS = [
    "http://localhost:5001",
    "http://localhost:5002",
    "http://localhost:5003",
    "http://localhost:5004",
]

# Cached available servers (detected once, reused across all batches)
_cached_available_servers: List[str] = []
_servers_detected: bool = False


async def _osrm_routing_batch_async(coords_list: List, max_concurrent: int = 50) -> List[Optional[Dict]]:
    """
    Async batch routing with aiohttp and load balancing.

    Features:
    - aiohttp for efficient async HTTP
    - Round-robin load balancing across OSRM instances
    - Semaphore for concurrency control
    - Automatic retry on failure
    - Server detection cached (avoids 100ms+ overhead per batch)
    """
    cache = get_route_cache()
    results = [None] * len(coords_list)

    # Check cache first, collect uncached indices
    uncached = []
    for idx, coords in enumerate(coords_list):
        from modules.routing.cache import make_cache_key
        origin = (coords[0], coords[1])
        destination = (coords[2], coords[3])
        key = make_cache_key(origin, destination)

        cached = cache.get(key)
        if cached is not None:
            results[idx] = cached
        else:
            uncached.append((idx, coords, key))

    if not uncached:
        return results

    # Use cached servers (detect once, reuse for all batches)
    available_servers = await _get_cached_available_servers()
    if not available_servers:
        # Public OSRM은 rate limit 때문에 순차 요청으로 전환
        if OSRM_MODE == "public":
            print("[OSRM] Using public server (sequential requests, slower than local Docker)")
        else:
            print("[OSRM] No local servers found, using sync fallback")
        for idx, coords, _ in uncached:
            results[idx] = osrm_routing_machine(coords)
        return results

    server_cycle = cycle(available_servers)
    semaphore = asyncio.Semaphore(max_concurrent)

    async def fetch_route(session: aiohttp.ClientSession, idx: int, coords: List, cache_key: str):
        server = next(server_cycle)
        # Viz mode: simplified geometry for visualization (smaller payload than full)
        url = f"{server}/route/v1/driving/{coords[1]},{coords[0]};{coords[3]},{coords[2]}?overview=simplified&geometries=polyline&steps=false&annotations=false&alternatives=false"

        async with semaphore:
            for attempt in range(3):
                try:
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            if data.get('code') == 'Ok':
                                result = _parse_osrm_response(data, coords)
                                if result:
                                    cache.set(cache_key, result)
                                return idx, result
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    if attempt < 2:
                        await asyncio.sleep(0.1 * (attempt + 1))

            # Fallback to straight line
            return idx, _create_fallback_result(coords)[0]

    connector = aiohttp.TCPConnector(limit=max_concurrent, limit_per_host=max_concurrent // len(available_servers) + 1)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [fetch_route(session, idx, coords, key) for idx, coords, key in uncached]
        completed = await asyncio.gather(*tasks, return_exceptions=True)

        for item in completed:
            if isinstance(item, Exception):
                continue
            idx, result = item
            results[idx] = result

    return results


async def _get_cached_available_servers() -> List[str]:
    """Get cached available servers (detect once, reuse for all batches)."""
    global _cached_available_servers, _servers_detected

    if not _servers_detected:
        _cached_available_servers = await _detect_available_servers()
        _servers_detected = True

    return _cached_available_servers


def reset_server_cache():
    """Reset server cache (call if server configuration changes)."""
    global _cached_available_servers, _servers_detected
    _cached_available_servers = []
    _servers_detected = False


async def _detect_available_servers() -> List[str]:
    """Detect which OSRM servers are available (called once, then cached)."""
    available = []

    async def check_server(server: str) -> Optional[str]:
        try:
            async with aiohttp.ClientSession() as session:
                # Test with a simple table request
                url = f"{server}/table/v1/driving/127.0,37.5;127.1,37.6"
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=2)) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get('code') == 'Ok':
                            return server
        except:
            pass
        return None

    checks = await asyncio.gather(*[check_server(s) for s in OSRM_SERVERS], return_exceptions=True)
    available = [s for s in checks if s is not None and not isinstance(s, Exception)]

    # Also try the detected single server URL
    if not available and OSRM_URL and "project-osrm.org" not in OSRM_URL:
        base = OSRM_URL.replace("/route/v1/driving/", "")
        if base not in available:
            try:
                async with aiohttp.ClientSession() as session:
                    url = f"{base}/table/v1/driving/127.0,37.5;127.1,37.6"
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=2)) as resp:
                        if resp.status == 200:
                            available.append(base)
            except:
                pass

    return available


def _parse_osrm_response(data: Dict[str, Any], coords: List) -> Optional[Dict]:
    """Parse OSRM JSON response into routing result."""
    try:
        route_data = data['routes'][0]
        duration = route_data['duration'] / 60  # seconds to minutes
        distance = route_data['distance']

        # Decode polyline
        route = polyline.decode(route_data['geometry'])
        route = [[pt[1], pt[0]] for pt in route]  # [lon, lat] format

        # Calculate timestamps
        rt = np.array(route)
        if len(rt) > 1:
            rt_pairs = np.hstack([rt[:-1, :], rt[1:, :]])
            per = calculate_straight_distance(rt_pairs[:, 1], rt_pairs[:, 0], rt_pairs[:, 3], rt_pairs[:, 2])
            total = np.sum(per)
            if total > 0:
                per = per / total
            else:
                per = np.ones(len(per)) / len(per)
            timestamp = per * duration
            timestamp = np.hstack([np.array([0]), timestamp])
            timestamp = list(itertools.accumulate(timestamp))
        else:
            timestamp = [0, duration]

        result = {'route': route, 'timestamp': timestamp, 'duration': duration, 'distance': distance}

        if np.isnan(result['timestamp'][-1]):
            result['timestamp'][-1] = 0.01
            result['duration'] = 0.01

        return result
    except (KeyError, IndexError):
        return None


def osrm_routing_machine_uncached(OD_coords):
    """Routing without cache - for benchmarking or when fresh data is needed."""
    osrm_base, status = get_res(OD_coords)

    if status == 'defined':
        duration, distance = extract_duration_distance(osrm_base)
        route = extract_route(osrm_base)
        timestamp = extract_timestamp(route, duration)

        result = {'route': route, 'timestamp': timestamp, 'duration': duration, 'distance': distance}

        # Handle edge case with NaN timestamp
        if np.isnan(result['timestamp'][-1]):
            result['timestamp'][-1] = 0.01
            result['duration'] = 0.01

        return result
    else:
        return None


def osrm_duration_only(OD_coords):
    """
    Get duration/distance without geometry (faster, no polyline).

    Uses overview=false to skip route geometry generation.
    Returns: {'duration': float, 'distance': float} or None
    """
    session = get_session()

    # Build OSRM request URL - time-only mode (minimal payload)
    loc = f"{OD_coords[1]},{OD_coords[0]};{OD_coords[3]},{OD_coords[2]}"

    try:
        r = session.get(OSRM_URL + loc + "?overview=false&steps=false&annotations=false&alternatives=false", timeout=10)

        if r.status_code != 200:
            return _create_duration_fallback(OD_coords)

        res = r.json()
        if res.get('code') != 'Ok':
            return _create_duration_fallback(OD_coords)

        duration = res['routes'][0]['duration'] / 60  # seconds to minutes
        distance = res['routes'][0]['distance']

        return {'duration': duration, 'distance': distance}

    except requests.exceptions.RequestException:
        return _create_duration_fallback(OD_coords)


def _create_duration_fallback(point):
    """Create fallback duration using straight-line distance."""
    distance = calculate_straight_distance(point[0], point[1], point[2], point[3]) * 1000
    speed_km = 30  # km/h
    speed = (speed_km * 1000 / 60)  # m/min
    duration = distance / speed
    return {'duration': duration, 'distance': distance}


def osrm_duration_batch(coords_list, max_workers=50):
    """
    Batch duration-only requests (no geometry).

    Uses overview=false for faster responses.
    Returns: List of {'duration': float, 'distance': float}
    """
    if not coords_list:
        return []

    # Use aiohttp if available
    if AIOHTTP_AVAILABLE:
        return asyncio.run(_osrm_duration_batch_async(coords_list, max_workers))

    # Fallback to ThreadPoolExecutor
    return _osrm_duration_batch_threads(coords_list, max_workers)


def _osrm_duration_batch_threads(coords_list, max_workers=50):
    """ThreadPoolExecutor fallback for duration-only batch."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    results = [None] * len(coords_list)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_idx = {
            executor.submit(osrm_duration_only, coords): idx
            for idx, coords in enumerate(coords_list)
        }

        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            try:
                results[idx] = future.result()
            except Exception as e:
                print(f"[OSRM] Duration {idx} failed: {e}")
                results[idx] = _create_duration_fallback(coords_list[idx])

    return results


async def _osrm_duration_batch_async(coords_list: List, max_concurrent: int = 50) -> List[Dict]:
    """
    Async batch duration-only requests with aiohttp.

    Uses overview=false - no geometry generation for faster response.
    """
    results = [None] * len(coords_list)

    # Use cached servers (detect once, reuse for all batches)
    available_servers = await _get_cached_available_servers()
    if not available_servers:
        # Fallback to sync
        for idx, coords in enumerate(coords_list):
            results[idx] = osrm_duration_only(coords)
        return results

    server_cycle = cycle(available_servers)
    semaphore = asyncio.Semaphore(max_concurrent)

    async def fetch_duration(session: aiohttp.ClientSession, idx: int, coords: List):
        server = next(server_cycle)
        # Time-only mode: minimal payload (no geometry, no steps, no annotations)
        url = f"{server}/route/v1/driving/{coords[1]},{coords[0]};{coords[3]},{coords[2]}?overview=false&steps=false&annotations=false&alternatives=false"

        async with semaphore:
            for attempt in range(3):
                try:
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            if data.get('code') == 'Ok':
                                duration = data['routes'][0]['duration'] / 60
                                distance = data['routes'][0]['distance']
                                return idx, {'duration': duration, 'distance': distance}
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    if attempt < 2:
                        await asyncio.sleep(0.1 * (attempt + 1))

            # Fallback
            return idx, _create_duration_fallback(coords)

    connector = aiohttp.TCPConnector(limit=max_concurrent, limit_per_host=max_concurrent // len(available_servers) + 1)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [fetch_duration(session, idx, coords) for idx, coords in enumerate(coords_list)]
        completed = await asyncio.gather(*tasks, return_exceptions=True)

        for item in completed:
            if isinstance(item, Exception):
                continue
            idx, result = item
            results[idx] = result

    return results

        
# OSRM server configuration
OSRM_LOCAL_URL = "http://127.0.0.1:5000/route/v1/driving/"
OSRM_PUBLIC_URL = "http://router.project-osrm.org/route/v1/driving/"

# OSRM mode tracking
OSRM_MODE = "unknown"  # "local", "public", "straight"

def _detect_osrm_server():
    """Check if local OSRM is running, try Docker, fallback to public."""
    global OSRM_MODE

    # 1. OSRM_SERVER 환경변수 우선
    env_server = os.environ.get('OSRM_SERVER')
    if env_server:
        base = env_server.rstrip('/')
        try:
            test_url = f"{base}/table/v1/driving/127.0,37.5;127.1,37.6"
            r = requests.get(test_url, timeout=3)
            if r.status_code == 200 and r.json().get("code") == "Ok":
                OSRM_MODE = "local"
                return f"{base}/route/v1/driving/"
        except:
            pass

    # 2. Try local Docker
    try:
        from modules.routing.osrm_docker import ensure_osrm_running
        base_url = ensure_osrm_running(compose_file="docker/docker-compose.osrm.yml")
        if base_url and "project-osrm.org" not in base_url:
            OSRM_MODE = "local"
            return f"{base_url}/route/v1/driving/"
        elif base_url:
            OSRM_MODE = "public"
            return f"{base_url}/route/v1/driving/"
    except ImportError:
        pass

    # 3. Manual check for local using table API (OSRM doesn't have /health)
    for url in ["http://127.0.0.1:5001", "http://127.0.0.1:5000", "http://localhost:5001", "http://localhost:5000"]:
        try:
            test_url = f"{url}/table/v1/driving/127.0,37.5;127.1,37.6"
            r = requests.get(test_url, timeout=3)
            if r.status_code == 200 and r.json().get("code") == "Ok":
                OSRM_MODE = "local"
                return f"{url}/route/v1/driving/"
        except:
            pass

    # 4. Fallback to public
    OSRM_MODE = "public"
    return OSRM_PUBLIC_URL

OSRM_URL = _detect_osrm_server()

# Base URL without path - for Table API, cost_matrix 등에서 공유
OSRM_BASE_URL = OSRM_URL.replace("/route/v1/driving/", "")


def print_routing_mode(fast_routing: bool = False):
    """Print current routing mode for user visibility."""
    if fast_routing:
        mode = "STRAIGHT LINE (fast, no road network)"
        icon = ">>>"
    elif OSRM_MODE == "local":
        mode = "LOCAL OSRM Docker (fast, accurate roads)"
        icon = "[*]"
    elif OSRM_MODE == "public":
        mode = "PUBLIC OSRM Server (slow, accurate roads)"
        icon = "[~]"
    else:
        mode = "UNKNOWN"
        icon = "[?]"

    print(f"\n{'='*50}")
    print(f"  {icon} Routing Mode: {mode}")
    print(f"{'='*50}\n")


def set_osrm_url(url: str):
    """Set the OSRM server URL."""
    global OSRM_URL
    OSRM_URL = url


# Get routing response from OSRM server
def get_res(point):
    status = 'defined'
    session = get_session()

    # Build OSRM request URL - viz mode (simplified geometry for visualization)
    params = '?overview=simplified&geometries=polyline&steps=false&annotations=false&alternatives=false'
    loc = f"{point[1]},{point[0]};{point[3]},{point[2]}"  # lon,lat;lon,lat format

    try:
        r = session.get(OSRM_URL + loc + params, timeout=10) 
    
        # Handle failed requests with fallback calculation
        if r.status_code != 200:
            return _create_fallback_result(point)

        res = r.json()
        return res, status

    except requests.exceptions.RequestException:
        # Network error - use fallback
        return _create_fallback_result(point)


def _create_fallback_result(point):
    """Create fallback result using straight-line distance."""
    status = 'undefined'

    # Calculate straight-line distance as fallback
    distance = calculate_straight_distance(point[0], point[1], point[2], point[3]) * 1000

    # Create simple route with origin and destination
    route = [[point[1], point[0]], [point[3], point[2]]]

    # Estimate duration based on average speed
    speed_km = 30  # km/h for general taxi
    speed = (speed_km * 1000 / 60)  # m/min
    duration = distance / speed

    timestamp = [0, duration]
    result = {'route': route, 'timestamp': timestamp, 'duration': duration, 'distance': distance}

    return result, status


# Extract duration and distance from OSRM response
def extract_duration_distance(res):
    duration = res['routes'][0]['duration'] / 60  # Convert to minutes
    distance = res['routes'][0]['distance']
    return duration, distance


# Extract route coordinates from OSRM response
def extract_route(res):
    route = polyline.decode(res['routes'][0]['geometry'])
    route = list(map(lambda data: [data[1], data[0]], route))  # Convert to [lon, lat] format
    return route


# Calculate timestamp for each route point based on distance
def extract_timestamp(route, duration):
    rt = np.array(route)
    rt = np.hstack([rt[:-1, :], rt[1:, :]])

    # Calculate distance proportions between consecutive points
    per = calculate_straight_distance(rt[:, 1], rt[:, 0], rt[:, 3], rt[:, 2])
    per = per / np.sum(per)

    # Distribute total duration proportionally
    timestamp = per * duration
    timestamp = np.hstack([np.array([0]), timestamp])
    timestamp = list(itertools.accumulate(timestamp)) 
    
    return timestamp
 

