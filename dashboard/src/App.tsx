import React, { useState, useEffect, useCallback } from "react";
import { AgentTrace } from "./components/AgentTrace";
import { ToolCallView } from "./components/ToolCallView";
import { MetricsDash } from "./components/MetricsDash";
import { TaskList } from "./components/TaskList";
import { useWebSocket, AgentEvent } from "./hooks/useWebSocket";

interface Agent {
  id: string;
  name: string;
  model: string;
  state: string;
}

const API_BASE = "/api";

export default function App() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null);
  const [taskInput, setTaskInput] = useState("");
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [selectedToolCall, setSelectedToolCall] = useState<AgentEvent | null>(null);
  const [tab, setTab] = useState<"trace" | "metrics" | "tasks">("trace");

  const handleEvent = useCallback((event: AgentEvent) => {
    setEvents((prev) => [...prev, event]);
  }, []);

  const { connected, send } = useWebSocket(
    selectedAgent ? `ws://localhost:8000/ws/agents/${selectedAgent}` : null,
    handleEvent
  );

  // Fetch agents
  useEffect(() => {
    fetch(`${API_BASE}/agents`)
      .then((r) => r.json())
      .then(setAgents)
      .catch(() => {});
  }, []);

  const createAgent = async () => {
    const resp = await fetch(`${API_BASE}/agents`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: "dashboard-agent" }),
    });
    const agent = await resp.json();
    setAgents((prev) => [...prev, agent]);
    setSelectedAgent(agent.id);
  };

  const runTask = () => {
    if (!taskInput.trim() || !selectedAgent) return;
    setEvents([]);
    send({ action: "run", task: taskInput });
  };

  return (
    <div className="min-h-screen bg-gray-950">
      {/* Header */}
      <header className="border-b border-gray-800 bg-gray-900/50 backdrop-blur">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center font-bold text-sm">
              AF
            </div>
            <h1 className="text-xl font-semibold text-white">Agent Forge</h1>
          </div>
          <div className="flex items-center gap-4">
            <span
              className={`text-xs px-2 py-1 rounded-full ${
                connected
                  ? "bg-green-900/50 text-green-400"
                  : "bg-red-900/50 text-red-400"
              }`}
            >
              {connected ? "Connected" : "Disconnected"}
            </span>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-6 py-6">
        {/* Agent selector + task input */}
        <div className="flex gap-4 mb-6">
          <select
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 min-w-[200px]"
            value={selectedAgent || ""}
            onChange={(e) => setSelectedAgent(e.target.value || null)}
          >
            <option value="">Select an agent...</option>
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} ({a.id.slice(0, 8)})
              </option>
            ))}
          </select>
          <button
            onClick={createAgent}
            className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors"
          >
            New Agent
          </button>
          <input
            type="text"
            placeholder="Enter a task..."
            className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-sm text-gray-200 placeholder-gray-500"
            value={taskInput}
            onChange={(e) => setTaskInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && runTask()}
          />
          <button
            onClick={runTask}
            disabled={!selectedAgent || !taskInput.trim()}
            className="bg-green-600 hover:bg-green-700 disabled:bg-gray-700 disabled:text-gray-500 text-white px-6 py-2 rounded-lg text-sm font-medium transition-colors"
          >
            Run
          </button>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 mb-6 border-b border-gray-800">
          {(["trace", "metrics", "tasks"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
                tab === t
                  ? "border-blue-500 text-blue-400"
                  : "border-transparent text-gray-500 hover:text-gray-300"
              }`}
            >
              {t.charAt(0).toUpperCase() + t.slice(1)}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="grid grid-cols-3 gap-6">
          <div className="col-span-2">
            {tab === "trace" && (
              <AgentTrace
                events={events}
                onSelectToolCall={setSelectedToolCall}
              />
            )}
            {tab === "metrics" && <MetricsDash events={events} />}
            {tab === "tasks" && <TaskList agentId={selectedAgent} />}
          </div>
          <div>
            {selectedToolCall && <ToolCallView event={selectedToolCall} />}
            {!selectedToolCall && (
              <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 text-center text-gray-500 text-sm">
                Select a tool call to view details
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
