import 'mapbox-gl/dist/mapbox-gl.css';
import React, { useEffect, useState, useCallback } from 'react';
import Slider from '@mui/material/Slider';
import axios from 'axios';
import Trip from './components/Trip';
import Report from './components/Report';
import Splash from './components/Splash';
import Navigation from './components/Navigation';
import Dashboard from './components/Dashboard';
import Chat from './components/Chat';
import AlgorithmEditor from './components/AlgorithmEditor';
import './css/app.css';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const getRestData = async (dataName) => {
  try {
    const res = await axios.get(`${process.env.PUBLIC_URL}/data/${dataName}.json`, {
      responseType: 'text'
    });

    let data = res.data;

    if (typeof data === 'string') {
      data = data.replace(/\bNaN\b/g, 'null');

      try {
        return JSON.parse(data);
      } catch (parseError) {
        console.error(`${dataName} JSON parse error:`, parseError);
        return null;
      }
    }

    return data;
  } catch (error) {
    console.error(`${dataName} data load failed:`, error);
    return null;
  }
};

/**
 * Fetch JSON from the data API with NaN handling.
 */
const getApiData = async (scenario, simId, dataName) => {
  try {
    const res = await axios.get(
      `${API_URL}/api/data/${scenario}/${simId}/${dataName}`,
      { responseType: 'text' }
    );
    let raw = res.data;
    if (typeof raw === 'string') {
      raw = raw.replace(/\bNaN\b/g, 'null');
      return JSON.parse(raw);
    }
    return raw;
  } catch (error) {
    console.error(`API data load failed (${dataName}):`, error);
    return null;
  }
};


