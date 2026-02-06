import React, { useState, useMemo, useEffect } from 'react';
import Slider from '@mui/material/Slider';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js';
import { BoxPlotController, BoxAndWiskers } from '@sgratzl/chartjs-chart-boxplot';
import { Bar, Chart } from 'react-chartjs-2';  // Chart used for boxplot
import { latLngToCell, cellToLatLng } from 'h3-js';
import SpatialMap from './SpatialMap';
import '../css/dashboard.css';

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Title,
  Tooltip,
  Legend,
  Filler,
  BoxPlotController,
  BoxAndWiskers
);

const BIN_OPTIONS = [
  { value: 10, label: '10 min' },
  { value: 30, label: '30 min' },
  { value: 60, label: '1 hour' },
  { value: 180, label: '3 hours' },
];

const SPATIAL_METRICS = [
  { value: 'demand', label: 'Demand' },
  { value: 'failureRate', label: 'Failure Rate' },
  { value: 'avgWaitTime', label: 'Avg Wait' },
  { value: 'odFlow', label: 'O-D Flow' },
];

const H3_OPTIONS = [
  { value: 7, label: '7' },
  { value: 8, label: '8' },
  { value: 9, label: '9' },
  { value: 10, label: '10' },
];

const minutesToLabel = (mins) => {
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return `${h}:${String(m).padStart(2, '0')}`;
};

const percentile = (sorted, p) => {
  if (sorted.length === 0) return 0;
  const idx = Math.floor(sorted.length * p);
  return sorted[Math.min(idx, sorted.length - 1)];
};

/** Small summary stat block used in side panels */
const Stat = ({ value, label, color }) => (
  <div className="side-stat">
    <div className="side-stat-value" style={color ? { color } : undefined}>{value}</div>
    <div className="side-stat-label">{label}</div>
  </div>
);

