"""
OSRM Docker Manager

Automatically start/stop OSRM Docker containers for simulation.
"""

import subprocess
import time
import requests
import os


class OSRMDockerManager:
    """Manage OSRM Docker containers."""

    def __init__(
        self,
        compose_file: str = "docker/docker-compose.osrm.yml",
        base_url: str = "http://localhost:5001",
        timeout: int = 60,
    ):
        self.compose_file = compose_file
        self.base_url = base_url
        self.timeout = timeout
        self._started_by_us = False

    def is_docker_available(self) -> bool:
        """Check if Docker is installed and running."""
        try:
            result = subprocess.run(
                ["docker", "info"],
                capture_output=True,
                timeout=10
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False

    def is_osrm_running(self) -> bool:
        """Check if OSRM server is responding using a simple route request."""
        try:
            # OSRM doesn't have /health endpoint, use a simple table request instead
            test_url = f"{self.base_url}/table/v1/driving/127.0,37.5;127.1,37.6"
            r = requests.get(test_url, timeout=3)
            if r.status_code == 200:
                data = r.json()
                return data.get("code") == "Ok"
            return False
        except:
            return False

    def is_data_available(self) -> bool:
        """Check if OSRM data files exist."""
        data_path = os.path.join(
            os.path.dirname(self.compose_file), "..", "data", "osrm"
        )
        osrm_file = os.path.join(data_path, "south-korea-latest.osrm")
        return os.path.exists(osrm_file)

    def start(self) -> bool:
        """Start OSRM Docker containers."""
        if self.is_osrm_running():
            print("[OSRM] Already running")
            return True

        if not self.is_docker_available():
            print("[OSRM] Docker not available")
            return False

        if not os.path.exists(self.compose_file):
            print(f"[OSRM] Compose file not found: {self.compose_file}")
            return False

        if not self.is_data_available():
            print("[OSRM] Data not found. Download Korea OSM data first:")
            print("  See CLAUDE.md for instructions")
            return False

        print("[OSRM] Starting Docker containers...")
        try:
            result = subprocess.run(
                ["docker-compose", "-f", self.compose_file, "up", "-d"],
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode != 0:
                print(f"[OSRM] Failed to start: {result.stderr}")
                return False
        except Exception as e:
            print(f"[OSRM] Error starting Docker: {e}")
            return False

        # Wait for OSRM to be ready
        print("[OSRM] Waiting for server to be ready...", end="", flush=True)
        start_time = time.time()
        while time.time() - start_time < self.timeout:
            if self.is_osrm_running():
                print(" Ready!")
                self._started_by_us = True
                return True
            print(".", end="", flush=True)
            time.sleep(2)

        print(" Timeout!")
        return False

    def stop(self):
        """Stop OSRM Docker containers (only if we started them)."""
        if not self._started_by_us:
            return

        print("[OSRM] Stopping Docker containers...")
        try:
            subprocess.run(
                ["docker-compose", "-f", self.compose_file, "down"],
                capture_output=True,
                timeout=30
            )
        except:
            pass

    def __enter__(self):
        """Context manager: start OSRM."""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager: stop OSRM if we started it."""
        self.stop()


def _check_osrm_server(base_url: str, timeout: int = 3) -> bool:
    """Check if OSRM server is responding using a simple table request."""
    try:
        test_url = f"{base_url}/table/v1/driving/127.0,37.5;127.1,37.6"
        r = requests.get(test_url, timeout=timeout)
        if r.status_code == 200:
            data = r.json()
            return data.get("code") == "Ok"
        return False
    except:
        return False


def ensure_osrm_running(compose_file: str = None) -> str:
    """
    Ensure OSRM is running and return the best available URL.

    Returns:
        OSRM base URL (local or public fallback)
    """
    # Check local servers
    local_urls = [
        ("http://localhost:5001", "local Docker (port 5001)"),
        ("http://localhost:5000", "local Docker (port 5000)"),
        ("http://127.0.0.1:5001", "local Docker (127.0.0.1:5001)"),
        ("http://127.0.0.1:5000", "local Docker (127.0.0.1:5000)"),
    ]

    for url, name in local_urls:
        if _check_osrm_server(url):
            print(f"[OSRM] Using {name}")
            return url

    # Try to start Docker if compose file provided
    if compose_file and os.path.exists(compose_file):
        manager = OSRMDockerManager(compose_file=compose_file)
        if manager.start():
            return "http://localhost:5001"

    # Fallback to public server
    public_url = "http://router.project-osrm.org"
    if _check_osrm_server(public_url, timeout=5):
        print(f"[OSRM] Using public server (slower)")
        return public_url

    print("[OSRM] No server available!")
    return None


# Quick test
if __name__ == "__main__":
    print("Testing OSRM Docker Manager...")

    manager = OSRMDockerManager()
    print(f"Docker available: {manager.is_docker_available()}")
    print(f"OSRM running: {manager.is_osrm_running()}")
    print(f"Data available: {manager.is_data_available()}")

    url = ensure_osrm_running()
    print(f"Best URL: {url}")
