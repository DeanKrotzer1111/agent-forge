import { useEffect, useRef, useState, useCallback } from "react";

export interface AgentEvent {
  event_type: string;
  agent_id?: string;
  task_id?: string;
  data?: Record<string, unknown>;
  timestamp?: string;
  // Fields present in final_result events
  output?: string;
  state?: string;
  steps_taken?: number;
  tokens?: { input_tokens: number; output_tokens: number };
  latency_ms?: number;
  error?: string;
}

export function useWebSocket(
  url: string | null,
  onEvent: (event: AgentEvent) => void
) {
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!url) {
      setConnected(false);
      return;
    }

    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
    };

    ws.onmessage = (evt) => {
      try {
        const data: AgentEvent = JSON.parse(evt.data);
        onEventRef.current(data);
      } catch {
        // Ignore malformed messages
      }
    };

    ws.onerror = () => {
      setConnected(false);
    };

    ws.onclose = () => {
      setConnected(false);
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [url]);

  const send = useCallback((data: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data));
    }
  }, []);

  return { connected, send };
}
