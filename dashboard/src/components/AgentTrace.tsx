import React from "react";
import type { AgentEvent } from "../hooks/useWebSocket";

interface Props {
  events: AgentEvent[];
  onSelectToolCall: (event: AgentEvent) => void;
}

const EVENT_COLORS: Record<string, string> = {
  state_change: "border-blue-500 bg-blue-500/10",
  message: "border-purple-500 bg-purple-500/10",
  tool_call: "border-amber-500 bg-amber-500/10",
  tool_result: "border-green-500 bg-green-500/10",
  error: "border-red-500 bg-red-500/10",
  complete: "border-emerald-500 bg-emerald-500/10",
  final_result: "border-emerald-500 bg-emerald-500/10",
};

const EVENT_LABELS: Record<string, string> = {
  state_change: "State",
  message: "Think",
  tool_call: "Tool Call",
  tool_result: "Tool Result",
  error: "Error",
  complete: "Complete",
  final_result: "Final Result",
};

export function AgentTrace({ events, onSelectToolCall }: Props) {
  if (events.length === 0) {
    return (
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-8 text-center text-gray-500">
        No events yet. Run a task to see the execution trace.
      </div>
    );
  }

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-gray-800 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-gray-200">Execution Trace</h2>
        <span className="text-xs text-gray-500">{events.length} events</span>
      </div>
      <div className="max-h-[600px] overflow-y-auto">
        {events.map((event, i) => {
          const colorClass = EVENT_COLORS[event.event_type] || "border-gray-600 bg-gray-800/50";
          const label = EVENT_LABELS[event.event_type] || event.event_type;
          const isToolCall = event.event_type === "tool_call";
          const data = event.data || {};

          return (
            <div
              key={i}
              className={`border-l-2 mx-4 my-2 pl-4 py-2 rounded-r-lg ${colorClass} ${
                isToolCall ? "cursor-pointer hover:bg-amber-500/20" : ""
              }`}
              onClick={() => isToolCall && onSelectToolCall(event)}
            >
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-medium text-gray-300">{label}</span>
                {event.timestamp && (
                  <span className="text-xs text-gray-600">
                    {new Date(event.timestamp).toLocaleTimeString()}
                  </span>
                )}
              </div>
              <div className="text-sm text-gray-400">
                {event.event_type === "message" && (
                  <p className="line-clamp-3">{(data.text as string) || ""}</p>
                )}
                {event.event_type === "tool_call" && (
                  <p>
                    <span className="text-amber-400 font-mono text-xs">
                      {data.name as string}
                    </span>
                    ({Object.keys((data.arguments as Record<string, unknown>) || {}).join(", ")})
                  </p>
                )}
                {event.event_type === "tool_result" && (
                  <p>
                    <span className="font-mono text-xs text-green-400">
                      {data.name as string}
                    </span>{" "}
                    {data.error
                      ? `Error: ${data.error}`
                      : `${((data.output as string) || "").slice(0, 100)}...`}
                    <span className="text-xs text-gray-600 ml-2">
                      {data.latency_ms ? `${Math.round(data.latency_ms as number)}ms` : ""}
                    </span>
                  </p>
                )}
                {event.event_type === "state_change" && (
                  <p>
                    {data.old as string} &rarr;{" "}
                    <span className="text-blue-400">{data.new as string}</span>
                  </p>
                )}
                {event.event_type === "complete" && (
                  <p>
                    {(data.steps as number)} steps |{" "}
                    {((data.tokens as Record<string, number>)?.input_tokens || 0) +
                      ((data.tokens as Record<string, number>)?.output_tokens || 0)}{" "}
                    tokens |{" "}
                    {Math.round((data.latency_ms as number) || 0)}ms
                  </p>
                )}
                {event.event_type === "final_result" && (
                  <p className="line-clamp-3">{event.output || ""}</p>
                )}
                {event.event_type === "error" && (
                  <p className="text-red-400">{(data.error as string) || event.error || ""}</p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
