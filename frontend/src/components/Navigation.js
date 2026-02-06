import React from 'react';
import '../css/navigation.css';

/**
 * Navigation tabs for switching between Simulation, Dashboard, and Agent views
 */
const Navigation = ({ activeTab, setActiveTab }) => {
  const tabs = [
    { id: 'agent', label: 'Agent', icon: '*' },
    { id: 'simulation', label: 'Simulation', icon: '>' },
    { id: 'dashboard', label: 'Dashboard', icon: '#' },
  ];

  return (
    <nav className="navigation">
      <div className="nav-brand">DTUMOS</div>
      <div className="nav-tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`nav-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            <span className="nav-icon">{tab.icon}</span>
            <span className="nav-label">{tab.label}</span>
          </button>
        ))}
      </div>
    </nav>
  );
};

export default Navigation;
