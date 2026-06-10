try:
    from livekit.agents.multimodal import MultimodalAgent
    print("MultimodalAgent is available")
except ImportError:
    print("MultimodalAgent is NOT available")
