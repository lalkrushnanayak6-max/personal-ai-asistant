import asyncio
from livekit.agents import llm

@llm.function_tool(description="Test")
async def my_func(query: str):
    return "hi"

class Context(llm.FunctionContext):
    def __init__(self):
        super().__init__()
        # Can we add it dynamically?
        # or do we have to wrap?

ctx = llm.FunctionContext()
print("Can we add it? ", getattr(ctx, "ai_callables", "None"))