const App = () => {
  const [activeTab, setActiveTab] = useState('agent');
  const [timeRange, setTimeRange] = useState({ min: 0, max: 1440 });
  const [time, setTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [mapConfig, setMapConfig] = useState({});
  const [showReport, setShowReport] = useState(true);
  const [data, setData] = useState({
    DRIVER_TRIP: [],
    DRIVER_MARKER: [],
    PASSENGER_MARKER: [],
    RESULT: [],
    check: [],
  });
  const [loaded, setLoaded] = useState(false);

  // Cross-tab state
  const [activeSimulation, setActiveSimulation] = useState(null); // null = local static data
  const [availableSimulations, setAvailableSimulations] = useState([]);
  const [isLoadingData, setIsLoadingData] = useState(false);
  const [tripLoaded, setTripLoaded] = useState(false);

  const minTime = timeRange.min;
  const maxTime = timeRange.max;
  const initTripData = 1;

  // Load simulation config (static local)
  useEffect(() => {
    async function initSimulationSettings() {
      try {
        const res = await axios.get(`${process.env.PUBLIC_URL}/data/sim_config.json`);
        const cfg = res.data;
        setTimeRange({
          min: cfg.TIME_RANGE_START,
          max: cfg.TIME_RANGE_END
        });
        setTime(cfg.TIME_RANGE_START);
        setMapConfig({
          MAPBOX_TOKEN: cfg.MAPBOX_TOKEN,
          MAPBOX_STYLE: cfg.MAPBOX_STYLE,
          MAP_CENTER_LON: cfg.MAP_CENTER_LON,
          MAP_CENTER_LAT: cfg.MAP_CENTER_LAT,
          MAP_ZOOM: cfg.MAP_ZOOM
        });
        console.log("Config loaded:", cfg.TIME_RANGE_START, "~", cfg.TIME_RANGE_END);
      } catch (err) {
        console.warn("sim_config.json load failed, using defaults");
        setTimeRange({ min: 1380, max: 1560 });
        setTime(1380);
      }
    }
    initSimulationSettings();
  }, []);

  // Load local static data
  useEffect(() => {
    async function getFetchData() {
      try {
        const arrayLength = Math.max(0, Math.floor(Number(initTripData) || 0));

        let startTimeArray = [];
        if (arrayLength > 0 && arrayLength < 10000) {
          startTimeArray = Array.from({ length: arrayLength }, (_, i) => i + minTime);
        }

        console.log('Loading data...');
        const DRIVER_TRIP = await getRestData('trip');
        const DRIVER_MARKER = await getRestData('vehicle_marker');
        const PASSENGER_MARKER = await getRestData('passenger_marker');
        const RESULT = await getRestData('result');

        console.log('DRIVER_TRIP:', DRIVER_TRIP ? `loaded (${Array.isArray(DRIVER_TRIP) ? DRIVER_TRIP.length : 'not array'})` : 'failed');
        console.log('RESULT:', RESULT ? `loaded (${RESULT.length})` : 'failed');

        setData({
          DRIVER_TRIP: Array.isArray(DRIVER_TRIP) ? DRIVER_TRIP : [],
          DRIVER_MARKER: Array.isArray(DRIVER_MARKER) ? DRIVER_MARKER : [],
          PASSENGER_MARKER: Array.isArray(PASSENGER_MARKER) ? PASSENGER_MARKER : [],
          RESULT: Array.isArray(RESULT) ? RESULT : [],
          check: startTimeArray || []
        });
        setLoaded(true);
        setTripLoaded(true); // Local data includes trip

      } catch (error) {
        console.error('Error fetching data:', error);
        setLoaded(true);
      }
    }

    getFetchData();
  }, [minTime]);

  // Fetch available simulations from API
  const refreshSimulationList = useCallback(async () => {
    try {
      const res = await fetch(`${API_URL}/api/data/simulations`);
      if (res.ok) {
        const json = await res.json();
        setAvailableSimulations(json.simulations || []);
      }
    } catch (err) {
      console.warn('Could not fetch simulation list:', err.message);
    }
  }, []);

  useEffect(() => {
    refreshSimulationList();
  }, [refreshSimulationList]);

  // Load simulation data from API
  const loadSimulationFromAPI = useCallback(async (sim) => {
    if (!sim) {
      // Reset to local static data
      setActiveSimulation(null);
      setTripLoaded(true);
      return;
    }

    setIsLoadingData(true);
    const scenario = sim.scenario || 'scenario_base';
    const simId = sim.id;

    try {
      // Load config first
      const configRes = await fetch(`${API_URL}/api/data/${scenario}/${simId}/config`);
      if (configRes.ok) {
        const cfg = await configRes.json();
        setTimeRange({ min: cfg.TIME_RANGE_START, max: cfg.TIME_RANGE_END });
        setTime(cfg.TIME_RANGE_START);
        if (cfg.MAPBOX_TOKEN) {
          setMapConfig({
            MAPBOX_TOKEN: cfg.MAPBOX_TOKEN,
            MAPBOX_STYLE: cfg.MAPBOX_STYLE,
            MAP_CENTER_LON: cfg.MAP_CENTER_LON,
            MAP_CENTER_LAT: cfg.MAP_CENTER_LAT,
            MAP_ZOOM: cfg.MAP_ZOOM,
          });
        }
      }

      // Load result, passenger_marker, vehicle_marker in parallel (small files)
      const [result, passengerMarker, vehicleMarker] = await Promise.all([
        getApiData(scenario, simId, 'result'),
        getApiData(scenario, simId, 'passenger_marker'),
        getApiData(scenario, simId, 'vehicle_marker'),
      ]);

      setData({
        DRIVER_TRIP: [], // Lazy loaded when Simulation tab activated
        DRIVER_MARKER: Array.isArray(vehicleMarker) ? vehicleMarker : [],
        PASSENGER_MARKER: Array.isArray(passengerMarker) ? passengerMarker : [],
        RESULT: Array.isArray(result) ? result : [],
        check: [],
      });

      setActiveSimulation({ id: simId, scenario });
      setTripLoaded(false);
    } catch (error) {
      console.error('Failed to load simulation from API:', error);
    } finally {
      setIsLoadingData(false);
    }
  }, []);

  // Lazy load trip.json when Simulation tab is active
  useEffect(() => {
    if (activeTab === 'simulation' && activeSimulation && !tripLoaded) {
      const loadTrip = async () => {
        const { scenario, id } = activeSimulation;
        console.log(`Lazy loading trip.json for ${id}...`);
        setIsLoadingData(true);
        const tripData = await getApiData(scenario, id, 'trip');
        setData((prev) => ({
          ...prev,
          DRIVER_TRIP: Array.isArray(tripData) ? tripData : [],
        }));
        setTripLoaded(true);
        setIsLoadingData(false);
      };
      loadTrip();
    }
  }, [activeTab, activeSimulation, tripLoaded]);

  // Handle simulation selector change
  const handleSimulationSelect = useCallback(
    (e) => {
      const val = e.target.value;
      if (val === '__default__' || val === '') {
        // Reset to local static
        setActiveSimulation(null);
        setTripLoaded(true);
        // Reload static data
        window.location.reload(); // Simple approach for now
      } else {
        const sim = availableSimulations.find((s) => s.id === val);
        if (sim) {
          loadSimulationFromAPI(sim);
        }
      }
    },
    [availableSimulations, loadSimulationFromAPI]
  );

  // Callback from Chat when a simulation completes
  const handleSimulationComplete = useCallback(
    (result) => {
      refreshSimulationList();
      const simId = result.simulation_id;
      if (simId) {
        setActiveSimulation({ id: simId, scenario: 'scenario_base' });
        loadSimulationFromAPI({ id: simId, scenario: 'scenario_base' });
      }
    },
    [refreshSimulationList, loadSimulationFromAPI]
  );

  const SliderChange = value => {
    const time = value.target.value;
    setTime(time);
  };

  return (
    <div className='app-container'>
      <Navigation activeTab={activeTab} setActiveTab={setActiveTab} />
      {activeTab !== 'agent' && (
        <div className="simulation-selector-bar">
          <label>Data Source:</label>
          <select
            value={activeSimulation ? activeSimulation.id : '__default__'}
            onChange={handleSimulationSelect}
            disabled={isLoadingData}
          >
            <option value="__default__">Default (local data)</option>
            {availableSimulations.map((sim) => (
              <option key={sim.id} value={sim.id}>
                {sim.name} ({sim.scenario})
              </option>
            ))}
          </select>
        </div>
      )}

      {!loaded ? (
        <Splash />
      ) : (
        <>
          {activeTab === 'simulation' && (
            <div className='simulation-view' style={{ flexDirection: 'column' }}>
              <div style={{ flex: 1, display: 'flex', position: 'relative' }}>
                {isLoadingData && (
                  <div className="loading-overlay">
                    <div className="loading-spinner" />
                    <div className="loading-text">Loading simulation data...</div>
                  </div>
                )}
                <div style={{ flex: showReport ? '9 0 0' : '1 0 0', position: 'relative', width: '100%' }}>
                  <Trip
                    data={data}
                    minTime={minTime}
                    maxTime={maxTime}
                    time={time}
                    setTime={setTime}
                    isPlaying={isPlaying}
                    mapConfig={mapConfig}
                  />
                </div>
                <div className="slider-controls">
                  <button
                    className="pause-btn"
                    onClick={() => setIsPlaying(!isPlaying)}
                  >
                    {isPlaying ? '\u275A\u275A' : '\u25B6'}
                  </button>
                  <Slider
                    id="slider"
                    value={Math.round(time * 10) / 10}
                    min={minTime}
                    max={maxTime}
                    step={0.1}
                    onChange={SliderChange}
                  />
                </div>

                <button
                  className="report-toggle-btn"
                  onClick={() => setShowReport(!showReport)}
                  style={{
                    position: 'absolute',
                    top: '10px',
                    right: showReport ? '410px' : '10px',
                    zIndex: 200,
                    background: 'rgba(0,0,0,0.7)',
                    color: '#fff',
                    border: 'none',
                    borderRadius: '4px',
                    padding: '8px 12px',
                    cursor: 'pointer',
                    fontSize: '12px',
                    transition: 'right 0.3s ease',
                  }}
                >
                  {showReport ? '\u25B6 Hide Report' : '\u25C0 Show Report'}
                </button>

                <div style={{
                  transition: 'transform 0.3s ease, opacity 0.3s ease',
                  transform: showReport ? 'translateX(0)' : 'translateX(100%)',
                  opacity: showReport ? 1 : 0,
                  pointerEvents: showReport ? 'auto' : 'none',
                }}>
                  <Report
                    data={data}
                    minTime={minTime}
                    maxTime={maxTime}
                    time={time}
                    setTime={setTime}
                  />
                </div>
              </div>
            </div>
          )}

          {activeTab === 'dashboard' && (
            <div style={{ position: 'absolute', top: 50, left: 0, right: 0, bottom: 0, display: 'flex', flexDirection: 'column' }}>
              {isLoadingData && (
                <div className="loading-overlay">
                  <div className="loading-spinner" />
                  <div className="loading-text">Loading simulation data...</div>
                </div>
              )}
              <div style={{ flex: 1, overflow: 'auto' }}>
                <Dashboard
                  data={data}
                  minTime={minTime}
                  maxTime={maxTime}
                  mapConfig={mapConfig}
                />
              </div>
            </div>
          )}

          {activeTab === 'agent' && (
            <div className="agent-view">
              <Chat
                onSimulationComplete={handleSimulationComplete}
                availableSimulations={availableSimulations}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default App;
