import numpy as np
import itertools
import requests
import polyline
import warnings
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from modules.utils.distance_utils import calculate_straight_distance
from modules.routing.cache import cached_route, get_route_cache, configure_cache

warnings.filterwarnings('ignore')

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

        
# OSRM server configuration
OSRM_LOCAL_URL = "http://127.0.0.1:5000/route/v1/driving/"
OSRM_PUBLIC_URL = "http://router.project-osrm.org/route/v1/driving/"

# Default to local server, fallback to public
OSRM_URL = OSRM_LOCAL_URL


def set_osrm_url(url: str):
    """Set the OSRM server URL."""
    global OSRM_URL
    OSRM_URL = url


# Get routing response from OSRM server
def get_res(point):
    status = 'defined'
    session = get_session()

    # Build OSRM request URL
    overview = '?overview=full'
    loc = f"{point[1]},{point[0]};{point[3]},{point[2]}"  # lon,lat;lon,lat format

    try:
        r = session.get(OSRM_URL + loc + overview, timeout=10) 
    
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
 

