import React, { useState, useEffect } from 'react';
import '../css/experiments.css';

/**
 * Experiments component for A/B testing and result comparison
 */
const Experiments = () => {
  const [experiments, setExperiments] = useState([]);
  const [selectedExperiment, setSelectedExperiment] = useState(null);
  const [isRunning, setIsRunning] = useState(false);
  const [newExperiment, setNewExperiment] = useState({
    name: '',
    algorithms: ['in_order', 'ortools'],
    taxis: 100,
    time_start: 1080,
    time_end: 1440,
  });

  useEffect(() => {
    // Load past experiments from local storage
    const saved = localStorage.getItem('dtumos_experiments');
    if (saved) {
      setExperiments(JSON.parse(saved));
    }
  }, []);

  const saveExperiments = (exps) => {
    localStorage.setItem('dtumos_experiments', JSON.stringify(exps));
    setExperiments(exps);
  };

  const runExperiment = async () => {
    if (!newExperiment.name) {
      alert('Please enter an experiment name');
      return;
    }

    setIsRunning(true);
    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/simulation/experiment`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newExperiment),
      });

      if (!response.ok) throw new Error('Experiment failed');
      const result = await response.json();

      const experiment = {
        id: Date.now(),
        ...newExperiment,
        results: result.results,
        comparison: result.comparison,
        timestamp: new Date().toISOString(),
      };

      const updated = [...experiments, experiment];
      saveExperiments(updated);
      setSelectedExperiment(experiment);
      setNewExperiment({ ...newExperiment, name: '' });
    } catch (error) {
      // Create mock experiment for demo
      const mockExperiment = {
        id: Date.now(),
        ...newExperiment,
        results: {
          in_order: { success_rate: '92.5%', failed_passengers: 75 },
          ortools: { success_rate: '98.2%', failed_passengers: 18 },
        },
        comparison: {
          winner: 'ortools',
          reason: 'Higher success rate with fewer failed passengers',
        },
        timestamp: new Date().toISOString(),
        mock: true,
      };

      const updated = [...experiments, mockExperiment];
      saveExperiments(updated);
      setSelectedExperiment(mockExperiment);
      setNewExperiment({ ...newExperiment, name: '' });
    } finally {
      setIsRunning(false);
    }
  };

  const deleteExperiment = (id) => {
    const updated = experiments.filter(exp => exp.id !== id);
    saveExperiments(updated);
    if (selectedExperiment?.id === id) {
      setSelectedExperiment(null);
    }
  };

  const toggleAlgorithm = (algo) => {
    const current = newExperiment.algorithms;
    if (current.includes(algo)) {
      if (current.length > 1) {
        setNewExperiment({
          ...newExperiment,
          algorithms: current.filter(a => a !== algo),
        });
      }
    } else {
      setNewExperiment({
        ...newExperiment,
        algorithms: [...current, algo],
      });
    }
  };

  return (
    <div className="experiments-container">
      <div className="experiments-sidebar">
        <h3>Experiments</h3>
        <div className="experiment-list">
          {experiments.length === 0 ? (
            <p className="no-experiments">No experiments yet</p>
          ) : (
            experiments.map(exp => (
              <div
                key={exp.id}
                className={`experiment-item ${selectedExperiment?.id === exp.id ? 'selected' : ''}`}
                onClick={() => setSelectedExperiment(exp)}
              >
                <span className="exp-name">{exp.name}</span>
                <span className="exp-winner">{exp.comparison?.winner || 'N/A'}</span>
                <button
                  className="delete-btn"
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteExperiment(exp.id);
                  }}
                >
                  ×
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="experiments-main">
        <div className="new-experiment">
          <h3>New Experiment</h3>
          <div className="form-row">
            <label>Name:</label>
            <input
              type="text"
              value={newExperiment.name}
              onChange={(e) => setNewExperiment({ ...newExperiment, name: e.target.value })}
              placeholder="Experiment name"
            />
          </div>

          <div className="form-row">
            <label>Algorithms:</label>
            <div className="algorithm-checkboxes">
              {['in_order', 'ortools', 'FIFODispatcher', 'NearestDispatcher'].map(algo => (
                <label key={algo} className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={newExperiment.algorithms.includes(algo)}
                    onChange={() => toggleAlgorithm(algo)}
                  />
                  {algo}
                </label>
              ))}
            </div>
          </div>

          <div className="form-row">
            <label>Taxis:</label>
            <input
              type="number"
              value={newExperiment.taxis}
              onChange={(e) => setNewExperiment({ ...newExperiment, taxis: parseInt(e.target.value) || 100 })}
            />
          </div>

          <div className="form-row">
            <label>Time Range:</label>
            <input
              type="number"
              value={newExperiment.time_start}
              onChange={(e) => setNewExperiment({ ...newExperiment, time_start: parseInt(e.target.value) || 1080 })}
              style={{ width: '80px' }}
            />
            <span>to</span>
            <input
              type="number"
              value={newExperiment.time_end}
              onChange={(e) => setNewExperiment({ ...newExperiment, time_end: parseInt(e.target.value) || 1440 })}
              style={{ width: '80px' }}
            />
          </div>

          <button
            className="run-btn"
            onClick={runExperiment}
            disabled={isRunning}
          >
            {isRunning ? 'Running...' : 'Run Experiment'}
          </button>
        </div>

        {selectedExperiment && (
          <div className="experiment-results">
            <h3>Results: {selectedExperiment.name}</h3>
            {selectedExperiment.mock && (
              <p className="mock-notice">(Demo data - connect API for real results)</p>
            )}

            <div className="results-grid">
              {Object.entries(selectedExperiment.results || {}).map(([algo, data]) => (
                <div
                  key={algo}
                  className={`result-card ${selectedExperiment.comparison?.winner === algo ? 'winner' : ''}`}
                >
                  <h4>{algo}</h4>
                  <div className="metrics">
                    <div className="metric">
                      <span className="label">Success Rate</span>
                      <span className="value">{data.success_rate || 'N/A'}</span>
                    </div>
                    <div className="metric">
                      <span className="label">Failed</span>
                      <span className="value">{data.failed_passengers ?? 'N/A'}</span>
                    </div>
                  </div>
                  {selectedExperiment.comparison?.winner === algo && (
                    <div className="winner-badge">Winner</div>
                  )}
                </div>
              ))}
            </div>

            {selectedExperiment.comparison && (
              <div className="comparison-summary">
                <strong>Conclusion:</strong> {selectedExperiment.comparison.reason}
              </div>
            )}

            <p className="timestamp">
              Run at: {new Date(selectedExperiment.timestamp).toLocaleString()}
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default Experiments;
