import json
from fastapi import FastAPI


from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

model = OpenAIChatModel(
    "ornith-1.5:9b",
    provider=OpenAIProvider(base_url="http://localhost:11434/v1", api_key="x"),
)
app = FastAPI(title="my-app")


agent = Agent(model)

@app.post("/agent")
async def run_agent(input: str):
    agent_response = await agent.run(user_prompt=input, output_type=str)
    
    return agent_response.output