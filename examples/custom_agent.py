"""An example of your own agent plugged into Nerve.

Run Nerve with it:

    NERVE_AGENT=examples.custom_agent:agent uv run uvicorn nerve.app:app --reload --port 8000

Anything that is a Pydantic AI agent works: your own instructions, tools, toolsets,
capabilities from pydantic-ai-harness, another model or provider, and so on.
"""

from datetime import datetime

from pydantic_ai import Agent

from nerve.agent import model_from_settings

agent = Agent(
    # Reuse MODEL_NAME / BASE_URL / API_KEY, or pass any other Pydantic AI model here.
    model_from_settings(),
    instructions=(
        "You are a lab assistant. Answer briefly and precisely. "
        "Use your tools when they help, and say when you did."
    ),
)


@agent.tool_plain
def current_time() -> str:
    """Return the current date and time on the server."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")


@agent.tool_plain
def convert_temperature(celsius: float) -> str:
    """Convert a temperature from degrees Celsius to Fahrenheit and Kelvin."""
    return f"{celsius * 9 / 5 + 32:.2f} °F, {celsius + 273.15:.2f} K"
