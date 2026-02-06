import React, { useState, useMemo, useCallback } from 'react';
import DeckGL from '@deck.gl/react';
import { Map } from 'react-map-gl';
import { H3HexagonLayer } from '@deck.gl/geo-layers';
import { FlowmapLayer, PickingType } from '@flowmap.gl/layers';

// Green → Yellow → Red color ramp
const colorRamp = (t) => {
  t = Math.max(0, Math.min(1, t));
  if (t < 0.5) {
    const s = t * 2;
    return [Math.round(s * 255), 220, Math.round((1 - s) * 80), 180];
  }
  const s = (t - 0.5) * 2;
  return [255, Math.round((1 - s) * 220), 0, 200];
};

const GRADIENT_CSS = 'linear-gradient(90deg, rgb(0,220,80), rgb(255,220,0), rgb(255,0,0))';

const METRIC_LABELS = {
  demand: 'Request Count',
  failureRate: 'Failure Rate (%)',
  avgWaitTime: 'Avg Wait (min)',
};

/* ── Hex metric legend ── */
const HexLegend = ({ metric, effectiveMax, isClamped, colorScale }) => {
  const unit = metric === 'failureRate' ? '%' : '';
  const maxLabel = metric === 'failureRate'
    ? `${Math.round(effectiveMax)}%`
    : metric === 'avgWaitTime'
      ? `${effectiveMax.toFixed(1)} min`
      : String(Math.round(effectiveMax));

  return (
    <div className="map-legend">
      <div className="legend-title">
        {METRIC_LABELS[metric]}
        {colorScale === 'log' && (
          <span style={{ fontSize: 10, color: '#888', marginLeft: 4 }}>(log)</span>
        )}
      </div>
      <div className="legend-gradient" style={{ background: GRADIENT_CSS }} />
      <div className="legend-labels">
        <span>0{unit}</span>
        <span>{maxLabel}{isClamped ? '+' : ''}</span>
      </div>
    </div>
  );
};

/* ── Inline styles (matching Trip.js control panel) ── */
const panelStyle = {
  position: 'absolute',
  top: '10px',
  left: '10px',
  background: 'rgba(0,0,0,0.85)',
  color: '#fff',
  padding: '12px 16px',
  borderRadius: '8px',
  fontSize: '13px',
  width: '220px',
  zIndex: 100,
};

const rowStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  marginBottom: '8px',
};

const sliderStyle = { width: '80px' };
const valStyle = { width: '35px', textAlign: 'right', color: '#0cf', fontSize: '12px' };
const checkStyle = { width: '18px', height: '18px' };
const dividerStyle = { borderTop: '1px solid #333', marginTop: '8px', paddingTop: '8px' };
const sectionLabel = { fontSize: '11px', color: '#888', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: '0.5px' };

/* ── Flowmap control panel ── */
const FlowControlPanel = ({ config, onChange, show, onToggle }) => {
  const update = (key, val) => onChange(prev => ({ ...prev, [key]: val }));

  return (
    <>
      <button onClick={onToggle} style={{
        position: 'absolute', top: '10px', left: '10px',
        background: 'rgba(0,0,0,0.7)', color: '#fff', border: 'none',
        borderRadius: '4px', padding: '8px 12px', cursor: 'pointer',
        fontSize: '12px', zIndex: 101,
      }}>
        {show ? '\u2715 Close' : '\u2699 Settings'}
      </button>

      {show && (
        <div style={{ ...panelStyle, top: '50px' }}>
          <div style={{ fontWeight: 'bold', marginBottom: '12px', borderBottom: '1px solid #444', paddingBottom: '8px' }}>
            O-D Flow Settings
          </div>

          {/* Display */}
          <div style={sectionLabel}>Display</div>
          <div style={rowStyle}>
            <span>Top Flows</span>
            <input type="range" min="10" max="2000" step="10"
              value={config.maxTopFlowsDisplayNum}
              onChange={e => update('maxTopFlowsDisplayNum', Number(e.target.value))}
              style={sliderStyle} />
            <span style={valStyle}>{config.maxTopFlowsDisplayNum}</span>
          </div>

          <div style={rowStyle}>
            <span>Min Trips</span>
            <input type="range" min="1" max="50" step="1"
              value={config.minFlowCount}
              onChange={e => update('minFlowCount', Number(e.target.value))}
              style={sliderStyle} />
            <span style={valStyle}>{config.minFlowCount}</span>
          </div>

          <div style={rowStyle}>
            <span>Opacity</span>
            <input type="range" min="0" max="100" step="5"
              value={Math.round(config.opacity * 100)}
              onChange={e => update('opacity', Number(e.target.value) / 100)}
              style={sliderStyle} />
            <span style={valStyle}>{config.opacity.toFixed(2)}</span>
          </div>

          <div style={rowStyle}>
            <span>Fade</span>
            <input type="range" min="0" max="100" step="5"
              value={config.fadeEnabled ? config.fadeAmount : 0}
              onChange={e => {
                const v = Number(e.target.value);
                onChange(prev => ({ ...prev, fadeEnabled: v > 0, fadeAmount: v }));
              }}
              style={sliderStyle} />
            <span style={valStyle}>{config.fadeEnabled ? config.fadeAmount : 'Off'}</span>
          </div>

          <div style={dividerStyle} />

          {/* Clustering */}
          <div style={sectionLabel}>Clustering</div>
          <div style={rowStyle}>
            <span>Enabled</span>
            <input type="checkbox" checked={config.clusteringEnabled}
              onChange={e => update('clusteringEnabled', e.target.checked)}
              style={checkStyle} />
          </div>

          {config.clusteringEnabled && (
            <>
              <div style={rowStyle}>
                <span>Auto</span>
                <input type="checkbox" checked={config.clusteringAuto}
                  onChange={e => update('clusteringAuto', e.target.checked)}
                  style={checkStyle} />
              </div>

              {!config.clusteringAuto && (
                <div style={rowStyle}>
                  <span>Level</span>
                  <input type="range" min="1" max="15" step="1"
                    value={config.clusteringLevel}
                    onChange={e => update('clusteringLevel', Number(e.target.value))}
                    style={sliderStyle} />
                  <span style={valStyle}>{config.clusteringLevel}</span>
                </div>
              )}
            </>
          )}

          <div style={dividerStyle} />

          <div style={rowStyle}>
            <span>Location Totals</span>
            <input type="checkbox" checked={config.locationTotalsEnabled}
              onChange={e => update('locationTotalsEnabled', e.target.checked)}
              style={checkStyle} />
          </div>
        </div>
      )}
    </>
  );
};

