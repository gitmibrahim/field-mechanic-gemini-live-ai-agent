import React from 'react';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

interface TranscriptDisplayProps {
  messages: Message[];
  modelId: string;
}

const TranscriptDisplay: React.FC<TranscriptDisplayProps> = ({
  messages,
  modelId
}) => {
  const containerRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [messages]);

  return (
    <div className="transcript-container">
      <h3>Repair Guide: {modelId}</h3>
      <div className="messages" ref={containerRef}>
        {messages.map((msg, idx) => (
          <div key={idx} className={`message ${msg.role}`}>
            <div className="message-header">
              {msg.role === 'assistant' ? '🤖 Agent' : '👤 You'}
              <span className="timestamp">{msg.timestamp}</span>
            </div>
            <p className="message-content">{msg.content}</p>
          </div>
        ))}
      </div>
    </div>
  );
};

export default TranscriptDisplay;
