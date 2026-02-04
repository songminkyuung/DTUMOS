import React, { useState } from 'react';
import '../css/algorithm-editor.css';

/**
 * Algorithm Editor component for viewing and editing algorithm code
 */
const AlgorithmEditor = ({ initialCode, algorithmName, algorithmType, onSave }) => {
  const [code, setCode] = useState(initialCode || getDefaultTemplate(algorithmType));
  const [name, setName] = useState(algorithmName || 'CustomAlgorithm');
  const [type, setType] = useState(algorithmType || 'dispatch');
  const [validationResult, setValidationResult] = useState(null);
  const [isValidating, setIsValidating] = useState(false);

  const handleValidate = async () => {
    setIsValidating(true);
    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/algorithm/validate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code }),
      });

      if (!response.ok) throw new Error('Validation request failed');
      const result = await response.json();

      setValidationResult(result);
    } catch (error) {
      setValidationResult({
        valid: false,
        errors: [error.message],
        warnings: [],
      });
    } finally {
      setIsValidating(false);
    }
  };

  const handleSave = async () => {
    if (!validationResult?.valid) {
      await handleValidate();
      if (!validationResult?.valid) {
        alert('Please fix validation errors before saving.');
        return;
      }
    }

    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/algorithm/create`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name,
          algorithm_type: type,
          code,
          description: `Custom ${type} algorithm`,
        }),
      });

      if (!response.ok) throw new Error('Save failed');
      const result = await response.json();

      if (onSave) onSave(result);
      alert(`Algorithm '${name}' saved successfully!`);
    } catch (error) {
      alert(`Error: ${error.message}`);
    }
  };

  return (
    <div className="algorithm-editor">
      <div className="editor-header">
        <div className="editor-info">
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Algorithm Name"
            className="name-input"
          />
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="dispatch">Dispatch</option>
            <option value="relocation">Relocation</option>
            <option value="multimodal">Multimodal</option>
          </select>
        </div>
        <div className="editor-actions">
          <button onClick={handleValidate} disabled={isValidating}>
            {isValidating ? 'Validating...' : 'Validate'}
          </button>
          <button onClick={handleSave} className="save-btn">
            Save
          </button>
        </div>
      </div>

      {validationResult && (
        <div className={`validation-result ${validationResult.valid ? 'valid' : 'invalid'}`}>
          <span className="validation-status">
            {validationResult.valid ? '✓ Valid' : '✗ Invalid'}
          </span>
          {validationResult.errors?.length > 0 && (
            <ul className="error-list">
              {validationResult.errors.map((err, i) => (
                <li key={i} className="error">{err}</li>
              ))}
            </ul>
          )}
          {validationResult.warnings?.length > 0 && (
            <ul className="warning-list">
              {validationResult.warnings.map((warn, i) => (
                <li key={i} className="warning">{warn}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      <textarea
        className="code-editor"
        value={code}
        onChange={(e) => {
          setCode(e.target.value);
          setValidationResult(null);
        }}
        spellCheck={false}
      />

      <div className="editor-footer">
        <span className="line-count">
          {code.split('\n').length} lines
        </span>
        <span className="char-count">
          {code.length} characters
        </span>
      </div>
    </div>
  );
};

const getDefaultTemplate = (type) => {
  if (type === 'dispatch') {
    return `"""
Custom Dispatch Algorithm
"""

from typing import List, Tuple, Dict, Any
import numpy as np
import pandas as pd
from dtumos.agentic.base_algorithms import DispatchAlgorithm


class CustomDispatcher(DispatchAlgorithm):
    """Custom dispatch algorithm implementation."""

    def dispatch(
        self,
        requests: pd.DataFrame,
        vehicles: pd.DataFrame,
        cost_matrix: np.ndarray,
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, int]]:
        assignments = []
        assigned_vehicles = set()
        max_pickup_time = constraints.get("max_pickup_time", float("inf"))

        for req_idx in range(len(requests)):
            costs = cost_matrix[req_idx, :]
            for veh_idx in np.argsort(costs):
                if veh_idx not in assigned_vehicles:
                    if costs[veh_idx] <= max_pickup_time:
                        assignments.append((req_idx, veh_idx))
                        assigned_vehicles.add(veh_idx)
                        break

        return assignments
`;
  } else if (type === 'relocation') {
    return `"""
Custom Relocation Algorithm
"""

from typing import List, Tuple, Dict, Any
import numpy as np
import pandas as pd
from dtumos.agentic.base_algorithms import RelocationAlgorithm


class CustomRelocator(RelocationAlgorithm):
    """Custom relocation algorithm implementation."""

    def relocate(
        self,
        idle_vehicles: pd.DataFrame,
        demand_forecast: np.ndarray,
        zone_info: Dict[str, Any],
        constraints: Dict[str, Any],
    ) -> List[Tuple[int, Tuple[float, float]]]:
        relocations = []
        centroids = zone_info.get("centroids", [])

        if not centroids:
            return relocations

        # Simple: move to highest demand zone
        zone_demand = demand_forecast.sum(axis=1)
        best_zone = np.argmax(zone_demand)
        target = centroids[best_zone]

        for idx, (_, veh) in enumerate(idle_vehicles.iterrows()):
            relocations.append((idx, target))

        return relocations
`;
  } else {
    return `"""
Custom Multimodal Algorithm
"""

from typing import List, Dict, Any
from dtumos.agentic.base_algorithms import MultimodalAlgorithm


class CustomPlanner(MultimodalAlgorithm):
    """Custom multimodal trip planner."""

    def route(
        self,
        request: Dict[str, Any],
        available_modes: List[str],
        mode_schedules: Dict[str, Any],
        constraints: Dict[str, Any],
    ) -> Dict[str, Any]:
        # Simple taxi-only route
        origin = (request.get("origin_lat", 0), request.get("origin_lon", 0))
        destination = (request.get("destination_lat", 0), request.get("destination_lon", 0))

        return {
            "segments": [{
                "mode": "taxi",
                "origin_lat": origin[0],
                "origin_lon": origin[1],
                "destination_lat": destination[0],
                "destination_lon": destination[1],
                "duration": 15,
            }],
            "total_time": 15,
            "total_cost": 5000,
            "transfers": 0,
        }
`;
  }
};

export default AlgorithmEditor;
