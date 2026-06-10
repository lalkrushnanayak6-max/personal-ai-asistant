import asyncio
from livekit.agents import llm

@llm.function_tool
async def foo(x: int):
    return x

async def run():
    try:
        res = await foo(10)
        print("FunctionTool is callable:", res)
    except Exception as e:
        print("FunctionTool is NOT callable:", e)

asyncio.run(run())
