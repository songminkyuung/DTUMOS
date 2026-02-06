import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { Map } from 'react-map-gl';
import {AmbientLight, PointLight, LightingEffect} from '@deck.gl/core';
import { TripsLayer } from '@deck.gl/geo-layers';
import { ScatterplotLayer, IconLayer } from '@deck.gl/layers';
import ICON_PNG from '../image/icon-atlas.png';
import DeckGL from '@deck.gl/react';
import '../css/trip.css';

export const TRIP_COLOR_PALETTE = {
  occupied: [0, 200, 255],    // Operating (청록색)
  dispatched: [255, 20, 147], // Dispatching (핑크)
  idle: [128, 128, 128],      // Idle (회색)
};

const ambientLight = new AmbientLight({
  color: [255, 255, 255],
  intensity: 1.0
});
  
const pointLight = new PointLight({
  color: [255, 255, 255],
  intensity: 2.0,
  position: [-74.05, 40.7, 8000]
});

const lightingEffect = new LightingEffect({ambientLight, pointLight});

const material = {
  ambient: 0.1,
  diffuse: 0.6,
  shininess: 32,
  specularColor: [60, 64, 70]
};

const DEFAULT_THEME = {
  trailColor0: [253, 128, 93],
  trailColor1: [23, 184, 190],
  material,
  effects: [lightingEffect]
};

// 기본값 (sim_config.json 로드 전 또는 실패 시 사용)
const DEFAULT_VIEW_STATE = {
  longitude: 127.12,
  latitude: 37.42,
  zoom: 11,
  minZoom: 2,
  maxZoom: 20,
  pitch: 0,
  bearing: 0
};

const DEFAULT_MAP_STYLE = 'mapbox://styles/spear5306/ckzcz5m8w002814o2coz02sjc';
const DEFAULT_MAPBOX_TOKEN = 'pk.eyJ1Ijoic3BlYXI1MzA2IiwiYSI6ImNremN5Z2FrOTI0ZGgycm45Mzh3dDV6OWQifQ.kXGWHPRjnVAEHgVgLzXn2g'; 

const currData = (data, time) => {
  const arr = [];
  data.forEach(v => {
    const [start, end] = v.timestamp;
    if ((start <= time) & (time <= end)) {
      arr.push(v.location);
    };
  });
  return arr;
}

// 현재 시간의 차량 마커와 상태 반환
const currDriverMarkerWithState = (markerData, tripData, time) => {
  // 현재 활성 trip에서 vehicle별 상태 추출
  // vehicle_id 타입이 다를 수 있으므로 정수로 통일
  const vehicleStates = {};
  tripData.forEach(trip => {
    const [start, end] = trip.timestamp;
    if (start <= time && time <= end) {
      const vid = Math.floor(trip.vehicle_id);  // 정수로 변환
      vehicleStates[vid] = trip.board; // 0: dispatching, 1: occupied
    }
  });

  // 마커 데이터에 상태 추가
  const result = [];
  markerData.forEach(v => {
    const [start, end] = v.timestamp;
    if (start <= time && time <= end) {
      const vid = Math.floor(v.vehicle_id);  // 정수로 변환
      const state = vehicleStates[vid];
      result.push({
        position: v.location,
        state: state !== undefined ? state : -1  // -1: idle
      });
    }
  });
  return result;
}

const currResult = (data, time) => {
  const result = data.find(v => Number(v.time) === Math.floor(time));
  return result;
}


const ICON_MAPPING = {
  marker: {x: 0, y: 0, width: 128, height: 128, mask: true}
};

