# OSRM Setup

OSRM (Open Source Routing Machine) provides accurate street-level routing.

## Docker Setup (Recommended)

### 1. Start OSRM Server

```bash
docker-compose -f docker/docker-compose.osrm.yml up -d
```

### 2. Verify

```bash
curl http://localhost:5001/health
```

## Manual Setup

### 1. Download Map Data

```bash
# South Korea
wget https://download.geofabrik.de/asia/south-korea-latest.osm.pbf
```

### 2. Preprocess Data

```bash
# Extract
docker run -v $(pwd):/data osrm/osrm-backend \
  osrm-extract -p /opt/car.lua /data/south-korea-latest.osm.pbf

# Partition (MLD algorithm)
docker run -v $(pwd):/data osrm/osrm-backend \
  osrm-partition /data/south-korea-latest.osrm

# Customize
docker run -v $(pwd):/data osrm/osrm-backend \
  osrm-customize /data/south-korea-latest.osrm
```

### 3. Run Server

```bash
docker run -p 5001:5000 -v $(pwd):/data osrm/osrm-backend \
  osrm-routed --algorithm mld /data/south-korea-latest.osrm
```

## Multi-Instance Setup

For better performance, run multiple OSRM instances:

```yaml
# docker/docker-compose.osrm.yml
services:
  osrm-1:
    image: osrm/osrm-backend
    ports: ["5001:5000"]
  osrm-2:
    image: osrm/osrm-backend
    ports: ["5002:5000"]
  osrm-3:
    image: osrm/osrm-backend
    ports: ["5003:5000"]
  osrm-4:
    image: osrm/osrm-backend
    ports: ["5004:5000"]
```

DTUMOS automatically load-balances across available instances.

## Without OSRM

Use `--fast-routing` flag for straight-line routing (less accurate but no OSRM needed):

```bash
dtumos run --fast-routing
```
