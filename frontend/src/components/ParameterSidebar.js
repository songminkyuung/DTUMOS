import React, { useState, useMemo } from 'react';
import '../css/parameter-sidebar.css';

const DEFAULT_PARAMS = {
  taxis: 100,
  time_start: 1080,
  time_end: 1260,
  random_seed: 42,
  dispatch_mode: 'in_order',
  matrix_mode: 'street_distance',
  add_board_time: 0.2,
  add_alight_time: 0.2,
  fast_routing: false,
  viz_ratio: 1.0,
  fleet_schedule_enabled: false,
  fleet_schedule_interval: 30,
  fleet_schedule_ratios: [],
};

const HOURS = Array.from({ length: 24 }, (_, i) => i);
const MINUTES = [0, 10, 20, 30, 40, 50];

const minutesToHM = (min) => ({
  h: Math.floor(min / 60),
  m: Math.floor(min % 60 / 10) * 10,
});

const hmToMinutes = (h, m) => h * 60 + m;

const formatMinutes = (min) => {
  const h = Math.floor(min / 60);
  const m = min % 60;
  return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}`;
};

const pad2 = (n) => n.toString().padStart(2, '0');

const Section = ({ id, title, expanded, onToggle, children }) => (
  <div className="param-section">
    <button
      className={`section-header ${expanded ? 'expanded' : ''}`}
      onClick={() => onToggle(id)}
    >
      <span className="section-arrow">{expanded ? '\u25BE' : '\u25B8'}</span>
      {title}
    </button>
    {expanded && <div className="section-body">{children}</div>}
  </div>
);

const TimeSelect = ({ value, onChange, disabled }) => {
  const { h, m } = minutesToHM(value);
  return (
    <div className="time-select">
      <select
        value={h}
        onChange={(e) => onChange(hmToMinutes(parseInt(e.target.value), m))}
        disabled={disabled}
      >
        {HOURS.map((hour) => (
          <option key={hour} value={hour}>{pad2(hour)}</option>
        ))}
      </select>
      <span className="time-colon">:</span>
      <select
        value={m}
        onChange={(e) => onChange(hmToMinutes(h, parseInt(e.target.value)))}
        disabled={disabled}
      >
        {MINUTES.map((min) => (
          <option key={min} value={min}>{pad2(min)}</option>
        ))}
      </select>
    </div>
  );
};

/**
 * ParameterSidebar - Simulation settings form + history.
 */
const ParameterSidebar = ({ collapsed, onToggle, onRun, isRunning, simulationHistory = [] }) => {
  const [activeTab, setActiveTab] = useState('new');
  const [params, setParams] = useState({ ...DEFAULT_PARAMS });
  const [expandedHistoryId, setExpandedHistoryId] = useState(null);
  const [expandedSections, setExpandedSections] = useState({
    fleet: true,
    time: true,
    dispatch: true,
    service: false,
    performance: false,
  });

  const updateParam = (key, value) => {
    setParams((prev) => ({ ...prev, [key]: value }));
  };

  const toggleSection = (section) => {
    setExpandedSections((prev) => ({ ...prev, [section]: !prev[section] }));
  };

  const handleRun = () => {
    if (onRun && !isRunning) {
      // Build fleet_schedule from UI state
      const outParams = { ...params };
      if (params.fleet_schedule_enabled && params.fleet_schedule_ratios.length > 0) {
        outParams.fleet_schedule = {
          interval: params.fleet_schedule_interval,
          ratios: params.fleet_schedule_ratios,
        };
      } else {
        outParams.fleet_schedule = null;
      }
      delete outParams.fleet_schedule_enabled;
      delete outParams.fleet_schedule_interval;
      delete outParams.fleet_schedule_ratios;
      onRun(outParams);
    }
  };

  const loadFromHistory = (historyItem) => {
    if (historyItem.params) {
      setParams({ ...DEFAULT_PARAMS, ...historyItem.params });
      setActiveTab('new');
    }
  };

  // Compute fleet schedule slots
  const scheduleSlots = useMemo(() => {
    if (!params.fleet_schedule_enabled) return [];
    const interval = params.fleet_schedule_interval;
    const duration = params.time_end - params.time_start;
    if (duration <= 0) return [];
    const count = Math.ceil(duration / interval);
    return Array.from({ length: count }, (_, i) => {
      const slotStart = params.time_start + i * interval;
      const slotEnd = Math.min(slotStart + interval, params.time_end);
      return { index: i, start: slotStart, end: slotEnd };
    });
  }, [params.fleet_schedule_enabled, params.fleet_schedule_interval, params.time_start, params.time_end]);

  // Sync ratios array when slots change
  const syncRatios = (newSlots) => {
    const current = params.fleet_schedule_ratios;
    const ratios = newSlots.map((_, i) => (current[i] !== undefined ? current[i] : 1.0));
    updateParam('fleet_schedule_ratios', ratios);
  };

  // When schedule params change, sync ratios
  React.useEffect(() => {
    if (params.fleet_schedule_enabled && scheduleSlots.length > 0) {
      syncRatios(scheduleSlots);
    }
  }, [scheduleSlots.length, params.fleet_schedule_enabled]);

  const updateRatio = (index, value) => {
    const ratios = [...params.fleet_schedule_ratios];
    ratios[index] = Math.min(1, Math.max(0, value));
    updateParam('fleet_schedule_ratios', ratios);
  };

  if (collapsed) {
    return (
      <button className="sidebar-toggle-btn right" onClick={onToggle}>
        Settings
      </button>
    );
  }

  return (
    <div className="parameter-sidebar">
      <div className="sidebar-header">
        <h3>Settings</h3>
        <button className="sidebar-close" onClick={onToggle}>
          &times;
        </button>
      </div>

      <div className="sidebar-tabs">
        <button
          className={`sidebar-tab ${activeTab === 'new' ? 'active' : ''}`}
          onClick={() => setActiveTab('new')}
        >
          New
        </button>
        <button
          className={`sidebar-tab ${activeTab === 'history' ? 'active' : ''}`}
          onClick={() => setActiveTab('history')}
        >
          History
          {simulationHistory.length > 0 && (
            <span className="history-count">{simulationHistory.length}</span>
          )}
        </button>
      </div>

      <div className="sidebar-body">
        {activeTab === 'new' ? (
          <div className="param-form">
            <Section id="fleet" title="Fleet" expanded={expandedSections.fleet} onToggle={toggleSection}>
              <div className="param-group">
                <label>Number of Taxis</label>
                <input
                  type="number"
                  min={1}
                  max={5000}
                  value={params.taxis}
                  onChange={(e) => updateParam('taxis', parseInt(e.target.value) || 100)}
                  disabled={isRunning}
                />
              </div>
              <div className="param-group">
                <label>Random Seed</label>
                <input
                  type="number"
                  min={0}
                  value={params.random_seed}
                  onChange={(e) => updateParam('random_seed', parseInt(e.target.value) || 42)}
                  disabled={isRunning}
                />
              </div>

              <div className="param-group checkbox">
                <label>
                  <input
                    type="checkbox"
                    checked={params.fleet_schedule_enabled}
                    onChange={(e) => updateParam('fleet_schedule_enabled', e.target.checked)}
                    disabled={isRunning}
                  />
                  Fleet Schedule
                </label>
              </div>

              {params.fleet_schedule_enabled && (
                <div className="fleet-schedule">
                  <div className="param-group">
                    <label>Interval (min)</label>
                    <select
                      value={params.fleet_schedule_interval}
                      onChange={(e) => updateParam('fleet_schedule_interval', parseInt(e.target.value))}
                      disabled={isRunning}
                    >
                      <option value={10}>10</option>
                      <option value={30}>30</option>
                      <option value={60}>60</option>
                    </select>
                  </div>
                  <div className="schedule-slots">
                    {scheduleSlots.map((slot) => (
                      <div key={slot.index} className="schedule-slot">
                        <span className="slot-time">
                          {formatMinutes(slot.start)}
                        </span>
                        <input
                          type="range"
                          min={0}
                          max={1}
                          step={0.05}
                          value={params.fleet_schedule_ratios[slot.index] ?? 1.0}
                          onChange={(e) => updateRatio(slot.index, parseFloat(e.target.value))}
                          disabled={isRunning}
                        />
                        <span className="slot-ratio">
                          {Math.round((params.fleet_schedule_ratios[slot.index] ?? 1.0) * 100)}%
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Section>

            <Section id="time" title="Time Range" expanded={expandedSections.time} onToggle={toggleSection}>
              <div className="param-row">
                <div className="param-group">
                  <label>Start</label>
                  <TimeSelect
                    value={params.time_start}
                    onChange={(v) => updateParam('time_start', v)}
                    disabled={isRunning}
                  />
                </div>
                <div className="param-group">
                  <label>End</label>
                  <TimeSelect
                    value={params.time_end}
                    onChange={(v) => updateParam('time_end', v)}
                    disabled={isRunning}
                  />
                </div>
              </div>
            </Section>

            <Section id="dispatch" title="Dispatch" expanded={expandedSections.dispatch} onToggle={toggleSection}>
              <div className="param-group">
                <label>Dispatch Mode</label>
                <select
                  value={params.dispatch_mode}
                  onChange={(e) => updateParam('dispatch_mode', e.target.value)}
                  disabled={isRunning}
                >
                  <option value="in_order">in_order</option>
                  <option value="ortools">ortools</option>
                </select>
              </div>
              <div className="param-group">
                <label>Cost Matrix</label>
                <select
                  value={params.matrix_mode}
                  onChange={(e) => updateParam('matrix_mode', e.target.value)}
                  disabled={isRunning}
                >
                  <option value="haversine_distance">Haversine Distance</option>
                  <option value="street_distance">Street Distance</option>
                  <option value="ETA">ETA</option>
                </select>
              </div>
            </Section>

            <Section id="service" title="Service" expanded={expandedSections.service} onToggle={toggleSection}>
              <div className="param-row">
                <div className="param-group">
                  <label>Board Time (min)</label>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    step={0.1}
                    value={params.add_board_time}
                    onChange={(e) => updateParam('add_board_time', parseFloat(e.target.value) || 0)}
                    disabled={isRunning}
                  />
                </div>
                <div className="param-group">
                  <label>Alight Time (min)</label>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    step={0.1}
                    value={params.add_alight_time}
                    onChange={(e) => updateParam('add_alight_time', parseFloat(e.target.value) || 0)}
                    disabled={isRunning}
                  />
                </div>
              </div>
            </Section>

            <Section id="performance" title="Performance" expanded={expandedSections.performance} onToggle={toggleSection}>
              <div className="param-group checkbox">
                <label>
                  <input
                    type="checkbox"
                    checked={params.fast_routing}
                    onChange={(e) => updateParam('fast_routing', e.target.checked)}
                    disabled={isRunning}
                  />
                  Fast Routing (straight line)
                </label>
              </div>
              <div className="param-group">
                <label>
                  Viz Ratio
                  <span className="param-hint">{Math.round(params.viz_ratio * 100)}%</span>
                </label>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.1}
                  value={params.viz_ratio}
                  onChange={(e) => updateParam('viz_ratio', parseFloat(e.target.value))}
                  disabled={isRunning}
                />
                <span className="param-desc">OSRM route geometry ratio. Lower = faster.</span>
              </div>
            </Section>

            <button
              className="run-simulation-btn"
              onClick={handleRun}
              disabled={isRunning}
            >
              {isRunning ? 'Running...' : 'Run Simulation'}
            </button>
          </div>
        ) : (
          <div className="sim-history">
            {simulationHistory.length === 0 ? (
              <div className="history-empty">No simulations yet</div>
            ) : (
              simulationHistory.map((item) => (
                <div
                  key={item.id}
                  className={`history-item ${expandedHistoryId === item.id ? 'expanded' : ''}`}
                >
                  <div
                    className="history-item-header"
                    onClick={() =>
                      setExpandedHistoryId(
                        expandedHistoryId === item.id ? null : item.id
                      )
                    }
                  >
                    <span className="history-name">{item.id}</span>
                    <span className="history-arrow">
                      {expandedHistoryId === item.id ? '\u25B4' : '\u25BE'}
                    </span>
                  </div>
                  {expandedHistoryId === item.id && (
                    <div className="history-item-detail">
                      {item.params && (
                        <div className="history-params">
                          <div>Taxis: {item.params.taxis}</div>
                          <div>
                            Time: {formatMinutes(item.params.time_start)} ~{' '}
                            {formatMinutes(item.params.time_end)}
                          </div>
                          <div>Dispatch: {item.params.dispatch_mode}</div>
                        </div>
                      )}
                      {item.summary && (
                        <div className="history-summary">
                          <div>
                            Service: {item.summary.results?.success_rate || 'N/A'}
                          </div>
                          <div>
                            Failed: {item.summary.results?.failed_passengers || 0}
                          </div>
                        </div>
                      )}
                      <button
                        className="load-params-btn"
                        onClick={() => loadFromHistory(item)}
                      >
                        Load Settings
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default ParameterSidebar;
