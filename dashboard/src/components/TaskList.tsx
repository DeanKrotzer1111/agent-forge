import React, { useEffect, useState } from "react";

interface TaskSummary {
  task_id: string;
  description: string;
  status: string;
  step_count: number;
}

interface Props {
  agentId: string | null;
}

const STATUS_STYLES: Record<string, string> = {
  pending: "bg-gray-700 text-gray-300",
  running: "bg-blue-900/50 text-blue-400",
  complete: "bg-green-900/50 text-green-400",
  failed: "bg-red-900/50 text-red-400",
};

export function TaskList({ agentId }: Props) {
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    fetch("/api/tasks")
      .then((r) => r.json())
      .then((data) => {
        setTasks(data);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, [agentId]);

  if (loading) {
    return (
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-8 text-center text-gray-500">
        Loading tasks...
      </div>
    );
  }

  if (tasks.length === 0) {
    return (
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-8 text-center text-gray-500">
        No tasks yet. Use the API to create a plan first.
      </div>
    );
  }

  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-gray-800">
        <h2 className="text-sm font-semibold text-gray-200">Tasks</h2>
      </div>
      <div className="divide-y divide-gray-800">
        {tasks.map((task) => (
          <div key={task.task_id} className="px-4 py-3 hover:bg-gray-800/50 transition-colors">
            <div className="flex items-start justify-between">
              <div className="flex-1 min-w-0">
                <p className="text-sm text-gray-200 truncate">{task.description}</p>
                <p className="text-xs text-gray-500 mt-1 font-mono">{task.task_id.slice(0, 12)}</p>
              </div>
              <div className="flex items-center gap-2 ml-4">
                <span className="text-xs text-gray-500">{task.step_count} steps</span>
                <span
                  className={`text-xs px-2 py-0.5 rounded-full ${
                    STATUS_STYLES[task.status] || STATUS_STYLES.pending
                  }`}
                >
                  {task.status}
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
