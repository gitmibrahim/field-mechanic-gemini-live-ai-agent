import React from 'react';

interface ControlPanelProps {
  isConnected: boolean;
  sessionId: string;
  onSaveSession: () => void;
}

const ControlPanel: React.FC<ControlPanelProps> = ({
  isConnected,
  sessionId,
  onSaveSession
}) => {
  return (
    <div className="control-panel">
      <h4>Controls</h4>
      
      <div className="status">
        <span className={`connection ${isConnected ? 'connected' : 'disconnected'}`}>
          {isConnected ? '✅ Connected' : '❌ Disconnected'}
        </span>
      </div>

      <button 
        onClick={onSaveSession}
        className="button save-button"
        disabled={!isConnected}
      >
        💾 Save Session
      </button>

      <div className="session-info">
        <p>Session ID:</p>
        <code>{sessionId}</code>
      </div>

      <p className="help-text">
        Point your camera at engine components and speak naturally.
        The agent will guide you step-by-step.
      </p>
    </div>
  );
};

export default ControlPanel;
