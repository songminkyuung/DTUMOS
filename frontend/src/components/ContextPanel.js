import React, { useMemo } from 'react';
import { Bar, Line } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  LineElement,
  PointElement,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';
import '../css/context-panel.css';

ChartJS.register(
  CategoryScale, LinearScale, BarElement, LineElement,
  PointElement, Title, Tooltip, Legend
);

const COLORS = [
  '#e94560', '#00d4ff', '#2ea043', '#f0ad4e',
  '#a855f7', '#ec4899', '#14b8a6', '#f97316',
];

const KPI_LABELS = {
  service_rate: { label: '서비스율', unit: '%', better: 'higher' },
  avg_wait: { label: '평균 대기', unit: '분', better: 'lower' },
  max_wait: { label: '최대 대기', unit: '분', better: 'lower' },
  total_passengers: { label: '총 승객', unit: '명', better: null },
  served_passengers: { label: '서비스 완료', unit: '명', better: 'higher' },
  failed_passengers: { label: '실패 승객', unit: '명', better: 'lower' },
  num_vehicles: { label: '차량 수', unit: '대', better: null },
  peak_waiting: { label: '피크 대기', unit: '명', better: 'lower' },
};

/**
 * Context panel showing KPI comparison table and mini charts.
 */
const ContextPanel = ({ data, onClose }) => {
  const isComparison = data.length > 1;

  // Find best value for each KPI
  const bestValues = useMemo(() => {
    if (!isComparison) return {};
    const best = {};
    Object.entries(KPI_LABELS).forEach(([key, meta]) => {
      if (!meta.better) return;
      const values = data.map((d) => d[key]).filter((v) => v != null);
      if (values.length === 0) return;
      best[key] = meta.better === 'higher' ? Math.max(...values) : Math.min(...values);
    });
    return best;
  }, [data, isComparison]);

  // Bar chart data for key KPIs
  const barChartData = useMemo(() => {
    const labels = data.map((d) => d.name);
    return {
      labels,
      datasets: [
        {
          label: '서비스율 (%)',
          data: data.map((d) => d.service_rate),
          backgroundColor: data.map((_, i) => COLORS[i % COLORS.length] + 'CC'),
          borderColor: data.map((_, i) => COLORS[i % COLORS.length]),
          borderWidth: 1,
        },
      ],
    };
  }, [data]);

  const barChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      title: { display: true, text: '서비스율 비교', color: '#8892b0', font: { size: 12 } },
    },
    scales: {
      y: {
        beginAtZero: true,
        max: 100,
        ticks: { color: '#8892b0', font: { size: 10 } },
        grid: { color: '#0f3460' },
      },
      x: {
        ticks: { color: '#8892b0', font: { size: 10 } },
        grid: { display: false },
      },
    },
  };

  // Line chart: waiting passengers over time
  const lineChartData = useMemo(() => {
    const datasets = data.map((d, i) => {
      const ts = d.time_series || [];
      return {
        label: d.name,
        data: ts.map((t) => ({ x: t.time, y: t.waiting })),
        borderColor: COLORS[i % COLORS.length],
        backgroundColor: COLORS[i % COLORS.length] + '33',
        borderWidth: 1.5,
        pointRadius: 0,
        tension: 0.3,
      };
    });

    // Build common labels from first simulation's time series
    const firstTs = data[0]?.time_series || [];
    const labels = firstTs.map((t) => {
      const hh = Math.floor(t.time / 60);
      const mm = t.time % 60;
      return `${hh}:${mm < 10 ? '0' : ''}${mm}`;
    });

    return { labels, datasets };
  }, [data]);

  const lineChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        display: data.length > 1,
        labels: { color: '#8892b0', font: { size: 10 }, boxWidth: 12 },
      },
      title: { display: true, text: '대기 승객 추이', color: '#8892b0', font: { size: 12 } },
    },
    scales: {
      y: {
        beginAtZero: true,
        ticks: { color: '#8892b0', font: { size: 10 } },
        grid: { color: '#0f3460' },
      },
      x: {
        ticks: {
          color: '#8892b0',
          font: { size: 9 },
          maxTicksLimit: 8,
        },
        grid: { display: false },
      },
    },
  };

  const getCellClass = (key, value) => {
    if (!isComparison || !bestValues[key]) return '';
    return value === bestValues[key] ? 'best-value' : '';
  };

  return (
    <div className="context-panel">
      <div className="panel-header">
        <h3>{isComparison ? '비교 분석' : '시뮬레이션 요약'}</h3>
        <button className="panel-close" onClick={onClose}>&times;</button>
      </div>

      <div className="panel-content">
        {/* KPI Table */}
        <div className="kpi-table-wrapper">
          <table className="kpi-table">
            <thead>
              <tr>
                <th>지표</th>
                {data.map((d) => (
                  <th key={d.simulation_id}>{d.name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(KPI_LABELS).map(([key, meta]) => (
                <tr key={key}>
                  <td className="kpi-label">{meta.label}</td>
                  {data.map((d) => (
                    <td
                      key={d.simulation_id}
                      className={`kpi-value ${getCellClass(key, d[key])}`}
                    >
                      {d[key] != null ? `${d[key]}${meta.unit}` : '-'}
                    </td>
                  ))}
                </tr>
              ))}
              <tr>
                <td className="kpi-label">피크 시간</td>
                {data.map((d) => (
                  <td key={d.simulation_id} className="kpi-value">
                    {d.peak_time || '-'}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="kpi-label">시간 범위</td>
                {data.map((d) => (
                  <td key={d.simulation_id} className="kpi-value">
                    {d.time_range || '-'}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>

        {/* Charts */}
        {isComparison && (
          <div className="mini-chart">
            <Bar data={barChartData} options={barChartOptions} />
          </div>
        )}

        <div className="mini-chart">
          <Line data={lineChartData} options={lineChartOptions} />
        </div>
      </div>
    </div>
  );
};

export default ContextPanel;