/* ── Main component ── */
const SpatialMap = ({ hexData, flowmapData, metric, mapConfig, flowConfig, onFlowConfigChange, colorScale = 'linear' }) => {
  const [tooltip, setTooltip] = useState(null);
  const [showPanel, setShowPanel] = useState(true);

  // 98th-percentile clamping for hex metrics
  const { effectiveMax, isClamped } = useMemo(() => {
    if (!hexData || hexData.length === 0) return { effectiveMax: 1, isClamped: false };
    let values;
    if (metric === 'demand') values = hexData.map(h => h.count);
    else if (metric === 'failureRate') values = hexData.map(h => h.failureRate);
    else values = hexData.map(h => h.avgWaitTime);

    const sorted = [...values].sort((a, b) => a - b);
    const absMax = sorted[sorted.length - 1] || 1;
    const p98Idx = Math.floor(sorted.length * 0.98);
    const p98 = sorted[Math.min(p98Idx, sorted.length - 1)] || 1;
    const eff = Math.max(p98, 0.01);
    return { effectiveMax: eff, isClamped: absMax > eff * 1.01 };
  }, [hexData, metric]);

  const normalize = useCallback((rawVal) => {
    const clamped = Math.min(rawVal, effectiveMax);
    if (colorScale === 'log') {
      return effectiveMax > 0 ? Math.log(clamped + 1) / Math.log(effectiveMax + 1) : 0;
    }
    return effectiveMax > 0 ? clamped / effectiveMax : 0;
  }, [effectiveMax, colorScale]);

  // Pre-filter flows by minFlowCount
  const filteredFlowmapData = useMemo(() => {
    if (!flowmapData || !flowmapData.flows) return flowmapData;
    const minCount = flowConfig.minFlowCount || 1;
    if (minCount <= 1) return flowmapData;

    const filteredFlows = flowmapData.flows.filter(f => f.count >= minCount);
    // Only keep locations referenced by remaining flows
    const usedLocations = new Set();
    filteredFlows.forEach(f => { usedLocations.add(f.origin); usedLocations.add(f.dest); });
    const filteredLocations = flowmapData.locations.filter(l => usedLocations.has(l.id));

    return { locations: filteredLocations, flows: filteredFlows };
  }, [flowmapData, flowConfig.minFlowCount]);

  // Flowmap hover handler
  const handleFlowHover = useCallback((info) => {
    if (!info || !info.object) { setTooltip(null); return; }
    const { x, y, object } = info;
    if (object.type === PickingType.LOCATION) {
      setTooltip({
        x, y,
        content: {
          title: object.name || 'Location',
          rows: [
            ['Incoming', object.totals?.incomingCount ?? 0],
            ['Outgoing', object.totals?.outgoingCount ?? 0],
            ['Internal', object.totals?.internalCount ?? 0],
          ],
        },
      });
    } else if (object.type === PickingType.FLOW) {
      const originName = object.origin?.name || object.origin?.id || '?';
      const destName = object.dest?.name || object.dest?.id || '?';
      setTooltip({
        x, y,
        content: {
          title: `${originName} \u2192 ${destName}`,
          rows: [['Trips', object.count]],
        },
      });
    } else {
      setTooltip(null);
    }
  }, []);

  const layers = [];

  if (metric === 'odFlow') {
    if (filteredFlowmapData && filteredFlowmapData.locations.length > 0) {
      layers.push(new FlowmapLayer({
        id: 'flowmap',
        data: filteredFlowmapData,
        pickable: true,
        darkMode: true,
        colorScheme: 'Viridis',
        opacity: flowConfig.opacity,
        fadeEnabled: flowConfig.fadeEnabled,
        fadeAmount: flowConfig.fadeAmount,
        fadeOpacityEnabled: flowConfig.fadeEnabled,
        clusteringEnabled: flowConfig.clusteringEnabled,
        clusteringAuto: flowConfig.clusteringAuto,
        clusteringLevel: flowConfig.clusteringAuto ? undefined : flowConfig.clusteringLevel,
        locationTotalsEnabled: flowConfig.locationTotalsEnabled,
        maxTopFlowsDisplayNum: flowConfig.maxTopFlowsDisplayNum,
        animationEnabled: false,
        locationsEnabled: true,
        getLocationId: (loc) => loc.id,
        getLocationLat: (loc) => loc.lat,
        getLocationLon: (loc) => loc.lon,
        getLocationName: (loc) => loc.name,
        getFlowOriginId: (flow) => flow.origin,
        getFlowDestId: (flow) => flow.dest,
        getFlowMagnitude: (flow) => flow.count,
        onHover: handleFlowHover,
      }));
    }
  } else {
    if (hexData.length > 0) {
      layers.push(new H3HexagonLayer({
        id: 'h3-hexagons',
        data: hexData,
        getHexagon: d => d.h3Index,
        getFillColor: d => {
          let rawVal;
          if (metric === 'demand') rawVal = d.count;
          else if (metric === 'failureRate') rawVal = d.failureRate;
          else rawVal = d.avgWaitTime;
          return colorRamp(normalize(rawVal));
        },
        extruded: false,
        pickable: true,
        opacity: 0.8,
        updateTriggers: {
          getFillColor: [metric, effectiveMax, colorScale],
        },
      }));
    }
  }

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <DeckGL
        initialViewState={{
          longitude: mapConfig.MAP_CENTER_LON || 127.12,
          latitude: mapConfig.MAP_CENTER_LAT || 37.42,
          zoom: (mapConfig.MAP_ZOOM || 11) + 0.5,
          pitch: 0,
          bearing: 0,
        }}
        controller={true}
        layers={layers}
        getTooltip={({ object }) => {
          if (!object || metric === 'odFlow') return null;
          return {
            text: [
              `Requests: ${object.count}`,
              `Failure Rate: ${object.failureRate.toFixed(1)}%`,
              `Avg Wait: ${object.avgWaitTime.toFixed(1)} min`,
            ].join('\n')
          };
        }}
        style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }}
      >
        <Map
          mapboxAccessToken={mapConfig.MAPBOX_TOKEN}
          mapStyle={mapConfig.MAPBOX_STYLE || 'mapbox://styles/mapbox/dark-v11'}
        />
        {/* Hex legend stays inside DeckGL (no interaction needed) */}
        {metric !== 'odFlow' && (
          <HexLegend
            metric={metric}
            effectiveMax={effectiveMax}
            isClamped={isClamped}
            colorScale={colorScale}
          />
        )}
      </DeckGL>

      {/* Flow control panel — OUTSIDE DeckGL so events don't conflict */}
      {metric === 'odFlow' && onFlowConfigChange && (
        <FlowControlPanel
          config={flowConfig}
          onChange={onFlowConfigChange}
          show={showPanel}
          onToggle={() => setShowPanel(v => !v)}
        />
      )}

      {/* Flow hover tooltip — also outside DeckGL */}
      {tooltip && (
        <div style={{
          position: 'absolute', left: tooltip.x + 14, top: tooltip.y,
          transform: 'translateY(-50%)',
          background: 'rgba(0,0,0,0.85)', color: '#fff',
          padding: '8px 12px', borderRadius: '6px', fontSize: '12px',
          pointerEvents: 'none', zIndex: 20, whiteSpace: 'nowrap',
          minWidth: '120px',
        }}>
          <div style={{ fontWeight: 'bold', marginBottom: '3px' }}>
            {tooltip.content.title}
          </div>
          {tooltip.content.rows.map(([label, val], i) => (
            <div key={i} style={{ display: 'flex', justifyContent: 'space-between', gap: '16px', color: '#aaa' }}>
              <span>{label}</span>
              <span style={{ color: '#0cf', fontWeight: 600 }}>{val}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default SpatialMap;
