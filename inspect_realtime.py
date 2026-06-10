import inspect
from livekit.plugins.google.beta import realtime

with open("inspect_output.txt", "w") as f:
    f.write(str(inspect.signature(realtime.RealtimeModel.__init__)))