const Trip = (props) => {
  const animationSpeed = 2;
  const time = props.time;
  const minTime = props.minTime;
  const maxTime = props.maxTime;
  const isPlaying = props.isPlaying;

  // sim_config.json에서 로드된 설정 사용 (없으면 기본값)
  const mapConfig = props.mapConfig || {};
  const MAPBOX_TOKEN = mapConfig.MAPBOX_TOKEN || DEFAULT_MAPBOX_TOKEN;
  const mapStyle = mapConfig.MAPBOX_STYLE || DEFAULT_MAP_STYLE;

  // 컨트롤 패널 상태
  const [showControls, setShowControls] = useState(false);
  const [vizLayerMode, setVizLayerMode] = useState(mapConfig.VIZ_LAYER_MODE || 'auto');
  const [showPassengers, setShowPassengers] = useState(true);
  const [showDrivers, setShowDrivers] = useState(true);
  const [trailLength, setTrailLength] = useState(0.2);
  const [vehicleRatio, setVehicleRatio] = useState(1.0);

  // LOD 줌 임계값 (Auto 모드에서 조정 가능)
  const [zoomThresholdTrips, setZoomThresholdTrips] = useState(13);  // 이상: Trips, 이하: Scatter

  const INITIAL_VIEW_STATE = {
    longitude: mapConfig.MAP_CENTER_LON || DEFAULT_VIEW_STATE.longitude,
    latitude: mapConfig.MAP_CENTER_LAT || DEFAULT_VIEW_STATE.latitude,
    zoom: mapConfig.MAP_ZOOM || DEFAULT_VIEW_STATE.zoom,
    minZoom: DEFAULT_VIEW_STATE.minZoom,
    maxZoom: DEFAULT_VIEW_STATE.maxZoom,
    pitch: DEFAULT_VIEW_STATE.pitch,
    bearing: DEFAULT_VIEW_STATE.bearing
  };

  // 현재 줌 레벨 추적 (LOD용)
  const [viewState, setViewState] = useState(INITIAL_VIEW_STATE);
  const currentZoom = viewState.zoom;

  // 뷰 상태 변경 핸들러
  const onViewStateChange = useCallback(({viewState}) => {
    setViewState(viewState);
  }, []);

  // 원본 데이터
  const DRIVER_ALL = useMemo(() => props.data.DRIVER_TRIP || [], [props.data.DRIVER_TRIP]);
  const D_MARKER_ALL = currDriverMarkerWithState(
    props.data.DRIVER_MARKER || [],
    props.data.DRIVER_TRIP || [],
    time
  );
  const P_MARKER = currData(props.data.PASSENGER_MARKER, time) || [];

  // vehicleRatio에 따라 필터링 (일관된 샘플링)
  const DRIVER = useMemo(() => {
    if (vehicleRatio >= 1) return DRIVER_ALL;
    const step = Math.ceil(1 / vehicleRatio);
    return DRIVER_ALL.filter((_, i) => i % step === 0);
  }, [DRIVER_ALL, vehicleRatio]);

  const D_MARKER = useMemo(() => {
    if (vehicleRatio >= 1) return D_MARKER_ALL;
    const step = Math.ceil(1 / vehicleRatio);
    return D_MARKER_ALL.filter((_, i) => i % step === 0);
  }, [D_MARKER_ALL, vehicleRatio]);

  const CURRENT_RESULT = currResult(props.data.RESULT, time) || {};


  const animationFrameRef = useRef(null);

  useEffect(() => {
    if (!isPlaying) {
      if (animationFrameRef.current) {
        window.cancelAnimationFrame(animationFrameRef.current);
      }
      return;
    }

    const animate = () => {
      props.setTime(time => {
        if (time > maxTime) {
          return minTime;
        } else {
          return time + (0.01) * animationSpeed;
        }
      });
      animationFrameRef.current = window.requestAnimationFrame(animate);
    };

    animate();
    return () => {
      if (animationFrameRef.current) {
        window.cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [maxTime, minTime, props.setTime, isPlaying]);

// 데이터 로드 확인
  useEffect(() => {
    console.log('DRIVER 전체:', DRIVER);
    console.log('DRIVER 타입:', typeof DRIVER);
    console.log('DRIVER는 배열인가?:', Array.isArray(DRIVER));
    
    if (DRIVER && DRIVER.length > 0) {
      console.log('첫 번째 데이터:', DRIVER[0]);
      console.log('trip 데이터:', DRIVER[0]?.trip);
      console.log('timestamp 데이터:', DRIVER[0]?.timestamp);
    }
  }, [DRIVER]);

  
  // LOD 모드에 따른 표시 여부 결정 (2단계: Scatter / Trips)
  const showScatter = vizLayerMode === 'heatmap' ||
    (vizLayerMode === 'auto' && currentZoom < zoomThresholdTrips);
  const showTrips = vizLayerMode === 'trips' ||
    (vizLayerMode === 'auto' && currentZoom >= zoomThresholdTrips);

  // 상태별 색상
  const getVehicleColor = (state) => {
    if (state === 1) return TRIP_COLOR_PALETTE.occupied;      // 승객 탑승: 청록
    if (state === 0) return TRIP_COLOR_PALETTE.dispatched;    // 배차 중: 핑크
    return TRIP_COLOR_PALETTE.idle;                            // 대기: 회색
  };

  const layers = [
    // 스캐터 레이어 (줌 아웃 시)
    showScatter && showDrivers && new ScatterplotLayer({
      id: 'driver-scatter',
      data: D_MARKER,
      getPosition: d => d.position,
      getFillColor: d => getVehicleColor(d.state),
      getRadius: 80,
      opacity: 0.8,
      pickable: false,
      radiusMinPixels: 3,
      radiusMaxPixels: 8,
      updateTriggers: {
        getFillColor: [time]  // 시간 변경 시 색상 업데이트
      }
    }),

    // 운전자 경로 애니메이션 레이어 (줌 인 시)
    showTrips && showDrivers && new TripsLayer({
      id: 'DRIVER',
      data: DRIVER,
      getPath: d => d.trip,
      getTimestamps: d => d.timestamp,
      getColor: d => d.board === 1
        ? TRIP_COLOR_PALETTE.occupied
        : TRIP_COLOR_PALETTE.dispatched,
      opacity: 0.7,
      widthMinPixels: 5,
      trailLength: trailLength,
      currentTime: time,
      shadowEnabled: false,
    }),

    // 운전자 마커 (줌 인 시)
    showTrips && showDrivers && new ScatterplotLayer({
      id: 'driver-marker',
      data: D_MARKER,
      getPosition: d => d.position,
      getFillColor: d => getVehicleColor(d.state),
      getRadius: 3,
      opacity: 0.8,
      pickable: false,
      radiusScale: 4,
      radiusMinPixels: 4,
      radiusMaxPixels: 8,
      updateTriggers: {
        getFillColor: [time]
      }
    }),

    // 승객 마커
    showPassengers && new IconLayer({
      id: 'passenger-marker',
      data: P_MARKER,
      pickable: false,
      iconAtlas: ICON_PNG,
      iconMapping: ICON_MAPPING,
      sizeMinPixels: 8,
      sizeMaxPixels: 12,
      sizeScale: 2,
      getIcon: d => 'marker',
      getPosition: d => d,
      getSize: d => 10,
      getColor: d => [255, 255, 0]
    }),
  ].filter(Boolean);


  // 컨트롤 패널 스타일
  const controlPanelStyle = {
    position: 'absolute',
    top: '10px',
    left: '10px',
    background: 'rgba(0,0,0,0.85)',
    color: '#fff',
    padding: '12px 16px',
    borderRadius: '8px',
    fontSize: '13px',
    minWidth: '200px',
    zIndex: 100,
  };

  const controlRowStyle = {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '8px',
  };

  const selectStyle = {
    background: '#333',
    color: '#fff',
    border: '1px solid #555',
    borderRadius: '4px',
    padding: '4px 8px',
    fontSize: '12px',
  };

  return (
    <div className='trip-container' style={{position: 'relative'}}>
      <DeckGL
        effects={DEFAULT_THEME.effects}
        viewState={viewState}
        onViewStateChange={onViewStateChange}
        controller={true}
        layers={layers}
      >
        <Map
          mapStyle={mapStyle}
          mapboxAccessToken={MAPBOX_TOKEN}
        />
      </DeckGL>

      {/* 시간 표시 */}
      <h1 className='time'>
        TIME : {(String(parseInt(Math.round(time) / 60) % 24).length === 2) ? parseInt(Math.round(time) / 60) % 24 : '0'+String(parseInt(Math.round(time) / 60) % 24)} : {(String(Math.round(time) % 60).length === 2) ? Math.round(time) % 60 : '0'+String(Math.round(time) % 60)}
      </h1>


      {/* 컨트롤 패널 토글 버튼 */}
      <button
        onClick={() => setShowControls(!showControls)}
        style={{
          position: 'absolute',
          top: '10px',
          left: '10px',
          background: 'rgba(0,0,0,0.7)',
          color: '#fff',
          border: 'none',
          borderRadius: '4px',
          padding: '8px 12px',
          cursor: 'pointer',
          fontSize: '12px',
          zIndex: 101,
        }}
      >
        {showControls ? '✕ Close' : '⚙ Controls'}
      </button>

      {/* 컨트롤 패널 */}
      {showControls && (
        <div style={{...controlPanelStyle, top: '50px'}}>
          <div style={{fontWeight: 'bold', marginBottom: '12px', borderBottom: '1px solid #444', paddingBottom: '8px'}}>
            Visualization Options
          </div>

          {/* 레이어 모드 */}
          <div style={controlRowStyle}>
            <span>Layer Mode</span>
            <select
              value={vizLayerMode}
              onChange={(e) => setVizLayerMode(e.target.value)}
              style={selectStyle}
            >
              <option value="auto">Auto (LOD)</option>
              <option value="trips">Always Trips</option>
              <option value="heatmap">Always Scatter</option>
            </select>
          </div>

          {/* Auto LOD 옵션 */}
          {vizLayerMode === 'auto' && (
            <>
              <div style={{...controlRowStyle, marginTop: '8px', paddingTop: '8px', borderTop: '1px solid #333'}}>
                <span>Current Zoom</span>
                <span style={{color: '#0cf'}}>{currentZoom.toFixed(1)}</span>
              </div>
              <div style={controlRowStyle}>
                <span>Trips Threshold</span>
                <input
                  type="range"
                  min="10"
                  max="16"
                  step="1"
                  value={zoomThresholdTrips}
                  onChange={(e) => setZoomThresholdTrips(parseFloat(e.target.value))}
                  style={{width: '60px'}}
                />
                <span style={{width: '25px', textAlign: 'right'}}>{zoomThresholdTrips}</span>
              </div>
            </>
          )}

          <div style={{marginTop: '8px', paddingTop: '8px', borderTop: '1px solid #333'}}></div>

          {/* 택시 표시 */}
          <div style={controlRowStyle}>
            <span>Show Taxis</span>
            <input
              type="checkbox"
              checked={showDrivers}
              onChange={(e) => setShowDrivers(e.target.checked)}
              style={{width: '18px', height: '18px'}}
            />
          </div>

          {/* 승객 표시 */}
          <div style={controlRowStyle}>
            <span>Show Passengers</span>
            <input
              type="checkbox"
              checked={showPassengers}
              onChange={(e) => setShowPassengers(e.target.checked)}
              style={{width: '18px', height: '18px'}}
            />
          </div>

          {/* 차량 표시 비율 */}
          <div style={controlRowStyle}>
            <span>Vehicle Ratio</span>
            <input
              type="range"
              min="0.1"
              max="1"
              step="0.1"
              value={vehicleRatio}
              onChange={(e) => setVehicleRatio(parseFloat(e.target.value))}
              style={{width: '80px'}}
            />
            <span style={{width: '35px', textAlign: 'right'}}>{Math.round(vehicleRatio * 100)}%</span>
          </div>

          {/* 경로 길이 - Trips 모드에서만 표시 */}
          {(vizLayerMode === 'trips' || (vizLayerMode === 'auto' && currentZoom >= zoomThresholdTrips)) && (
            <div style={controlRowStyle}>
              <span>Trail Length</span>
              <input
                type="range"
                min="0.05"
                max="1"
                step="0.05"
                value={trailLength}
                onChange={(e) => setTrailLength(parseFloat(e.target.value))}
                style={{width: '80px'}}
              />
              <span style={{width: '30px', textAlign: 'right'}}>{trailLength.toFixed(2)}</span>
            </div>
          )}

          {/* 범례 */}
          <div style={{marginTop: '12px', borderTop: '1px solid #444', paddingTop: '8px', fontSize: '11px'}}>
            <div style={{fontWeight: 'bold', marginBottom: '6px'}}>Legend</div>
            <div style={{display: 'flex', alignItems: 'center', marginBottom: '4px'}}>
              <span style={{width: '12px', height: '12px', background: 'rgb(0,200,255)', borderRadius: '50%', marginRight: '8px'}}></span>
              <span>Occupied (with passenger)</span>
            </div>
            <div style={{display: 'flex', alignItems: 'center', marginBottom: '4px'}}>
              <span style={{width: '12px', height: '12px', background: 'rgb(255,20,147)', borderRadius: '50%', marginRight: '8px'}}></span>
              <span>Dispatching (empty)</span>
            </div>
            <div style={{display: 'flex', alignItems: 'center', marginBottom: '4px'}}>
              <span style={{width: '12px', height: '12px', background: 'rgb(128,128,128)', borderRadius: '50%', marginRight: '8px'}}></span>
              <span>Idle (waiting)</span>
            </div>
            <div style={{display: 'flex', alignItems: 'center'}}>
              <span style={{width: '12px', height: '12px', background: 'rgb(255,255,0)', borderRadius: '50%', marginRight: '8px'}}></span>
              <span>Waiting Passenger</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Trip;