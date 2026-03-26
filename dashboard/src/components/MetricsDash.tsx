import React, { useMemo } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line,
} from "recharts";
import type { AgentEvent } from "../hooks/useWebSocket";

interface Props {
  events: AgentEvent[];
}

const COLORS = ["#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#ec4899"];

export function MetricsDash({ events }: Props) {
  const metrics = useMemo(() => {
    let inputTokens = 0;
    let outputTokens = 0;
    const toolCounts: Record<string, number> = {};
    const latencies: { step: number; ms: number }[] = [];
    let stepIdx = 0;

    for (const evt of events) {
      const data = evt.data || {};
      if (evt.event_type === "message") {
        const tokens = data.tokens as Record<string, number> | undefined;
        if (tokens) {
          inputTokens += tokens.input_tokens || 0;
          outputTokens += tokens.output_tokens || 0;
        }
        if (data.latency_ms) {
          latencies.push({ step: ++stepIdx, ms: Math.round(data.latency_ms as number) });
        }
      }
      if (evt.event_type === "tool_call") {
        const name = data.name as string;
        toolCounts[name] = (toolCounts[name] || 0) + 1;
      }
    }

    const toolData = Object.entries(toolCounts).map(([name, count]) => ({
      name,
      count,
    }));

    const totalTokens = inputTokens + outputTokens;
    const estimatedCost = (inputTokens / 1_000_000) * 3 + (outputTokens / 1_000_000) * 15;

    return {
      inputTokens,
      outputTokens,
      totalTokens,
      estimatedCost: estimatedCost.toFixed(4),
      toolData,
      latencies,
      tokenData: [
        { name: "Input", value: inputTokens },
        { name: "Output", value: outputTokens },
      ],
    };
  }, [events]);

  return (
    <div className="space-y-6">
      {/* Summary cards */}
      <div className="grid grid-cols-4 gap-4">
        {[
          { label: "Total Tokens", value: metrics.totalTokens.toLocaleString() },
          { label: "Input Tokens", value: metrics.inputTokens.toLocaleString() },
          { label: "Output Tokens", value: metrics.outputTokens.toLocaleString() },
          { label: "Est. Cost", value: `$${metrics.estimatedCost}` },
        ].map((card) => (
          <div
            key={card.label}
            className="bg-gray-900 border border-gray-800 rounded-xl p-4"
          >
            <p className="text-xs text-gray-500 uppercase tracking-wide">{card.label}</p>
            <p className="text-2xl font-semibold text-white mt-1">{card.value}</p>
          </div>
        ))}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-2 gap-6">
        {/* Token distribution */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">Token Distribution</h3>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie
                data={metrics.tokenData}
                cx="50%"
                cy="50%"
                innerRadius={50}
                outerRadius={80}
                dataKey="value"
                label={({ name, percent }) =>
                  `${name}: ${(percent * 100).toFixed(0)}%`
                }
              >
                {metrics.tokenData.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* Tool call counts */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">Tool Calls</h3>
          {metrics.toolData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={metrics.toolData}>
                <XAxis dataKey="name" tick={{ fill: "#9ca3af", fontSize: 12 }} />
                <YAxis tick={{ fill: "#9ca3af", fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-gray-500 text-sm text-center py-8">No tool calls yet</p>
          )}
        </div>
      </div>

      {/* Latency chart */}
      {metrics.latencies.length > 0 && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-gray-300 mb-4">LLM Call Latency (ms)</h3>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={metrics.latencies}>
              <XAxis dataKey="step" tick={{ fill: "#9ca3af", fontSize: 12 }} />
              <YAxis tick={{ fill: "#9ca3af", fontSize: 12 }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="ms"
                stroke="#10b981"
                strokeWidth={2}
                dot={{ fill: "#10b981" }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