const Dashboard = ({ data, minTime, maxTime, mapConfig }) => {
  const [activeSection, setActiveSection] = useState('service');
  const [binSize, setBinSize] = useState(60);
  const [spatialMetric, setSpatialMetric] = useState('demand');
  const [h3Resolution, setH3Resolution] = useState(9);
  const [spatialTimeRange, setSpatialTimeRange] = useState([minTime, maxTime]);
  const [flowConfig, setFlowConfig] = useState({
    opacity: 1.0,
    maxTopFlowsDisplayNum: 200,
    minFlowCount: 1,
    clusteringEnabled: true,
    clusteringAuto: true,
    clusteringLevel: 10,
    fadeEnabled: true,
    fadeAmount: 50,
    locationTotalsEnabled: true,
  });
  const [spatialScale, setSpatialScale] = useState('linear');

  // Sync range when simulation time range changes
  useEffect(() => {
    setSpatialTimeRange([minTime, maxTime]);
  }, [minTime, maxTime]);

  const processedData = useMemo(() => {
    if (!data.RESULT || data.RESULT.length === 0) return null;

    const results = data.RESULT;
    const passengers = data.PASSENGER_MARKER || [];
    const toBin = (time) => Math.floor(time / binSize);

    // --- Passenger aggregation ---
    const binnedRequests = {};
    const binnedFailures = {};
    const binnedServiceFailures = {};
    const binnedWaitingTimes = {};
    const servedWaitingTimes = [];
    let totalServiceFailures = 0;

    passengers.forEach(p => {
      const requestTime = p.timestamp?.[0];
      const endTime = p.timestamp?.[1];
      if (requestTime == null) return;

      const reqBin = toBin(requestTime);
      binnedRequests[reqBin] = (binnedRequests[reqBin] || 0) + 1;

      if (p.status === 0) {
        const failBin = endTime != null ? toBin(endTime) : reqBin;
        binnedFailures[failBin] = (binnedFailures[failBin] || 0) + 1;
      } else if (p.status === 1) {
        const waitTime = endTime != null ? endTime - requestTime : 0;
        servedWaitingTimes.push(waitTime);

        if (!binnedWaitingTimes[reqBin]) binnedWaitingTimes[reqBin] = [];
        binnedWaitingTimes[reqBin].push(parseFloat(waitTime.toFixed(1)));

        if (waitTime >= 30) {
          totalServiceFailures++;
          const sfBin = endTime != null ? toBin(endTime) : reqBin;
          binnedServiceFailures[sfBin] = (binnedServiceFailures[sfBin] || 0) + 1;
        }
      }
    });

    // --- Vehicle aggregation (3-state: dispatching/occupied/idle) ---
    const binnedVehicleData = {};
    results.forEach(r => {
      const bin = toBin(r.time);
      if (!binnedVehicleData[bin]) {
        binnedVehicleData[bin] = { dispatching: 0, occupied: 0, idle: 0, count: 0 };
      }
      binnedVehicleData[bin].dispatching += r.dispatched_vehicle_num || 0;
      binnedVehicleData[bin].occupied += r.occupied_vehicle_num || 0;
      binnedVehicleData[bin].idle += r.empty_vehicle_num || 0;
      binnedVehicleData[bin].count += 1;
    });

    Object.keys(binnedVehicleData).forEach(bin => {
      const d = binnedVehicleData[bin];
      if (d.count > 0) {
        d.dispatching = Math.round(d.dispatching / d.count);
        d.occupied = Math.round(d.occupied / d.count);
        d.idle = Math.round(d.idle / d.count);
      }
    });

    // --- Fleet / Operator metrics from DRIVER_TRIP ---
    const driverTrips = data.DRIVER_TRIP || [];
    const vehicleStats = {};
    driverTrips.forEach(t => {
      const vid = t.vehicle_id;
      if (!vehicleStats[vid]) vehicleStats[vid] = { passengers: new Set(), pickupTime: 0, occupiedTime: 0 };
      const ts = t.timestamp;
      const duration = ts && ts.length >= 2 ? ts[ts.length - 1] - ts[0] : 0;
      if (t.board === 0) {
        vehicleStats[vid].pickupTime += duration;
      } else if (t.board === 1) {
        vehicleStats[vid].passengers.add(t.passenger_id);
        vehicleStats[vid].occupiedTime += duration;
      }
    });

    const vehicleStatsArr = Object.entries(vehicleStats).map(([, s]) => ({
      passengers: s.passengers.size,
      pickupTime: parseFloat(s.pickupTime.toFixed(1)),
      occupiedTime: parseFloat(s.occupiedTime.toFixed(1)),
    }));

    // Trip count histogram
    const tripCounts = vehicleStatsArr.map(v => v.passengers).sort((a, b) => a - b);
    const tripCountFreq = {};
    tripCounts.forEach(c => { tripCountFreq[c] = (tripCountFreq[c] || 0) + 1; });
    const maxTripCount = tripCounts.length > 0 ? tripCounts[tripCounts.length - 1] : 0;
    const tripHistLabels = [];
    const tripHistValues = [];
    for (let i = 0; i <= maxTripCount; i++) {
      tripHistLabels.push(String(i));
      tripHistValues.push(tripCountFreq[i] || 0);
    }

    // Fleet time allocation (aggregate)
    const totalPickupTime = vehicleStatsArr.reduce((s, v) => s + v.pickupTime, 0);
    const totalOccupiedTime = vehicleStatsArr.reduce((s, v) => s + v.occupiedTime, 0);

    const allBinKeys = new Set([
      ...Object.keys(binnedRequests).map(Number),
      ...Object.keys(binnedVehicleData).map(Number),
    ]);
    const bins = [...allBinKeys].sort((a, b) => a - b);

    // --- Aggregate stats ---
    const totalRequests = passengers.length;
    const totalFailures = passengers.filter(p => p.status === 0).length;
    const sorted = [...servedWaitingTimes].sort((a, b) => a - b);
    const avgWait = sorted.length > 0 ? sorted.reduce((a, b) => a + b, 0) / sorted.length : 0;

    // Vehicle aggregate
    const vBins = Object.values(binnedVehicleData);
    const avgDispatching = vBins.length > 0
      ? Math.round(vBins.reduce((s, d) => s + d.dispatching, 0) / vBins.length) : 0;
    const avgOccupied = vBins.length > 0
      ? Math.round(vBins.reduce((s, d) => s + d.occupied, 0) / vBins.length) : 0;
    const avgIdle = vBins.length > 0
      ? Math.round(vBins.reduce((s, d) => s + d.idle, 0) / vBins.length) : 0;
    const totalFleet = avgDispatching + avgOccupied + avgIdle;

    // Trip count stats
    const totalTrips = tripCounts.reduce((a, b) => a + b, 0);
    const avgTrips = tripCounts.length > 0
      ? (totalTrips / tripCounts.length).toFixed(1) : '0';
    const deadMileageRatio = (totalPickupTime + totalOccupiedTime) > 0
      ? (totalPickupTime / (totalPickupTime + totalOccupiedTime) * 100).toFixed(1) : '0.0';

    return {
      binnedRequests, binnedFailures, binnedServiceFailures,
      binnedVehicleData, binnedWaitingTimes, bins,
      tripHistLabels, tripHistValues,
      totalPickupTime, totalOccupiedTime,
      vehicleCount: vehicleStatsArr.length,
      summary: {
        totalRequests,
        totalFailures,
        totalServiceFailures,
        totalServed: totalRequests - totalFailures,
        serviceRate: totalRequests > 0 ? ((totalRequests - totalFailures) / totalRequests * 100).toFixed(1) : '0.0',
        reqFailRate: totalRequests > 0 ? (totalFailures / totalRequests * 100).toFixed(1) : '0.0',
        svcFailRate: totalRequests > 0 ? (totalServiceFailures / totalRequests * 100).toFixed(1) : '0.0',
        avgWait: avgWait.toFixed(1),
        medianWait: percentile(sorted, 0.5).toFixed(1),
        q1Wait: percentile(sorted, 0.25).toFixed(1),
        q3Wait: percentile(sorted, 0.75).toFixed(1),
        avgDispatching,
        avgOccupied,
        avgIdle,
        utilization: totalFleet > 0
          ? ((avgDispatching + avgOccupied) / totalFleet * 100).toFixed(1) : '0.0',
        minTrips: tripCounts.length > 0 ? tripCounts[0] : 0,
        maxTrips: maxTripCount,
        avgTrips,
        medianTrips: percentile(tripCounts, 0.5),
        totalTrips,
        deadMileageRatio,
      },
    };
  }, [data.RESULT, data.PASSENGER_MARKER, data.DRIVER_TRIP, binSize]);

  // --- Spatial analysis data (separate memo for performance) ---
  const spatialData = useMemo(() => {
    const passengers = data.PASSENGER_MARKER || [];
    if (passengers.length === 0) return { hexData: [], flowmapData: { locations: [], flows: [] }, stats: {} };

    // Filter by time range
    let filtered = passengers;
    const isFullRange = spatialTimeRange[0] <= minTime && spatialTimeRange[1] >= maxTime;
    if (!isFullRange) {
      filtered = passengers.filter(p => {
        const t = p.timestamp?.[0];
        return t != null && t >= spatialTimeRange[0] && t <= spatialTimeRange[1];
      });
    }

    // H3 aggregation by origin cell
    const cells = {};
    filtered.forEach(p => {
      if (!p.location) return;
      const [lon, lat] = p.location;
      try {
        const h3 = latLngToCell(lat, lon, h3Resolution);
        if (!cells[h3]) cells[h3] = { total: 0, failed: 0, waitTimes: [] };
        cells[h3].total++;
        if (p.status === 0) cells[h3].failed++;
        if (p.status === 1 && p.timestamp?.[1] != null) {
          cells[h3].waitTimes.push(p.timestamp[1] - p.timestamp[0]);
        }
      } catch (e) { /* skip invalid coords */ }
    });

    const hexData = Object.entries(cells).map(([h3Index, d]) => ({
      h3Index,
      count: d.total,
      failureRate: d.total > 0 ? d.failed / d.total * 100 : 0,
      avgWaitTime: d.waitTimes.length > 0
        ? d.waitTimes.reduce((a, b) => a + b, 0) / d.waitTimes.length : 0,
    }));

    // OD flow - build flowmap data (locations + flows for flowmap.gl)
    // Primary: PASSENGER_MARKER with destination field
    // Fallback: DRIVER_TRIP (board=1) trip[0] → trip[-1]
    const odPairs = {};
    const locationSet = {};

    const hasDestination = filtered.some(p => p.destination);
    if (hasDestination) {
      filtered.forEach(p => {
        if (!p.destination || p.status !== 1) return;
        const [oLon, oLat] = p.location;
        const [dLon, dLat] = p.destination;
        try {
          const oH3 = latLngToCell(oLat, oLon, h3Resolution);
          const dH3 = latLngToCell(dLat, dLon, h3Resolution);
          if (oH3 === dH3) return;
          locationSet[oH3] = true;
          locationSet[dH3] = true;
          const key = `${oH3}_${dH3}`;
          if (!odPairs[key]) odPairs[key] = { origin: oH3, dest: dH3, count: 0 };
          odPairs[key].count++;
        } catch (e) {}
      });
    } else {
      // Fallback: extract OD from DRIVER_TRIP occupied legs
      const trips = (data.DRIVER_TRIP || []).filter(t => t.board === 1 && t.trip?.length >= 2);
      const timeFiltered = isFullRange ? trips : trips.filter(t => {
        const ts = t.timestamp?.[0];
        return ts != null && ts >= spatialTimeRange[0] && ts <= spatialTimeRange[1];
      });
      timeFiltered.forEach(t => {
        const [oLon, oLat] = t.trip[0];
        const [dLon, dLat] = t.trip[t.trip.length - 1];
        try {
          const oH3 = latLngToCell(oLat, oLon, h3Resolution);
          const dH3 = latLngToCell(dLat, dLon, h3Resolution);
          if (oH3 === dH3) return;
          locationSet[oH3] = true;
          locationSet[dH3] = true;
          const key = `${oH3}_${dH3}`;
          if (!odPairs[key]) odPairs[key] = { origin: oH3, dest: dH3, count: 0 };
          odPairs[key].count++;
        } catch (e) {}
      });
    }

    const flowLocations = Object.keys(locationSet).map(h3 => {
      const [lat, lon] = cellToLatLng(h3);
      return { id: h3, lat, lon, name: h3.slice(-4) };
    });
    const flows = Object.values(odPairs);
    const flowmapData = { locations: flowLocations, flows };

    // Summary stats
    const totalFailed = filtered.filter(p => p.status === 0).length;
    const maxCount = hexData.length > 0 ? Math.max(...hexData.map(h => h.count)) : 0;
    const maxFailRate = hexData.length > 0 ? Math.max(...hexData.map(h => h.failureRate)) : 0;
    const maxWait = hexData.length > 0 ? Math.max(...hexData.map(h => h.avgWaitTime)) : 0;
    const cellsWithFail = hexData.filter(h => h.failureRate > 0).length;

    const topFlow = flows.length > 0
      ? Math.max(...flows.map(f => f.count)) : 0;

    return {
      hexData,
      flowmapData,
      stats: {
        totalRequests: filtered.length,
        totalFailed,
        cellCount: hexData.length,
        maxCount,
        maxFailRate: maxFailRate.toFixed(1),
        maxWait: maxWait.toFixed(1),
        cellsWithFail,
        odPairs: flows.length,
        topFlow,
        locationCount: flowLocations.length,
      },
    };
  }, [data.PASSENGER_MARKER, data.DRIVER_TRIP, h3Resolution, spatialTimeRange, minTime, maxTime]);

  if (!processedData) {
    return (
      <div className="dashboard-container">
        <div className="dashboard-empty">
          <h2>No Data Available</h2>
          <p>Run a simulation to see dashboard analytics</p>
        </div>
      </div>
    );
  }

  const { binnedRequests, binnedFailures, binnedServiceFailures,
          binnedVehicleData, binnedWaitingTimes, bins, summary,
          tripHistLabels, tripHistValues,
          totalPickupTime, totalOccupiedTime, vehicleCount } = processedData;

  const binLabels = bins.map(b => minutesToLabel(b * binSize));

  // Common chart options
  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { labels: { color: '#fff' } },
      title: { display: true, color: '#fff', font: { size: 14 } }
    },
    scales: {
      x: { ticks: { color: '#ccc' }, grid: { color: 'rgba(255,255,255,0.1)' } },
      y: { ticks: { color: '#ccc' }, grid: { color: 'rgba(255,255,255,0.1)' } }
    }
  };

  // --- Chart 1: Requests & Failures ---
  const requestsChartData = {
    labels: binLabels,
    datasets: [
      {
        label: 'Total Requests',
        data: bins.map(b => binnedRequests[b] || 0),
        backgroundColor: 'rgba(180, 180, 180, 0.6)',
        borderColor: 'rgba(180, 180, 180, 0.8)',
        borderWidth: 1, order: 2,
      },
      {
        label: 'Failed Requests',
        data: bins.map(b => binnedFailures[b] || 0),
        backgroundColor: 'rgba(255, 99, 132, 0.8)',
        borderColor: 'rgba(255, 99, 132, 1)',
        borderWidth: 1, order: 1,
      }
    ]
  };

  const requestsChartOptions = {
    ...chartOptions,
    plugins: {
      ...chartOptions.plugins,
      title: { ...chartOptions.plugins.title, text: 'Requests & Failures' },
      tooltip: {
        callbacks: {
          afterBody: (items) => {
            const idx = items[0]?.dataIndex;
            if (idx == null) return '';
            const bin = bins[idx];
            const req = binnedRequests[bin] || 0;
            const fail = binnedFailures[bin] || 0;
            return `Failure Rate: ${req > 0 ? (fail / req * 100).toFixed(1) : '0.0'}%`;
          }
        }
      }
    },
    scales: {
      ...chartOptions.scales,
      x: { ...chartOptions.scales.x, stacked: false },
      y: { ...chartOptions.scales.y, stacked: false, beginAtZero: true }
    }
  };

  // --- Chart 2: Service Level Analysis ---
  const serviceLevelData = {
    labels: binLabels,
    datasets: [
      {
        type: 'bar', label: 'Requests',
        data: bins.map(b => binnedRequests[b] || 0),
        backgroundColor: 'rgba(54, 162, 235, 0.6)',
        borderColor: 'rgba(54, 162, 235, 0.8)',
        borderWidth: 1, yAxisID: 'y', order: 3,
      },
      {
        type: 'line', label: 'Request Failure %',
        data: bins.map(b => {
          const req = binnedRequests[b] || 0;
          const fail = binnedFailures[b] || 0;
          return req > 0 ? parseFloat((fail / req * 100).toFixed(1)) : 0;
        }),
        borderColor: 'rgb(255, 99, 132)', borderWidth: 2,
        pointRadius: 3, tension: 0.3, yAxisID: 'y1', order: 1,
      },
      {
        type: 'line', label: 'Service Failure %',
        data: bins.map(b => {
          const req = binnedRequests[b] || 0;
          const sf = binnedServiceFailures[b] || 0;
          return req > 0 ? parseFloat((sf / req * 100).toFixed(1)) : 0;
        }),
        borderColor: 'rgb(255, 159, 64)', borderWidth: 2,
        borderDash: [5, 5], pointRadius: 3, tension: 0.3, yAxisID: 'y1', order: 2,
      }
    ]
  };

  const serviceLevelOptions = {
    ...chartOptions,
    plugins: { ...chartOptions.plugins, title: { ...chartOptions.plugins.title, text: 'Service Level Analysis' } },
    scales: {
      x: { ...chartOptions.scales.x },
      y: {
        type: 'linear', position: 'left',
        ticks: { color: '#ccc' }, grid: { color: 'rgba(255,255,255,0.1)' },
        title: { display: true, text: 'Requests', color: '#ccc' }, beginAtZero: true,
      },
      y1: {
        type: 'linear', position: 'right',
        ticks: { color: '#ccc', callback: (v) => `${v}%` },
        grid: { drawOnChartArea: false },
        title: { display: true, text: 'Failure Rate (%)', color: '#ccc' },
        min: 0, max: 100,
      }
    }
  };

  // --- Chart 3: Waiting Time Boxplot ---
  const boxplotBins = bins.filter(b => binnedWaitingTimes[b]?.length > 0);
  let whiskerMax = 0;
  boxplotBins.forEach(b => {
    const sorted = [...binnedWaitingTimes[b]].sort((a, c) => a - c);
    const q1 = percentile(sorted, 0.25);
    const q3 = percentile(sorted, 0.75);
    const upper = q3 + 1.5 * (q3 - q1);
    const maxInRange = sorted.filter(v => v <= upper).pop() || q3;
    if (maxInRange > whiskerMax) whiskerMax = maxInRange;
  });
  const yMaxBoxplot = Math.ceil(whiskerMax * 1.1) || 10;

  const boxplotData = {
    labels: boxplotBins.map(b => minutesToLabel(b * binSize)),
    datasets: [{
      label: 'Waiting Time (min)',
      data: boxplotBins.map(b => binnedWaitingTimes[b]),
      backgroundColor: 'rgba(54, 162, 235, 0.5)',
      borderColor: 'rgba(54, 162, 235, 1)',
      borderWidth: 1, outlierRadius: 0, itemRadius: 0, medianColor: '#fff', meanRadius: 0,
    }]
  };

  const boxplotOptions = {
    ...chartOptions,
    plugins: { ...chartOptions.plugins, title: { ...chartOptions.plugins.title, text: 'Waiting Time Distribution (min)' } },
    scales: {
      ...chartOptions.scales,
      y: { ...chartOptions.scales.y, beginAtZero: true, max: yMaxBoxplot,
        title: { display: true, text: 'Minutes', color: '#ccc' } }
    }
  };

  // --- Fleet Charts ---
  const fleetStatusData = {
    labels: binLabels,
    datasets: [
      { label: 'Dispatching', data: bins.map(b => binnedVehicleData[b]?.dispatching || 0),
        backgroundColor: 'rgba(255, 20, 147, 0.7)', stack: 'stack0' },
      { label: 'Occupied', data: bins.map(b => binnedVehicleData[b]?.occupied || 0),
        backgroundColor: 'rgba(0, 200, 255, 0.7)', stack: 'stack0' },
      { label: 'Idle', data: bins.map(b => binnedVehicleData[b]?.idle || 0),
        backgroundColor: 'rgba(128, 128, 128, 0.7)', stack: 'stack0' },
    ]
  };

  const tripHistData = {
    labels: tripHistLabels,
    datasets: [{
      label: 'Vehicles',
      data: tripHistValues,
      backgroundColor: 'rgba(75, 192, 192, 0.7)',
      borderColor: 'rgba(75, 192, 192, 1)',
      borderWidth: 1,
    }]
  };

  // Fleet time allocation percentages
  const totalActiveTime = totalPickupTime + totalOccupiedTime;
  const pickupPct = totalActiveTime > 0 ? totalPickupTime / totalActiveTime * 100 : 0;
  const occupiedPct = totalActiveTime > 0 ? totalOccupiedTime / totalActiveTime * 100 : 0;

  // --- Service Breakdown segments ---
  const servedPct = parseFloat(summary.serviceRate);
  const reqFailPct = parseFloat(summary.reqFailRate);
  const svcFailPct = parseFloat(summary.svcFailRate);
  const servedOkPct = Math.max(0, servedPct - svcFailPct);

  return (
    <div className="dashboard-container">
      {/* Section Tabs + Time Interval Selector */}
      <div className="section-tabs">
        <button className={`section-tab ${activeSection === 'service' ? 'active' : ''}`}
          onClick={() => setActiveSection('service')}>Service Level</button>
        <button className={`section-tab ${activeSection === 'fleet' ? 'active' : ''}`}
          onClick={() => setActiveSection('fleet')}>Fleet Operation</button>
        <button className={`section-tab ${activeSection === 'spatial' ? 'active' : ''}`}
          onClick={() => setActiveSection('spatial')}>Spatial Analysis</button>
        {activeSection !== 'spatial' && (
          <div className="bin-selector">
            {BIN_OPTIONS.map(opt => (
              <button key={opt.value}
                className={`bin-btn ${binSize === opt.value ? 'active' : ''}`}
                onClick={() => setBinSize(opt.value)}>{opt.label}</button>
            ))}
          </div>
        )}
      </div>

      {/* Charts */}
      <div className="charts-grid">
        {activeSection === 'service' && (
          <>
            {/* Summary Cards */}
            <div className="summary-cards full-width">
              <div className="summary-card">
                <div className="card-value">{summary.totalRequests}</div>
                <div className="card-label">Total Requests</div>
              </div>
              <div className="summary-card">
                <div className="card-value">{summary.serviceRate}%</div>
                <div className="card-label">Service Rate</div>
              </div>
              <div className="summary-card">
                <div className="card-value">{summary.avgWait} min</div>
                <div className="card-label">Avg Wait Time</div>
              </div>
              <div className="summary-card">
                <div className="card-value">{summary.totalFailures}</div>
                <div className="card-label">Total Failures</div>
              </div>
            </div>

            {/* Requests & Failures */}
            <div className="chart-card full-width">
              <h3>Requests & Failures</h3>
              <div className="chart-with-summary">
                <div className="chart-main"><div className="chart-wrapper">
                  <Bar data={requestsChartData} options={requestsChartOptions} />
                </div></div>
                <div className="chart-summary-panel">
                  <Stat value={summary.totalRequests} label="Total" />
                  <Stat value={summary.totalFailures} label="Failed" color="#ff6384" />
                  <Stat value={`${summary.reqFailRate}%`} label="Failure Rate" />
                </div>
              </div>
            </div>

            {/* Service Level Analysis */}
            <div className="chart-card full-width">
              <h3>Service Level Analysis</h3>
              <div className="chart-with-summary">
                <div className="chart-main"><div className="chart-wrapper">
                  <Bar data={serviceLevelData} options={serviceLevelOptions} />
                </div></div>
                <div className="chart-summary-panel">
                  <Stat value={`${summary.reqFailRate}%`} label="Req. Failure" color="#ff6384" />
                  <Stat value={`${summary.svcFailRate}%`} label="Svc. Failure" color="#ff9f40" />
                  <Stat value={summary.totalServiceFailures} label="Svc. Failed" />
                </div>
              </div>
            </div>

            {/* Waiting Time Boxplot */}
            <div className="chart-card full-width">
              <h3>Waiting Time Distribution</h3>
              <div className="chart-with-summary">
                <div className="chart-main"><div className="chart-wrapper">
                  <Chart type="boxplot" data={boxplotData} options={boxplotOptions} />
                </div></div>
                <div className="chart-summary-panel">
                  <Stat value={`${summary.medianWait}`} label="Median (min)" />
                  <Stat value={`${summary.avgWait}`} label="Mean (min)" />
                  <Stat value={`${summary.q1Wait}`} label="Q1 (min)" />
                  <Stat value={`${summary.q3Wait}`} label="Q3 (min)" />
                </div>
              </div>
            </div>

            {/* Service Breakdown (replaces Doughnut) */}
            <div className="chart-card full-width">
              <h3>Service Breakdown</h3>
              <div className="service-breakdown">
                <div className="gauge-bar">
                  {servedOkPct > 0 && (
                    <div className="gauge-seg served-ok" style={{ width: `${servedOkPct}%` }}>
                      {servedOkPct >= 8 ? `${servedOkPct.toFixed(1)}%` : ''}
                    </div>
                  )}
                  {svcFailPct > 0 && (
                    <div className="gauge-seg svc-fail" style={{ width: `${svcFailPct}%` }}>
                      {svcFailPct >= 5 ? `${svcFailPct.toFixed(1)}%` : ''}
                    </div>
                  )}
                  {reqFailPct > 0 && (
                    <div className="gauge-seg req-fail" style={{ width: `${reqFailPct}%` }}>
                      {reqFailPct >= 5 ? `${reqFailPct.toFixed(1)}%` : ''}
                    </div>
                  )}
                </div>
                <div className="gauge-legend">
                  <div className="gauge-legend-item">
                    <span className="gauge-dot served-ok" />
                    <span>Served ({summary.totalServed})</span>
                  </div>
                  <div className="gauge-legend-item">
                    <span className="gauge-dot svc-fail" />
                    <span>Svc. Failed ({summary.totalServiceFailures})</span>
                  </div>
                  <div className="gauge-legend-item">
                    <span className="gauge-dot req-fail" />
                    <span>Req. Failed ({summary.totalFailures})</span>
                  </div>
                </div>
              </div>
            </div>
          </>
        )}

        {activeSection === 'fleet' && (
          <>
            {/* Fleet Status */}
            <div className="chart-card full-width">
              <h3>Fleet Status</h3>
              <div className="chart-with-summary">
                <div className="chart-main"><div className="chart-wrapper">
                  <Bar data={fleetStatusData} options={{
                    ...chartOptions,
                    plugins: { ...chartOptions.plugins, title: { ...chartOptions.plugins.title, text: 'Vehicle Status Over Time' } },
                    scales: { ...chartOptions.scales,
                      x: { ...chartOptions.scales.x, stacked: true },
                      y: { ...chartOptions.scales.y, stacked: true, beginAtZero: true,
                        title: { display: true, text: 'Vehicles', color: '#ccc' } } }
                  }} />
                </div></div>
                <div className="chart-summary-panel">
                  <Stat value={summary.avgDispatching} label="Avg Dispatching" color="#ff1493" />
                  <Stat value={summary.avgOccupied} label="Avg Occupied" color="#00c8ff" />
                  <Stat value={summary.avgIdle} label="Avg Idle" />
                  <Stat value={`${summary.utilization}%`} label="Utilization" />
                </div>
              </div>
            </div>

            {/* Trips per Vehicle */}
            <div className="chart-card full-width">
              <h3>Trips per Vehicle</h3>
              <div className="chart-with-summary">
                <div className="chart-main"><div className="chart-wrapper">
                  <Bar data={tripHistData} options={{
                    ...chartOptions,
                    plugins: { ...chartOptions.plugins, title: { ...chartOptions.plugins.title, text: 'Workload Distribution' } },
                    scales: { ...chartOptions.scales,
                      x: { ...chartOptions.scales.x,
                        title: { display: true, text: 'Passengers Served', color: '#ccc' } },
                      y: { ...chartOptions.scales.y, beginAtZero: true,
                        title: { display: true, text: 'Number of Vehicles', color: '#ccc' } } }
                  }} />
                </div></div>
                <div className="chart-summary-panel">
                  <Stat value={summary.totalTrips} label="Total Trips" />
                  <Stat value={`${summary.minTrips}–${summary.maxTrips}`} label="Min–Max" />
                  <Stat value={summary.avgTrips} label="Avg/Vehicle" />
                  <Stat value={summary.medianTrips} label="Median" />
                </div>
              </div>
            </div>

            {/* Fleet Time Allocation */}
            <div className="chart-card full-width">
              <h3>Fleet Time Allocation</h3>
              <div className="chart-with-summary">
                <div className="chart-main">
                  <div className="service-breakdown">
                    <div className="gauge-bar">
                      {pickupPct > 0 && (
                        <div className="gauge-seg" style={{ width: `${pickupPct}%`, background: 'rgba(255, 20, 147, 0.85)' }}>
                          {pickupPct >= 8 ? `${pickupPct.toFixed(1)}%` : ''}
                        </div>
                      )}
                      {occupiedPct > 0 && (
                        <div className="gauge-seg" style={{ width: `${occupiedPct}%`, background: 'rgba(0, 200, 255, 0.85)' }}>
                          {occupiedPct >= 8 ? `${occupiedPct.toFixed(1)}%` : ''}
                        </div>
                      )}
                    </div>
                    <div className="gauge-legend">
                      <div className="gauge-legend-item">
                        <span className="gauge-dot" style={{ background: 'rgba(255, 20, 147, 0.85)' }} />
                        <span>Pickup / Deadhead ({Math.round(totalPickupTime)} min)</span>
                      </div>
                      <div className="gauge-legend-item">
                        <span className="gauge-dot" style={{ background: 'rgba(0, 200, 255, 0.85)' }} />
                        <span>Occupied / Productive ({Math.round(totalOccupiedTime)} min)</span>
                      </div>
                    </div>
                  </div>
                </div>
                <div className="chart-summary-panel">
                  <Stat value={vehicleCount} label="Active Vehicles" />
                  <Stat value={`${summary.deadMileageRatio}%`} label="Dead Mileage" color="#ff1493" />
                  <Stat value={`${(100 - parseFloat(summary.deadMileageRatio)).toFixed(1)}%`} label="Productive" color="#00c8ff" />
                </div>
              </div>
            </div>
          </>
        )}

        {activeSection === 'spatial' && (
          <>
            {/* Spatial Controls */}
            <div className="chart-card full-width spatial-controls-card">
              <div className="spatial-controls">
                <div className="spatial-control-group">
                  <span className="control-label">Metric</span>
                  <div className="btn-group">
                    {SPATIAL_METRICS.map(m => (
                      <button key={m.value}
                        className={`bin-btn ${spatialMetric === m.value ? 'active' : ''}`}
                        onClick={() => setSpatialMetric(m.value)}>{m.label}</button>
                    ))}
                  </div>
                </div>
                <div className="spatial-control-group">
                  <span className="control-label">H3 Res</span>
                  <div className="btn-group">
                    {H3_OPTIONS.map(o => (
                      <button key={o.value}
                        className={`bin-btn ${h3Resolution === o.value ? 'active' : ''}`}
                        onClick={() => setH3Resolution(o.value)}>{o.label}</button>
                    ))}
                  </div>
                </div>
                {spatialMetric !== 'odFlow' && (
                  <div className="spatial-control-group">
                    <span className="control-label">Scale</span>
                    <div className="btn-group">
                      <button className={`bin-btn ${spatialScale === 'linear' ? 'active' : ''}`}
                        onClick={() => setSpatialScale('linear')}>Linear</button>
                      <button className={`bin-btn ${spatialScale === 'log' ? 'active' : ''}`}
                        onClick={() => setSpatialScale('log')}>Log</button>
                    </div>
                  </div>
                )}
                <div className="spatial-control-group spatial-time-group">
                  <span className="control-label">Time</span>
                  <span className="time-range-label">
                    {minutesToLabel(spatialTimeRange[0])} – {minutesToLabel(spatialTimeRange[1])}
                  </span>
                  <button className="bin-btn"
                    onClick={() => {
                      const w = spatialTimeRange[1] - spatialTimeRange[0];
                      const s = Math.max(minTime, spatialTimeRange[0] - 10);
                      setSpatialTimeRange([s, s + w]);
                    }}
                    disabled={spatialTimeRange[0] <= minTime}
                    style={{ padding: '6px 8px', fontSize: 11 }}>{'\u25C0'}</button>
                  <div className="time-slider-wrap">
                    <Slider
                      value={spatialTimeRange}
                      onChange={(_, val) => setSpatialTimeRange(val)}
                      min={minTime}
                      max={maxTime}
                      step={10}
                      valueLabelDisplay="auto"
                      valueLabelFormat={minutesToLabel}
                      disableSwap
                      sx={{
                        color: '#00d4ff',
                        '& .MuiSlider-rail': { background: 'rgba(255,255,255,0.15)', height: 4 },
                        '& .MuiSlider-track': { height: 4, cursor: 'grab' },
                        '& .MuiSlider-thumb': { width: 14, height: 14, background: '#fff' },
                        '& .MuiSlider-valueLabel': {
                          background: 'rgba(0,0,0,0.8)', fontSize: 11, borderRadius: '4px',
                        },
                      }}
                    />
                  </div>
                  <button className="bin-btn"
                    onClick={() => {
                      const w = spatialTimeRange[1] - spatialTimeRange[0];
                      const e = Math.min(maxTime, spatialTimeRange[1] + 10);
                      setSpatialTimeRange([e - w, e]);
                    }}
                    disabled={spatialTimeRange[1] >= maxTime}
                    style={{ padding: '6px 8px', fontSize: 11 }}>{'\u25B6'}</button>
                  <button className="bin-btn"
                    onClick={() => setSpatialTimeRange([minTime, maxTime])}
                    style={{ marginLeft: 4, fontSize: 11 }}>Reset</button>
                </div>
              </div>
            </div>

            {/* Map + Summary */}
            <div className="chart-card full-width spatial-map-card">
              <div className="chart-with-summary">
                <div className="chart-main">
                  <div className="spatial-map-wrapper">
                    {mapConfig?.MAPBOX_TOKEN ? (
                      <SpatialMap
                        hexData={spatialData.hexData}
                        flowmapData={spatialData.flowmapData}
                        metric={spatialMetric}
                        mapConfig={mapConfig}
                        flowConfig={flowConfig}
                        onFlowConfigChange={setFlowConfig}
                        colorScale={spatialScale}
                      />
                    ) : (
                      <div className="dashboard-empty" style={{ height: '100%' }}>
                        <h2>Mapbox Token Required</h2>
                        <p>Set MAPBOX_TOKEN in .env to enable spatial analysis</p>
                      </div>
                    )}
                  </div>
                </div>
                <div className="chart-summary-panel">
                  {spatialMetric === 'demand' && (
                    <>
                      <Stat value={spatialData.stats.totalRequests} label="Requests" />
                      <Stat value={spatialData.stats.cellCount} label="H3 Cells" />
                      <Stat value={spatialData.stats.maxCount} label="Max / Cell" color="#ff4444" />
                    </>
                  )}
                  {spatialMetric === 'failureRate' && (
                    <>
                      <Stat value={spatialData.stats.totalFailed} label="Total Failed" color="#ff6384" />
                      <Stat value={`${spatialData.stats.maxFailRate}%`} label="Max Rate" color="#ff4444" />
                      <Stat value={spatialData.stats.cellsWithFail} label="Cells w/ Fail" />
                    </>
                  )}
                  {spatialMetric === 'avgWaitTime' && (
                    <>
                      <Stat value={spatialData.stats.totalRequests} label="Requests" />
                      <Stat value={`${spatialData.stats.maxWait} min`} label="Max Wait" color="#ff4444" />
                      <Stat value={spatialData.stats.cellCount} label="H3 Cells" />
                    </>
                  )}
                  {spatialMetric === 'odFlow' && (
                    <>
                      <Stat value={spatialData.stats.locationCount} label="Locations" />
                      <Stat value={spatialData.stats.odPairs} label="O-D Pairs" />
                      <Stat value={spatialData.stats.topFlow} label="Top Flow" color="#00c8ff" />
                    </>
                  )}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default Dashboard;
