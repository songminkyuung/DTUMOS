import 'mapbox-gl/dist/mapbox-gl.css';
import React, { useEffect, useState } from 'react';
import Slider from '@mui/material/Slider';
import axios from 'axios';
import Trip from './components/Trip';
import Report from './components/Report';
import Splash from './components/Splash';
import Navigation from './components/Navigation';
import Dashboard from './components/Dashboard';
import Chat from './components/Chat';
import Experiments from './components/Experiments';
import AlgorithmEditor from './components/AlgorithmEditor';
import './css/app.css';

const getRestData = async (dataName) => {
  try {
    const res = await axios.get(`${process.env.PUBLIC_URL}/data/${dataName}.json`, {
      responseType: 'text'
    });

    let data = res.data;

    if (typeof data === 'string') {
      // Fallback: Python 측에서 NaN→null 변환하지만, 안전장치로 유지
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


const App = () => {
  const [activeTab, setActiveTab] = useState('simulation');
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

  const minTime = timeRange.min;
  const maxTime = timeRange.max;
  const initTripData = 1;

  // Load simulation config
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
        // Mapbox 설정 저장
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

  // Load simulation data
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

        const isValidData =
          Array.isArray(DRIVER_TRIP) &&
          Array.isArray(DRIVER_MARKER) &&
          Array.isArray(PASSENGER_MARKER) &&
          Array.isArray(RESULT);

        setData({
          DRIVER_TRIP: Array.isArray(DRIVER_TRIP) ? DRIVER_TRIP : [],
          DRIVER_MARKER: Array.isArray(DRIVER_MARKER) ? DRIVER_MARKER : [],
          PASSENGER_MARKER: Array.isArray(PASSENGER_MARKER) ? PASSENGER_MARKER : [],
          RESULT: Array.isArray(RESULT) ? RESULT : [],
          check: startTimeArray || []
        });
        setLoaded(true);

        if (isValidData) {
          console.log('All data loaded successfully!');
        }
      } catch (error) {
        console.error('Error fetching data:', error);
        setLoaded(true); // Show dashboard even without data
      }
    }

    getFetchData();
  }, [minTime]);

  const SliderChange = value => {
    const time = value.target.value;
    setTime(time);
  };

  return (
    <div className='app-container'>
      <Navigation activeTab={activeTab} setActiveTab={setActiveTab} />

      {!loaded ? (
        <Splash />
      ) : (
        <>
          {activeTab === 'simulation' && (
            <div className='simulation-view'>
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
                  {isPlaying ? '❚❚' : '▶'}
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

              {/* Report 토글 버튼 */}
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
                {showReport ? '▶ Hide Report' : '◀ Show Report'}
              </button>

              {/* Report 사이드바 */}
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
          )}

          {activeTab === 'dashboard' && (
            <Dashboard
              data={data}
              minTime={minTime}
              maxTime={maxTime}
            />
          )}

          {activeTab === 'agent' && (
            <div className="agent-view">
              <div className="agent-main">
                <Chat onSimulationStart={(simId) => console.log('Started:', simId)} />
              </div>
              <div className="agent-sidebar">
                <Experiments />
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default App;
