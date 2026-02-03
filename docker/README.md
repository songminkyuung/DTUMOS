# OSRM Docker Setup for DTUMOS

## Quick Start

### 1. Download South Korea OSM Data

```bash
mkdir -p ../data/osrm
cd ../data/osrm
wget https://download.geofabrik.de/asia/south-korea-latest.osm.pbf
```

### 2. Preprocess with MLD Algorithm

```bash
# Extract
docker run -t -v $(pwd):/data osrm/osrm-backend \
  osrm-extract -p /opt/car.lua /data/south-korea-latest.osm.pbf

# Partition (MLD)
docker run -t -v $(pwd):/data osrm/osrm-backend \
  osrm-partition /data/south-korea-latest.osrm

# Customize (MLD)
docker run -t -v $(pwd):/data osrm/osrm-backend \
  osrm-customize /data/south-korea-latest.osrm
```

### 3. Start OSRM Servers

```bash
cd ../docker
docker-compose -f docker-compose.osrm.yml up -d
```

### 4. Verify

```bash
# Health check
curl http://localhost:5001/table/v1/driving/127.0,37.5;127.1,37.6

# Should return distance/duration matrix
```

## Configuration

### Scaling Instances

Edit `docker-compose.osrm.yml` to add/remove instances based on your CPU cores:

- 4 cores → 2 instances
- 8 cores → 4 instances
- 16 cores → 8 instances

### Table Size Limit

Default `--max-table-size=10000` allows 100x100 matrix per request.
Increase if needed, but watch memory usage.

### Shared Memory Mode (Advanced)

For maximum performance, use shared memory:

```bash
# Load data into shared memory (run once)
docker run -v $(pwd)/../data/osrm:/data --ipc=host osrm/osrm-backend \
  osrm-datastore /data/south-korea-latest.osrm

# Then modify docker-compose.osrm.yml:
# Add --shared-memory flag and remove file path from command
```

## Troubleshooting

### Out of Memory
- Reduce `--max-table-size`
- Use fewer instances
- Increase Docker memory limit

### Slow First Request
- First request loads data into memory
- Subsequent requests are faster
- Use shared memory mode to eliminate this

### Connection Refused
- Wait 10-30 seconds for startup
- Check logs: `docker-compose logs osrm-1`
