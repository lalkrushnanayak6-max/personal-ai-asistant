import sys
import os
import livekit

print(f"Python executable: {sys.executable}")
print(f"Python version: {sys.version}")
print(f"sys.path: {sys.path}")
print(f"livekit file: {livekit.__file__ if hasattr(livekit, '__file__') else 'N/A'}")

try:
    from livekit import agents
    print(f"livekit.agents file: {agents.__file__ if hasattr(agents, '__file__') else 'N/A'}")
except ImportError as e:
    print(f"ImportError: {e}")
