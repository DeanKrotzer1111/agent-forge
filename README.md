# Agent Forge

A production-quality Multi-Tool AI Agent Framework with memory, planning, and observability.

## Architecture

```
                    +------------------+
                    |   Dashboard      |
                    |  (React + TW)    |
                    +--------+---------+
                             |
                     WebSocket / REST
                             |
                    +--------+---------+
                    |   FastAPI Server  |
                    +--------+---------+
                             |
              +--------------+--------------+
              |              |              |
     +--------+------+ +----+----+ +-------+-------+
     |  Agent Loop    | | Planner | | Orchestrator  |
     | think-act-obs  | |         | | multi-agent   |
     +--------+-------+ +---------+ +-------+-------+
              |                              |
     +--------+-------+            +--------+--------+
     |    Executor     |            |   Delegation    |
     | tool validation |            |  sub-agents     |
     +--------+-------+            +-----------------+
              |
     +--------+-------+
     |  Tool Registry  |
     | web_search      |
     | code_executor   |
     | file_io         |
     | api_caller      |
     +--------+-------+
              |
     +--------+-------+
     |    Memory       |
     | short_term      |
     | long_term (SQL) |
     | vector (numpy)  |
     +-----------------+
              |
     +--------+-------+
     | Observability   |
     | tracer          |
     | metrics         |
     | logger          |
     +-----------------+
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+ (for dashboard)
- Docker (optional, for sandboxed execution)
- An Anthropic API key

### Installation

```bash
# Clone and install
cd agent-forge
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# Install dashboard dependencies
cd dashboard && npm install && cd ..
```

### Run the API Server

```bash
make api
# or
uvicorn src.api.main:app --reload --port 8000
```

### Run the Dashboard

```bash
make dashboard
# or
cd dashboard && npm run dev
```

### Run with Docker

```bash
# Set your API key
export ANTHROPIC_API_KEY=sk-ant-...

# Start everything
make docker-up

# View logs
make docker-logs
```

### Run Tests

```bash
make test
# or
pytest tests/ -v
```

## Usage

### Python API

```python
import asyncio
from src.core.agent import Agent
from src.core.types import AgentConfig
from src.tools.registry import ToolRegistry
from src.tools.web_search import WebSearchTool
from src.tools.code_executor import CodeExecutorTool

async def main():
    # Set up tools
    registry = ToolRegistry()
    registry.register(WebSearchTool())
    registry.register(CodeExecutorTool())

    # Create agent
    config = AgentConfig(
        name="my-agent",
        system_prompt="You are a helpful assistant with access to tools.",
        max_steps=10,
    )
    agent = Agent(config=config, tool_registry=registry)

    # Run a task
    result = await agent.run("Search for the latest Python release and summarize it")
    print(result.output)
    print(f"Steps: {result.steps_taken}, Tokens: {result.total_tokens.total}")

asyncio.run(main())
```

### REST API

```bash
# Create an agent
curl -X POST http://localhost:8000/api/agents \
  -H "Content-Type: application/json" \
  -d '{"name": "my-agent", "max_steps": 10}'

# Run a task
curl -X POST http://localhost:8000/api/agents/{agent_id}/run \
  -H "Content-Type: application/json" \
  -d '{"task": "What is the capital of France?"}'

# Get agent status
curl http://localhost:8000/api/agents/{agent_id}/status

# Get execution trace
curl http://localhost:8000/api/traces/{agent_id}

# Get metrics
curl http://localhost:8000/api/traces/{agent_id}/metrics

# Create an execution plan
curl -X POST http://localhost:8000/api/tasks/plan \
  -H "Content-Type: application/json" \
  -d '{"description": "Research quantum computing and write a summary"}'
```

### WebSocket (Real-Time Streaming)

```javascript
const ws = new WebSocket("ws://localhost:8000/ws/agents/{agent_id}");

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log(data.event_type, data.data);
};

// Start a task
ws.send(JSON.stringify({ action: "run", task: "Hello!" }));
```

### Multi-Agent Orchestration

```python
from src.orchestration.multi_agent import MultiAgentOrchestrator

orchestrator = MultiAgentOrchestrator()
orchestrator.add_agent(research_agent)
orchestrator.add_agent(writing_agent)

# Run in parallel
results = await orchestrator.run_parallel({
    research_agent.config.id: "Research topic X",
    writing_agent.config.id: "Research topic Y",
})

# Run sequentially with output passing
results = await orchestrator.run_sequential([
    (research_agent.config.id, "Research topic X"),
    (writing_agent.config.id, "Summarize: {previous_output}"),
])
```

## Project Structure

```
agent-forge/
├── src/
│   ├── core/           # Agent loop, planner, executor, types
│   ├── tools/          # Tool registry and built-in tools
│   ├── memory/         # Short-term, long-term, and vector memory
│   ├── orchestration/  # Multi-agent coordination
│   ├── observability/  # Tracing, metrics, logging
│   ├── api/            # FastAPI server and routes
│   └── sandbox/        # Docker-based code execution
├── dashboard/          # React + Tailwind monitoring dashboard
├── examples/           # Example agent scripts
├── tests/              # Pytest test suite
├── docker-compose.yml  # Full stack deployment
└── Makefile            # Common commands
```

## Built-in Tools

| Tool | Description |
|------|-------------|
| `web_search` | Search the web via DuckDuckGo or SerpAPI |
| `code_executor` | Execute Python code in a sandboxed subprocess |
| `file_read` | Read files from the sandboxed workspace |
| `file_write` | Write files to the sandboxed workspace |
| `api_caller` | Make HTTP requests to external APIs |

### Creating Custom Tools

```python
from src.tools.base import BaseTool

class MyTool(BaseTool):
    @property
    def name(self) -> str:
        return "my_tool"

    @property
    def description(self) -> str:
        return "Does something useful"

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "input": {"type": "string", "description": "The input"}
            },
            "required": ["input"]
        }

    async def execute(self, **kwargs) -> str:
        return f"Processed: {kwargs['input']}"

# Register it
registry.register(MyTool())
```

## Configuration

See `.env.example` for all configuration options.

| Variable | Description | Default |
|----------|-------------|---------|
| `ANTHROPIC_API_KEY` | Anthropic API key | Required |
| `SERPAPI_KEY` | SerpAPI key for web search | Optional |
| `REDIS_URL` | Redis URL for distributed memory | Optional |
| `LOG_LEVEL` | Logging level | `INFO` |
| `SANDBOX_DIR` | Sandbox directory for file I/O | `/tmp/agent-forge-sandbox` |

## License

MIT
