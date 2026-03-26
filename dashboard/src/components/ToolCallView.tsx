import React from "react";
import type { AgentEvent } from "../hooks/useWebSocket";

interface Props {
  event: AgentEvent;
}

export function ToolCallView({ event }: Props) {
  const data = event.data || {};
  const name = (data.name as string) || "unknown";
  const args = (data.arguments as Record<string, unknown>) || {};
  const output = data.output as string | undefined;
  const error = data.error as string | undefined;
  const latency = data.latency_ms as number | undefined;

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-gray-800">
        <h2 className="text-sm font-semibold text-gray-200">Tool Call Details</h2>
      </div>
      <div className="p-4 space-y-4">
        {/* Tool name */}
        <div>
          <label className="text-xs text-gray-500 uppercase tracking-wide">Tool</label>
          <p className="text-amber-400 font-mono mt-1">{name}</p>
        </div>

        {/* Call ID */}
        {data.tool_call_id && (
          <div>
            <label className="text-xs text-gray-500 uppercase tracking-wide">Call ID</label>
            <p className="text-gray-400 font-mono text-xs mt-1">
              {data.tool_call_id as string}
            </p>
          </div>
        )}

        {/* Arguments */}
        <div>
          <label className="text-xs text-gray-500 uppercase tracking-wide">Arguments</label>
          <pre className="mt-1 bg-gray-800 rounded-lg p-3 text-xs text-gray-300 overflow-x-auto max-h-48 overflow-y-auto">
            {JSON.stringify(args, null, 2)}
          </pre>
        </div>

        {/* Output */}
        {output && (
          <div>
            <label className="text-xs text-gray-500 uppercase tracking-wide">Output</label>
            <pre className="mt-1 bg-gray-800 rounded-lg p-3 text-xs text-green-400 overflow-x-auto max-h-48 overflow-y-auto whitespace-pre-wrap">
              {output}
            </pre>
          </div>
        )}

        {/* Error */}
        {error && (
          <div>
            <label className="text-xs text-gray-500 uppercase tracking-wide">Error</label>
            <pre className="mt-1 bg-red-900/30 border border-red-800 rounded-lg p-3 text-xs text-red-400 overflow-x-auto">
              {error}
            </pre>
          </div>
        )}

        {/* Latency */}
        {latency !== undefined && (
          <div>
            <label className="text-xs text-gray-500 uppercase tracking-wide">Latency</label>
            <p className="text-gray-400 mt-1">{Math.round(latency)}ms</p>
          </div>
        )}

        {/* Timestamp */}
        {event.timestamp && (
          <div>
            <label className="text-xs text-gray-500 uppercase tracking-wide">Timestamp</label>
            <p className="text-gray-500 text-xs mt-1">
              {new Date(event.timestamp).toLocaleString()}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
