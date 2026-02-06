import React, { useState, useRef, useEffect, useCallback } from 'react';
import ContextPanel from './ContextPanel';
import ParameterSidebar from './ParameterSidebar';
import '../css/chat.css';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

/**
 * Chat component for simulation execution + result interpretation via SSE streaming.
 * Integrates ParameterSidebar for direct parameter control and ContextPanel for KPI.
 */
const Chat = ({ onSimulationComplete, availableSimulations: externalSims }) => {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        '안녕하세요! DTUMOS 시뮬레이션 에이전트입니다.\n\n' +
        '시뮬레이션을 실행하거나 결과를 분석할 수 있습니다.\n\n' +
        '예시:\n' +
        '  "택시 200대로 18시~21시 시뮬레이션 돌려줘"\n' +
        '  "100대 vs 200대 비교해줘"\n' +
        '  "서비스율이 왜 낮은가요?"\n\n' +
        '오른쪽 패널에서 설정을 직접 조정할 수도 있습니다.',
    },
  ]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [isSimRunning, setIsSimRunning] = useState(false);
  const [conversationId, setConversationId] = useState(null);
  const [selectedSimIds, setSelectedSimIds] = useState([]);
  const [availableSimulations, setAvailableSimulations] = useState([]);
  const [simulationsLoading, setSimulationsLoading] = useState(false);
  const [contextData, setContextData] = useState(null);
  const [showPanel, setShowPanel] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [simulationHistory, setSimulationHistory] = useState([]);

  const messagesEndRef = useRef(null);
  const abortControllerRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    loadSimulations();
  }, []);

  // Load context data when selection changes
  useEffect(() => {
    if (selectedSimIds.length > 0) {
      loadContextData(selectedSimIds);
    } else {
      setContextData(null);
      setShowPanel(false);
    }
  }, [selectedSimIds]);

  const loadSimulations = async () => {
    setSimulationsLoading(true);
    try {
      const response = await fetch(`${API_URL}/api/agent/simulations`);
      if (!response.ok) throw new Error('Failed');
      const data = await response.json();
      setAvailableSimulations(data.simulations || []);
    } catch (error) {
      console.warn('Could not load simulations:', error.message);
      setAvailableSimulations([]);
    } finally {
      setSimulationsLoading(false);
    }
  };

  const loadContextData = async (ids) => {
    try {
      const response = await fetch(
        `${API_URL}/api/agent/context?simulation_ids=${ids.join(',')}`
      );
      if (!response.ok) throw new Error('Failed');
      const data = await response.json();
      setContextData(data.simulations || []);
      setShowPanel(true);
    } catch (error) {
      console.warn('Could not load context data:', error.message);
    }
  };

  const parseSSE = (text) => {
    const events = [];
    const lines = text.split('\n');
    let currentEvent = null;
    let currentData = null;

    for (const line of lines) {
      if (line.startsWith('event:')) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        currentData = line.slice(5);
      } else if (line === '' && currentEvent !== null) {
        events.push({ event: currentEvent, data: currentData || '' });
        currentEvent = null;
        currentData = null;
      }
    }
    if (currentEvent !== null) {
      events.push({ event: currentEvent, data: currentData || '' });
    }
    return events;
  };

  const streamChat = useCallback(
    async (message, simIds) => {
      setIsStreaming(true);
      abortControllerRef.current = new AbortController();
      setMessages((prev) => [...prev, { role: 'assistant', content: '', streaming: true }]);

      try {
        const body = {
          message: message || '',
          simulation_ids: simIds || selectedSimIds,
          conversation_id: conversationId,
        };

        const response = await fetch(`${API_URL}/api/agent/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
          signal: abortControllerRef.current.signal,
        });

        if (!response.ok) throw new Error(`API error: ${response.status}`);

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const events = parseSSE(buffer);
          const lastIdx = buffer.lastIndexOf('\n\n');
          if (lastIdx !== -1) buffer = buffer.slice(lastIdx + 2);

          for (const evt of events) {
            switch (evt.event) {
              case 'metadata': {
                const meta = JSON.parse(evt.data);
                setConversationId(meta.conversation_id);
                break;
              }
              case 'token':
                setMessages((prev) => {
                  const updated = [...prev];
                  const last = updated[updated.length - 1];
                  if (last?.role === 'assistant' && last.streaming) {
                    updated[updated.length - 1] = { ...last, content: last.content + evt.data };
                  }
                  return updated;
                });
                break;
              case 'progress': {
                const progress = JSON.parse(evt.data);
                const step = progress.step;
                let progressMsg = progress.message || '';

                if (step === 'simulating') {
                  setIsSimRunning(true);
                  progressMsg = `시뮬레이션 실행 중... ${progress.progress}/${progress.total}`;
                } else if (step === 'analyzing' || step === 'comparing') {
                  progressMsg = progress.message || '분석 중...';
                }

                if (progressMsg) {
                  setMessages((prev) => {
                    const updated = [...prev];
                    // Find last progress message and update it, or insert before streaming
                    const lastProgressIdx = updated.findLastIndex(
                      (m) => m.role === 'progress'
                    );
                    const progressMessage = {
                      role: 'progress',
                      content: progressMsg,
                      progress: step === 'simulating' ? progress.progress : null,
                      total: step === 'simulating' ? progress.total : null,
                    };

                    if (lastProgressIdx >= 0) {
                      updated[lastProgressIdx] = progressMessage;
                    } else {
                      // Insert before the streaming assistant message
                      const streamIdx = updated.findLastIndex((m) => m.streaming);
                      if (streamIdx >= 0) {
                        updated.splice(streamIdx, 0, progressMessage);
                      } else {
                        updated.push(progressMessage);
                      }
                    }
                    return updated;
                  });
                }
                break;
              }
              case 'sim_complete': {
                setIsSimRunning(false);
                const completeData = JSON.parse(evt.data);
                const simId = completeData.simulation_id;
                const summary = completeData.summary;

                // Add to history
                setSimulationHistory((prev) => [
                  {
                    id: simId,
                    params: summary?.parameters,
                    summary: summary,
                  },
                  ...prev,
                ]);

                // Refresh simulation list
                loadSimulations();

                // Notify parent
                if (onSimulationComplete) {
                  onSimulationComplete(completeData);
                }

                // Replace progress message with complete message
                setMessages((prev) => {
                  const updated = prev.filter((m) => m.role !== 'progress');
                  updated.push({
                    role: 'sim-complete',
                    content: `${simId} 완료 (${summary?.results?.success_rate || ''} 서비스율)`,
                  });
                  return updated;
                });
                break;
              }
              case 'done':
                setMessages((prev) => {
                  const updated = [...prev];
                  const last = updated[updated.length - 1];
                  if (last?.streaming) {
                    updated[updated.length - 1] = { ...last, streaming: false };
                  }
                  return updated;
                });
                break;
              case 'error': {
                const err = JSON.parse(evt.data);
                setIsSimRunning(false);
                setMessages((prev) => {
                  const updated = [...prev];
                  const last = updated[updated.length - 1];
                  if (last?.streaming) {
                    updated[updated.length - 1] = {
                      ...last,
                      content: err.error || '오류가 발생했습니다.',
                      streaming: false,
                      isError: true,
                    };
                  }
                  return updated;
                });
                break;
              }
              default:
                break;
            }
          }
        }
      } catch (error) {
        setIsSimRunning(false);
        if (error.name === 'AbortError') {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last?.streaming) {
              updated[updated.length - 1] = {
                ...last,
                content: last.content + '\n\n(중단됨)',
                streaming: false,
              };
            }
            return updated;
          });
        } else {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last?.streaming) {
              updated[updated.length - 1] = {
                ...last,
                content:
                  'API 서버에 연결할 수 없습니다.\n\n' +
                  '백엔드 서버를 시작해주세요:\n' +
                  'GOOGLE_API_KEY=... dtumos-api',
                streaming: false,
                isError: true,
              };
            }
            return updated;
          });
        }
      } finally {
        setIsStreaming(false);
        abortControllerRef.current = null;
      }
    },
    [conversationId, selectedSimIds, onSimulationComplete]
  );

  const handleAddSimulation = useCallback(
    (e) => {
      const id = e.target.value;
      if (!id || selectedSimIds.includes(id)) {
        e.target.value = '';
        return;
      }

      const newIds = [...selectedSimIds, id];
      setSelectedSimIds(newIds);
      setConversationId(null);

      const name = id.split('/').pop();
      const count = newIds.length;
      setMessages((prev) => [
        ...prev,
        {
          role: 'system',
          content:
            count === 1
              ? `"${name}" 결과를 분석합니다...`
              : `"${name}" 추가 (총 ${count}개 선택). 비교 분석합니다...`,
        },
      ]);

      streamChat('', newIds);
      e.target.value = '';
    },
    [selectedSimIds, streamChat]
  );

  const handleRemoveSimulation = useCallback(
    (idToRemove) => {
      const newIds = selectedSimIds.filter((id) => id !== idToRemove);
      setSelectedSimIds(newIds);
      setConversationId(null);

      if (newIds.length === 0) {
        setContextData(null);
        setShowPanel(false);
      } else {
        const name = idToRemove.split('/').pop();
        setMessages((prev) => [
          ...prev,
          { role: 'system', content: `"${name}" 제거됨. ${newIds.length}개 시뮬레이션 분석 중...` },
        ]);
        streamChat('', newIds);
      }
    },
    [selectedSimIds, streamChat]
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || isStreaming) return;

    const userMessage = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', content: userMessage }]);
    await streamChat(userMessage);
  };

  const handleStop = () => {
    if (abortControllerRef.current) abortControllerRef.current.abort();
  };

  // Run simulation directly from sidebar (no LLM)
  const handleSidebarRun = useCallback(
    async (params) => {
      const timeStartStr = `${Math.floor(params.time_start / 60)}시`;
      const timeEndStr = `${Math.floor(params.time_end / 60)}시`;
      const msg = `Direct Run: 택시 ${params.taxis}대, ${timeStartStr}~${timeEndStr}, ${params.dispatch_mode} 모드`;

      setMessages((prev) => [...prev, { role: 'system', content: msg }]);
      setIsStreaming(true);
      setMessages((prev) => [...prev, { role: 'assistant', content: '', streaming: true }]);

      abortControllerRef.current = new AbortController();

      try {
        const response = await fetch(`${API_URL}/api/simulation/run-stream`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(params),
          signal: abortControllerRef.current.signal,
        });

        if (!response.ok) throw new Error(`API error: ${response.status}`);

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const events = parseSSE(buffer);
          const lastIdx = buffer.lastIndexOf('\n\n');
          if (lastIdx !== -1) buffer = buffer.slice(lastIdx + 2);

          for (const evt of events) {
            switch (evt.event) {
              case 'progress': {
                const progress = JSON.parse(evt.data);
                const step = progress.step;
                let progressMsg = progress.message || '';

                if (step === 'simulating') {
                  setIsSimRunning(true);
                  progressMsg = `시뮬레이션 실행 중... ${progress.progress}/${progress.total}`;
                } else if (step === 'preparing') {
                  progressMsg = progress.message || '데이터 준비 중...';
                }

                if (progressMsg) {
                  setMessages((prev) => {
                    const updated = [...prev];
                    const lastProgressIdx = updated.findLastIndex((m) => m.role === 'progress');
                    const progressMessage = {
                      role: 'progress',
                      content: progressMsg,
                      progress: step === 'simulating' ? progress.progress : null,
                      total: step === 'simulating' ? progress.total : null,
                    };

                    if (lastProgressIdx >= 0) {
                      updated[lastProgressIdx] = progressMessage;
                    } else {
                      const streamIdx = updated.findLastIndex((m) => m.streaming);
                      if (streamIdx >= 0) {
                        updated.splice(streamIdx, 0, progressMessage);
                      } else {
                        updated.push(progressMessage);
                      }
                    }
                    return updated;
                  });
                }
                break;
              }
              case 'sim_complete': {
                setIsSimRunning(false);
                const completeData = JSON.parse(evt.data);
                const simId = completeData.simulation_id;
                const summary = completeData.summary;

                setSimulationHistory((prev) => [
                  { id: simId, params: summary?.parameters, summary },
                  ...prev,
                ]);

                loadSimulations();

                if (onSimulationComplete) {
                  onSimulationComplete(completeData);
                }

                // Auto-select the new simulation for context panel
                const fullSimId = `scenario_base/${simId}`;
                setSelectedSimIds((prev) =>
                  prev.includes(fullSimId) ? prev : [...prev, fullSimId]
                );

                // Build result text without LLM
                const resultText =
                  `시뮬레이션 완료: ${simId}\n\n` +
                  `- 총 승객: ${summary?.results?.total_passengers || 'N/A'}명\n` +
                  `- 서비스 성공: ${summary?.results?.served_passengers || 'N/A'}명\n` +
                  `- 서비스 실패: ${summary?.results?.failed_passengers || 'N/A'}명\n` +
                  `- 서비스율: ${summary?.results?.success_rate || 'N/A'}\n\n` +
                  `결과 분석이 필요하면 질문해주세요.`;

                setMessages((prev) => {
                  const updated = prev.filter((m) => m.role !== 'progress');
                  // Update the streaming assistant message with result text
                  const lastIdx = updated.length - 1;
                  if (lastIdx >= 0 && updated[lastIdx].streaming) {
                    updated[lastIdx] = {
                      ...updated[lastIdx],
                      content: resultText,
                      streaming: false,
                    };
                  }
                  return updated;
                });
                break;
              }
              case 'error': {
                const err = JSON.parse(evt.data);
                setIsSimRunning(false);
                setMessages((prev) => {
                  const updated = [...prev];
                  const last = updated[updated.length - 1];
                  if (last?.streaming) {
                    updated[updated.length - 1] = {
                      ...last,
                      content: err.error || '오류가 발생했습니다.',
                      streaming: false,
                      isError: true,
                    };
                  }
                  return updated;
                });
                break;
              }
              case 'done':
                // Already handled in sim_complete
                break;
              default:
                break;
            }
          }
        }
      } catch (error) {
        setIsSimRunning(false);
        if (error.name === 'AbortError') {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last?.streaming) {
              updated[updated.length - 1] = {
                ...last,
                content: last.content + '\n\n(중단됨)',
                streaming: false,
              };
            }
            return updated;
          });
        } else {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last?.streaming) {
              updated[updated.length - 1] = {
                ...last,
                content:
                  'API 서버에 연결할 수 없습니다.\n\n' +
                  '백엔드 서버를 시작해주세요:\n' +
                  'GOOGLE_API_KEY=... dtumos-api',
                streaming: false,
                isError: true,
              };
            }
            return updated;
          });
        }
      } finally {
        setIsStreaming(false);
        abortControllerRef.current = null;
      }
    },
    [onSimulationComplete]
  );

  // Filter out already-selected simulations from dropdown
  const unselectedSims = availableSimulations.filter(
    (sim) => !selectedSimIds.includes(sim.id)
  );

  return (
    <div className="chat-layout">
      {/* Main chat area */}
      <div className={`chat-container ${showPanel ? 'with-panel' : ''}`}>
        <div className="chat-header">
          <h2>Agentic DTUMOS</h2>
          <div className="simulation-selector">
            <div className="selected-tags">
              {selectedSimIds.map((id) => (
                <span key={id} className="sim-tag">
                  {id.split('/').pop()}
                  <button
                    className="tag-remove"
                    onClick={() => handleRemoveSimulation(id)}
                    disabled={isStreaming}
                  >
                    &times;
                  </button>
                </span>
              ))}
            </div>
            <select
              onChange={handleAddSimulation}
              disabled={isStreaming || simulationsLoading}
              defaultValue=""
            >
              <option value="">
                {simulationsLoading
                  ? '로딩 중...'
                  : unselectedSims.length === 0
                  ? selectedSimIds.length > 0
                    ? '전체 선택됨'
                    : '시뮬레이션 없음'
                  : '+ 시뮬레이션 추가'}
              </option>
              {unselectedSims.map((sim) => (
                <option key={sim.id} value={sim.id}>
                  {sim.name} ({sim.scenario})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="chat-messages">
          {messages.map((msg, idx) => {
            // Progress message
            if (msg.role === 'progress') {
              return (
                <div key={idx} className="message progress">
                  <div className="progress-spinner" />
                  <span>{msg.content}</span>
                  {msg.progress != null && msg.total != null && (
                    <div className="progress-bar">
                      <div
                        className="progress-fill"
                        style={{ width: `${(msg.progress / msg.total) * 100}%` }}
                      />
                    </div>
                  )}
                </div>
              );
            }

            // Simulation complete message
            if (msg.role === 'sim-complete') {
              return (
                <div key={idx} className="message sim-complete">
                  {msg.content}
                </div>
              );
            }

            // Standard messages
            return (
              <div
                key={idx}
                className={`message ${msg.role} ${msg.isError ? 'error' : ''} ${
                  msg.streaming ? 'streaming' : ''
                }`}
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
            );
          })}
          <div ref={messagesEndRef} />
        </div>

        <form className="chat-input" onSubmit={handleSubmit}>
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              isSimRunning
                ? '시뮬레이션 실행 중...'
                : '시뮬레이션 실행 또는 결과 분석 질문...'
            }
            disabled={isStreaming}
          />
          {isStreaming ? (
            <button type="button" className="stop-button" onClick={handleStop}>
              중지
            </button>
          ) : (
            <button type="submit" disabled={!input.trim()}>
              전송
            </button>
          )}
        </form>
      </div>

      {/* Context panel (collapsible) */}
      {showPanel && contextData && (
        <ContextPanel
          data={contextData}
          onClose={() => setShowPanel(false)}
        />
      )}

      {/* Panel toggle when hidden */}
      {!showPanel && selectedSimIds.length > 0 && contextData && (
        <button
          className="panel-toggle-btn"
          onClick={() => setShowPanel(true)}
        >
          KPI
        </button>
      )}

      {/* Settings Sidebar (right side) */}
      <ParameterSidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
        onRun={handleSidebarRun}
        isRunning={isStreaming || isSimRunning}
        simulationHistory={simulationHistory}
      />
    </div>
  );
};

export default Chat;
