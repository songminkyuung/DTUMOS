import React, { useState, useMemo } from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js';
import { Line, Bar, Pie, Doughnut } from 'react-chartjs-2';
import '../css/dashboard.css';

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

/**
 * Dashboard view - Service Level & Fleet Operation charts
 * Replaces static Plotly dashboard with interactive Chart.js
 */
const Dashboard = ({ data, minTime, maxTime }) => {
  const [activeSection, setActiveSection] = useState('service');

  // Process time-series data for charts
  const processedData = useMemo(() => {
    if (!data.RESULT || data.RESULT.length === 0) {
      return null;
    }

    const results = data.RESULT;

    // Group by hour for hourly charts
    const hourlyData = {};
    results.forEach(r => {
      const hour = Math.floor(r.time / 60);
      if (!hourlyData[hour]) {
        hourlyData[hour] = {
          requests: 0,
          failures: 0,
          served: 0,
          waitingTimes: [],
          vehiclesActive: 0,
          vehiclesIdle: 0,
          count: 0
        };
      }
      hourlyData[hour].requests += r.waiting_passenger_num || 0;
      hourlyData[hour].failures += r.fail_passenger_cumNum ? 1 : 0;
      hourlyData[hour].vehiclesActive += (r.driving_vehicle_num || 0) + (r.dispatched_vehicle_num || 0);
      hourlyData[hour].vehiclesIdle += r.empty_vehicle_num || 0;
      hourlyData[hour].count += 1;
      if (r.average_waiting_time) {
        hourlyData[hour].waitingTimes.push(r.average_waiting_time);
      }
    });

    // Calculate averages
    Object.keys(hourlyData).forEach(hour => {
      const h = hourlyData[hour];
      if (h.count > 0) {
        h.vehiclesActive = Math.round(h.vehiclesActive / h.count);
        h.vehiclesIdle = Math.round(h.vehiclesIdle / h.count);
        h.avgWaitingTime = h.waitingTimes.length > 0
          ? h.waitingTimes.reduce((a, b) => a + b, 0) / h.waitingTimes.length
          : 0;
      }
    });

    // Summary statistics
    const totalRequests = results.reduce((sum, r) => sum + (r.waiting_passenger_num || 0), 0);
    const totalFailures = results[results.length - 1]?.fail_passenger_cumNum || 0;
    const avgWaitingTime = results.reduce((sum, r) => sum + (r.average_waiting_time || 0), 0) / results.length;

    // Waiting time distribution from last result
    const lastResult = results[results.length - 1];
    const waitingTimeDist = lastResult?.current_waiting_time_dict || {};

    return {
      hourlyData,
      hours: Object.keys(hourlyData).map(Number).sort((a, b) => a - b),
      summary: {
        totalRequests,
        totalFailures,
        serviceRate: totalRequests > 0 ? ((totalRequests - totalFailures) / totalRequests * 100).toFixed(1) : 0,
        avgWaitingTime: avgWaitingTime.toFixed(1),
      },
      waitingTimeDist
    };
  }, [data.RESULT]);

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

  const { hourlyData, hours, summary, waitingTimeDist } = processedData;

  // Chart configurations
  const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: { color: '#fff' }
      },
      title: {
        display: true,
        color: '#fff',
        font: { size: 14 }
      }
    },
    scales: {
      x: {
        ticks: { color: '#ccc' },
        grid: { color: 'rgba(255,255,255,0.1)' }
      },
      y: {
        ticks: { color: '#ccc' },
        grid: { color: 'rgba(255,255,255,0.1)' }
      }
    }
  };

  // Service Level Charts Data
  const hourlyRequestsChart = {
    labels: hours.map(h => `${h}:00`),
    datasets: [
      {
        label: 'Waiting Passengers',
        data: hours.map(h => hourlyData[h].requests),
        borderColor: 'rgb(75, 192, 192)',
        backgroundColor: 'rgba(75, 192, 192, 0.2)',
        fill: true,
        tension: 0.3
      },
      {
        label: 'Failures',
        data: hours.map(h => hourlyData[h].failures),
        borderColor: 'rgb(255, 99, 132)',
        backgroundColor: 'rgba(255, 99, 132, 0.2)',
        fill: true,
        tension: 0.3
      }
    ]
  };

  const waitingTimeChart = {
    labels: Object.keys(waitingTimeDist).map(k => `${k}-${Number(k)+10} min`),
    datasets: [{
      label: 'Passengers (%)',
      data: Object.values(waitingTimeDist),
      backgroundColor: 'rgba(54, 162, 235, 0.7)',
      borderColor: 'rgba(54, 162, 235, 1)',
      borderWidth: 1
    }]
  };

  // Fleet Charts Data
  const fleetUtilizationChart = {
    labels: hours.map(h => `${h}:00`),
    datasets: [
      {
        label: 'Active Vehicles',
        data: hours.map(h => hourlyData[h].vehiclesActive),
        backgroundColor: 'rgba(255, 99, 132, 0.7)',
        stack: 'stack0'
      },
      {
        label: 'Idle Vehicles',
        data: hours.map(h => hourlyData[h].vehiclesIdle),
        backgroundColor: 'rgba(128, 128, 128, 0.7)',
        stack: 'stack0'
      }
    ]
  };

  const serviceRateChart = {
    labels: ['Served', 'Failed'],
    datasets: [{
      data: [
        summary.totalRequests - summary.totalFailures,
        summary.totalFailures
      ],
      backgroundColor: [
        'rgba(75, 192, 192, 0.8)',
        'rgba(255, 99, 132, 0.8)'
      ],
      borderWidth: 0
    }]
  };

  return (
    <div className="dashboard-container">
      {/* Summary Cards */}
      <div className="summary-cards">
        <div className="summary-card">
          <div className="card-value">{summary.totalRequests}</div>
          <div className="card-label">Total Requests</div>
        </div>
        <div className="summary-card">
          <div className="card-value">{summary.serviceRate}%</div>
          <div className="card-label">Service Rate</div>
        </div>
        <div className="summary-card">
          <div className="card-value">{summary.avgWaitingTime} min</div>
          <div className="card-label">Avg Wait Time</div>
        </div>
        <div className="summary-card">
          <div className="card-value">{summary.totalFailures}</div>
          <div className="card-label">Total Failures</div>
        </div>
      </div>

      {/* Section Tabs */}
      <div className="section-tabs">
        <button
          className={`section-tab ${activeSection === 'service' ? 'active' : ''}`}
          onClick={() => setActiveSection('service')}
        >
          Service Level
        </button>
        <button
          className={`section-tab ${activeSection === 'fleet' ? 'active' : ''}`}
          onClick={() => setActiveSection('fleet')}
        >
          Fleet Operation
        </button>
      </div>

      {/* Charts Grid */}
      <div className="charts-grid">
        {activeSection === 'service' && (
          <>
            <div className="chart-card full-width">
              <h3>Hourly Requests & Failures</h3>
              <div className="chart-wrapper">
                <Line
                  data={hourlyRequestsChart}
                  options={{
                    ...chartOptions,
                    plugins: {
                      ...chartOptions.plugins,
                      title: { ...chartOptions.plugins.title, text: 'Passenger Requests Over Time' }
                    }
                  }}
                />
              </div>
            </div>
            <div className="chart-card">
              <h3>Waiting Time Distribution</h3>
              <div className="chart-wrapper">
                <Bar
                  data={waitingTimeChart}
                  options={{
                    ...chartOptions,
                    plugins: {
                      ...chartOptions.plugins,
                      title: { ...chartOptions.plugins.title, text: 'Passenger Waiting Time' }
                    },
                    scales: {
                      ...chartOptions.scales,
                      y: { ...chartOptions.scales.y, max: 100 }
                    }
                  }}
                />
              </div>
            </div>
            <div className="chart-card">
              <h3>Service Rate</h3>
              <div className="chart-wrapper">
                <Doughnut
                  data={serviceRateChart}
                  options={{
                    ...chartOptions,
                    plugins: {
                      ...chartOptions.plugins,
                      title: { ...chartOptions.plugins.title, text: 'Served vs Failed' }
                    }
                  }}
                />
              </div>
            </div>
          </>
        )}

        {activeSection === 'fleet' && (
          <>
            <div className="chart-card full-width">
              <h3>Fleet Utilization Over Time</h3>
              <div className="chart-wrapper">
                <Bar
                  data={fleetUtilizationChart}
                  options={{
                    ...chartOptions,
                    plugins: {
                      ...chartOptions.plugins,
                      title: { ...chartOptions.plugins.title, text: 'Vehicle Status by Hour' }
                    },
                    scales: {
                      ...chartOptions.scales,
                      x: { ...chartOptions.scales.x, stacked: true },
                      y: { ...chartOptions.scales.y, stacked: true }
                    }
                  }}
                />
              </div>
            </div>
            <div className="chart-card">
              <h3>Average Waiting Time by Hour</h3>
              <div className="chart-wrapper">
                <Line
                  data={{
                    labels: hours.map(h => `${h}:00`),
                    datasets: [{
                      label: 'Avg Waiting Time (min)',
                      data: hours.map(h => hourlyData[h].avgWaitingTime.toFixed(1)),
                      borderColor: 'rgb(255, 159, 64)',
                      backgroundColor: 'rgba(255, 159, 64, 0.2)',
                      fill: true,
                      tension: 0.3
                    }]
                  }}
                  options={chartOptions}
                />
              </div>
            </div>
            <div className="chart-card">
              <h3>Vehicle Distribution</h3>
              <div className="chart-wrapper">
                <Pie
                  data={{
                    labels: ['Dispatching', 'Occupied', 'Idle'],
                    datasets: [{
                      data: [
                        data.RESULT[data.RESULT.length - 1]?.dispatched_vehicle_num || 0,
                        data.RESULT[data.RESULT.length - 1]?.occupied_vehicle_num || 0,
                        data.RESULT[data.RESULT.length - 1]?.empty_vehicle_num || 0
                      ],
                      backgroundColor: [
                        'rgba(255, 20, 147, 0.8)',
                        'rgba(255, 255, 255, 0.8)',
                        'rgba(128, 128, 128, 0.8)'
                      ],
                      borderWidth: 0
                    }]
                  }}
                  options={chartOptions}
                />
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default Dashboard;
