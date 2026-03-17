import { useState, useCallback, useRef, useEffect } from 'react';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

export const useRepairSession = () => {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [conversation, setConversation] = useState<Message[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const apiBaseUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

  const startSession = useCallback(async (modelId: string) => {
    try {
      const response = await fetch(`${apiBaseUrl}/session/start`, {
        method: 'POST',
        body: JSON.stringify({
          model_id: modelId,
          user_id: `user_${Date.now()}`
        })
      });

      const data = await response.json();
      const sid = data.session_id;

      setSessionId(sid);

      // Connect WebSocket
      const wsUrl = `${apiBaseUrl.replace('http', 'ws')}/repair/stream/${sid}`;
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        setIsConnected(true);
        console.log('WebSocket connected');
      };

      ws.onmessage = (event) => {
        const message = JSON.parse(event.data);
        handleServerMessage(message);
      };

      ws.onclose = () => {
        setIsConnected(false);
        console.log('WebSocket disconnected');
      };

      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
      };

      wsRef.current = ws;

      return sid;
    } catch (error) {
      console.error('Error starting session:', error);
      throw error;
    }
  }, []);

  const handleServerMessage = (message: any) => {
    if (message.type === 'agent_response') {
      const timestamp = new Date().toLocaleTimeString();
      setConversation(prev => [...prev, {
        role: 'assistant',
        content: message.content,
        timestamp
      }]);
    } else if (message.type === 'session_ready') {
      console.log('Session ready:', message.session_id);
    } else if (message.type === 'agent_paused') {
      console.log('Agent paused');
    }
  };

  const sendMessage = useCallback((message: any) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));

      // Add user message to conversation if it's a transcript
      if (message.type === 'transcript') {
        const timestamp = new Date().toLocaleTimeString();
        setConversation(prev => [...prev, {
          role: 'user',
          content: message.transcript,
          timestamp
        }]);
      }
    }
  }, []);

  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  return {
    sessionId,
    startSession,
    sendMessage,
    conversation,
    isConnected
  };
};
