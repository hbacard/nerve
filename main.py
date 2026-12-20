import os

from fastapi import FastAPI
from starlette.requests import Request
from starlette.responses import Response

from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.ui.vercel_ai import VercelAIAdapter

# 1. The model: any OpenAI-compatible server (Ollama, vLLM, LiteLLM proxy).
model = OpenAIChatModel(
    os.getenv("MODEL_NAME", "llama3.2"),
    provider=OpenAIProvider(
        base_url=os.getenv("BASE_URL", "http://localhost:11434/v1"),  # Ollama default
        api_key=os.getenv("API_KEY", "not-needed"),
    ),
)

# 2. The agent: your harness lives here (instructions, tools, ...).
agent = Agent(model, instructions="You are a helpful assistant.")

# 3. The web app.
app = FastAPI(title="Nerve")


@app.get("/health")
async def health() -> dict[str, str]:
    # Used by Docker to check that the backend is up.
    return {"status": "ok"}


@app.post("/chat")
async def chat(request: Request) -> Response:
    # Reads the messages the UI sent, runs the agent,
    # and streams the answer back in the Vercel AI format.
    response = await VercelAIAdapter.dispatch_request(request, agent=agent, sdk_version=6)
    # "no-transform" tells the Next.js proxy not to gzip this response.
    # Gzip waits to collect the whole answer before sending it,
    # so without this the text appears all at once instead of word by word.
    response.headers["Cache-Control"] = "no-cache, no-transform"
    return response