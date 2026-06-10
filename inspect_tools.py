from agent import Assistant
from livekit.agents import llm
import inspect

a = Assistant()
for tool in a._tools:
    print(f"Tool: {tool.metadata.name}, Description: {tool.metadata.description}")
