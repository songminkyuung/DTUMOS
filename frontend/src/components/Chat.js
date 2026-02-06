import React, { useState, useRef, useEffect } from 'react';
import '../css/chat.css';

/**
 * Chat component for agentic AI interaction
 * Allows users to send natural language requests and receive responses
 */
const Chat = ({ onSimulationStart }) => {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: 'Hello! I can help you run simulations and optimize algorithms. Try:\n\n' +
        '• "Run simulation with 200 taxis"\n' +
        '• "Optimize dispatch for low wait time"\n' +
        '• "Compare in_order vs ortools algorithms"',
    },
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
    setIsLoading(true);

    try {
      const response = await processRequest(userMessage);
      setMessages(prev => [...prev, { role: 'assistant', content: response }]);
    } catch (error) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Error: ${error.message}`,
        isError: true,
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const processRequest = async (request) => {
    const requestLower = request.toLowerCase();

    // Parse intent
    if (requestLower.includes('simulate') || requestLower.includes('run')) {
      return await runSimulation(request);
    } else if (requestLower.includes('optimize') || requestLower.includes('generate')) {
      return await runOptimization(request);
    } else if (requestLower.includes('compare')) {
      return await runComparison(request);
    } else if (requestLower.includes('list') && requestLower.includes('algorithm')) {
      return await listAlgorithms();
    } else {
      return processNaturalLanguage(request);
    }
  };

  const runSimulation = async (request) => {
    // Extract parameters from request
    const taxis = extractNumber(request, ['taxi', 'vehicle', 'car']) || 100;
    const dispatch = request.includes('ortools') ? 'ortools' : 'in_order';

    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/simulation/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          taxis,
          dispatch_mode: dispatch,
          fast_routing: true,
        }),
      });

      if (!response.ok) throw new Error('Simulation failed');
      const result = await response.json();

      if (onSimulationStart) {
        onSimulationStart(result.simulation_id);
      }

      return formatSimulationResult(result);
    } catch (error) {
      // Fallback to mock response if API unavailable
      return `Simulation started with ${taxis} taxis using ${dispatch} dispatch.\n\n` +
        `(Note: API not available. Connect to backend for real results.)`;
    }
  };

  const runOptimization = async (request) => {
    const objective = extractObjective(request);
    const constraints = extractConstraints(request);

    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/agent/optimize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          objective,
          constraints,
          max_iterations: 3,
        }),
      });

      if (!response.ok) throw new Error('Optimization failed');
      const result = await response.json();

      return formatOptimizationResult(result);
    } catch (error) {
      return `Starting optimization for: "${objective}"\n\n` +
        `Constraints: ${constraints.join(', ') || 'None'}\n\n` +
        `(API not available. Install dtumos[agentic] and start the API server.)`;
    }
  };

  const runComparison = async (request) => {
    // Extract algorithms to compare
    const algorithms = ['in_order', 'ortools'];

    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/simulation/experiment`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: 'comparison',
          algorithms,
          taxis: 100,
        }),
      });

      if (!response.ok) throw new Error('Experiment failed');
      const result = await response.json();

      return formatExperimentResult(result);
    } catch (error) {
      return `Comparing algorithms: ${algorithms.join(' vs ')}\n\n` +
        `(API not available for real comparison.)`;
    }
  };

  const listAlgorithms = async () => {
    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/algorithm/list`);
      if (!response.ok) throw new Error('Failed to list algorithms');
      const result = await response.json();

      let output = 'Available Algorithms:\n\n';
      output += 'Built-in:\n';
      Object.entries(result.builtin || {}).forEach(([type, algos]) => {
        if (algos.length > 0) {
          output += `  ${type}: ${algos.join(', ')}\n`;
        }
      });

      if (result.registered && Object.values(result.registered).some(v => v.length > 0)) {
        output += '\nRegistered:\n';
        Object.entries(result.registered).forEach(([type, algos]) => {
          if (algos.length > 0) {
            output += `  ${type}: ${algos.join(', ')}\n`;
          }
        });
      }

      return output;
    } catch (error) {
      return 'Built-in Algorithms:\n' +
        '  dispatch: in_order, ortools\n\n' +
        '(Connect API for custom algorithms)';
    }
  };

  const processNaturalLanguage = async (request) => {
    const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

    try {
      const response = await fetch(`${apiUrl}/api/agent/natural`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ request }),
      });

      if (!response.ok) throw new Error('Failed to process request');
      const result = await response.json();

      return `Understood your request:\n\n` +
        `Objective: ${result.objective}\n` +
        `Type: ${result.algorithm_type}\n` +
        `Approach: ${result.approach}\n\n` +
        `Would you like me to run this optimization?`;
    } catch (error) {
      return "I can help with:\n\n" +
        "• 'Run simulation with N taxis'\n" +
        "• 'Optimize [objective]'\n" +
        "• 'Compare algorithms'\n" +
        "• 'List algorithms'\n\n" +
        "What would you like to do?";
    }
  };

  // Helper functions
  const extractNumber = (text, keywords) => {
    for (const keyword of keywords) {
      const match = text.match(new RegExp(`(\\d+)\\s*${keyword}`, 'i'));
      if (match) return parseInt(match[1]);
    }
    const numberMatch = text.match(/\d+/);
    return numberMatch ? parseInt(numberMatch[0]) : null;
  };

  const extractObjective = (text) => {
    const objectivePatterns = [
      /optimize\s+(.+?)(?:\s+with|\s+constraint|$)/i,
      /minimize\s+(.+?)(?:\s+with|\s+while|$)/i,
      /maximize\s+(.+?)(?:\s+with|\s+while|$)/i,
    ];

    for (const pattern of objectivePatterns) {
      const match = text.match(pattern);
      if (match) return match[1].trim();
    }
    return 'minimize wait time';
  };

  const extractConstraints = (text) => {
    const constraints = [];
    if (text.includes('utilization')) constraints.push('maintain utilization');
    if (text.includes('pickup') || text.includes('wait')) {
      const match = text.match(/(\d+)\s*(?:min|minute)/);
      if (match) constraints.push(`max pickup time ${match[1]} min`);
    }
    return constraints;
  };

  const formatSimulationResult = (result) => {
    return `Simulation completed!\n\n` +
      `ID: ${result.simulation_id}\n` +
      `Status: ${result.status}\n\n` +
      `Results:\n` +
      `  Total passengers: ${result.results?.total_passengers || 'N/A'}\n` +
      `  Served: ${result.results?.served_passengers || 'N/A'}\n` +
      `  Failed: ${result.results?.failed_passengers || 0}\n` +
      `  Success rate: ${result.results?.success_rate || 'N/A'}`;
  };

  const formatOptimizationResult = (result) => {
    let output = `Optimization ${result.status}!\n\n`;
    output += `Iterations: ${result.iterations}\n`;
    if (result.algorithm_name) output += `Algorithm: ${result.algorithm_name}\n`;

    if (result.best_metrics && Object.keys(result.best_metrics).length > 0) {
      output += '\nMetrics:\n';
      Object.entries(result.best_metrics).forEach(([key, value]) => {
        if (typeof value === 'number') {
          output += `  ${key}: ${value.toFixed(2)}\n`;
        }
      });
    }

    if (result.insights && result.insights.length > 0) {
      output += '\nInsights:\n';
      result.insights.slice(0, 3).forEach(insight => {
        output += `  • ${insight}\n`;
      });
    }

    return output;
  };

  const formatExperimentResult = (result) => {
    let output = `Experiment: ${result.experiment_name}\n\n`;

    if (result.results) {
      output += 'Results:\n';
      Object.entries(result.results).forEach(([algo, data]) => {
        output += `  ${algo}: ${data.success_rate || 'N/A'}\n`;
      });
    }

    if (result.comparison) {
      output += `\nWinner: ${result.comparison.winner}\n`;
      output += `Reason: ${result.comparison.reason}`;
    }

    return output;
  };

  return (
    <div className="chat-container">
      <div className="chat-header">
        <h2>DTUMOS Agent</h2>
        <span className="status-indicator">
          {isLoading ? 'Processing...' : 'Ready'}
        </span>
      </div>

      <div className="chat-messages">
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`message ${msg.role} ${msg.isError ? 'error' : ''}`}
          >
            <div className="message-content">
              {msg.content.split('\n').map((line, i) => (
                <React.Fragment key={i}>
                  {line}
                  {i < msg.content.split('\n').length - 1 && <br />}
                </React.Fragment>
              ))}
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="message assistant loading">
            <div className="typing-indicator">
              <span></span>
              <span></span>
              <span></span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form className="chat-input" onSubmit={handleSubmit}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type a request... (e.g., 'Run simulation with 200 taxis')"
          disabled={isLoading}
        />
        <button type="submit" disabled={isLoading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
};

export default Chat;
