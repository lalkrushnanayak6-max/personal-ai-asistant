# Fix for Windows asyncio loop with aiohttp in Python 3.8+
import sys
import asyncio
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from pathlib import Path
from dotenv import load_dotenv

# Always load .env from the project folder, regardless of working directory
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

import os
from livekit import agents, rtc
import asyncio
import json
from livekit.agents import AgentSession, Agent, RoomInputOptions, llm
from livekit.agents.voice import events

from livekit.plugins import (
    google,
    noise_cancellation,
    silero,
)
from Jarvis_prompts import behavior_prompts, Reply_prompts
from Jarvis_google_search import google_search, get_current_datetime, search_youtube
from Jarvis_get_weather import get_weather
from Jarvis_window_CTRL import open as open_app, close, folder_file
from Jarvis_file_opner import Play_file
from keyboard_mouse_CTRL import (
    move_cursor_tool, mouse_click_tool, scroll_cursor_tool, 
    type_text_tool, press_key_tool, swipe_gesture_tool, 
    press_hotkey_tool, control_volume_tool
)
from Jarvis_whatsapp import send_whatsapp_message, whatsapp_audio_call, whatsapp_video_call
from Jarvis_music import play_music


# No-op to remove duplicated llm import

class Assistant(Agent):
    def __init__(self) -> None:
        Agent.__init__(
            self,
            instructions=behavior_prompts,
            tools=[
                whatsapp_video_call,
                whatsapp_audio_call,
                send_whatsapp_message,
                google_search,
                get_current_datetime,
                get_weather,
                open_app,
                close,
                folder_file,
                Play_file,
                move_cursor_tool,
                mouse_click_tool,
                scroll_cursor_tool,
                type_text_tool,
                press_key_tool,
                press_hotkey_tool,
                control_volume_tool,
                swipe_gesture_tool,
                play_music,
                search_youtube,
            ]
        )


async def entrypoint(ctx: agents.JobContext):
    print(f"DEBUG: Entrypoint started for room {ctx.room.name}")
    # Attempt to connect to LiveKit. If the network cannot reach the LiveKit cloud, we provide a clear error.
    try:
        await ctx.connect()  # ✅ Must connect to room FIRST
    except Exception as conn_err:
        print(f"❌ Failed to connect to LiveKit server at {os.getenv('LIVEKIT_URL')}: {conn_err}")
        print("Please verify your internet connection, DNS settings, and that outbound port 443 is allowed.")
        # Exit the process with a non‑zero status so the worker shuts down cleanly.
        import sys
        sys.exit(1)

    # --- Integration for Web UI Text Chat ---
    # Register this EARLY to ensure we catch all packets
    @ctx.room.on("data_received")
    def on_data_received(data: rtc.DataPacket):
        participant_id = data.participant.identity if data.participant else "server"
        print(f"DEBUG: DataPacket received from {participant_id} on topic '{data.topic}'")
        
        try:
            payload_str = data.data.decode("utf-8")
            payload = json.loads(payload_str)
            print(f"DEBUG: Payload: {payload}")
            
            # Accept 'chat' type OR any JSON that has a 'text' field
            if (payload.get("type") == "chat" or "text" in payload):
                user_text = payload.get("text")
                if user_text:
                    print(f"DEBUG: Processing text query: {user_text}")
                    
                    async def process_text():
                        try:
                            if 'session' in locals() and session is not None:
                                print(f"DEBUG: Requesting generate_reply with user_input: {user_text}")
                                # Use user_input parameter directly to trigger generation for this text
                                await session.generate_reply(user_input=user_text)
                            else:
                                print("DEBUG: Session not fully initialized yet, retrying in 1s...")
                                await asyncio.sleep(1)
                                if 'session' in locals() and session is not None:
                                    await session.generate_reply(user_input=user_text)
                        except Exception as e:
                            print(f"ERROR in process_text: {e}")
                    
                    asyncio.create_task(process_text())
        except Exception as e:
            if data.topic not in ["lk.transcription", "lk.agent.session"]:
                print(f"DEBUG: Non-JSON or error parsing data: {e}")
            pass

    session = AgentSession(
        llm=google.beta.realtime.RealtimeModel(
            voice="Charon"
        )
    )
    
    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            noise_cancellation=None, 
            video_enabled=False 
        ),
    )

    # Listen for conversation items and send model responses to UI
    @session.on("conversation_item_added")
    def on_item_added(event: events.ConversationItemAddedEvent):
        if isinstance(event.item, llm.ChatMessage):
            msg = event.item
            if msg.role == "assistant" or msg.role == "model":
                text = msg.text_content
                if text:
                    print(f"DEBUG: Agent response added: {text[:50]}...")
                    asyncio.create_task(ctx.room.local_participant.publish_data(
                        json.dumps({"type": "chat", "text": text}).encode("utf-8")
                    ))

    # Log tool execution
    @session.on("function_tools_executed")
    def on_tools_executed(event: events.FunctionToolsExecutedEvent):
        for call, output in event.zipped():
            print(f"DEBUG: Tool Executed: {call.name}({call.arguments}) -> {output.output if output else 'None'}")

    # Fallback for errors
    @session.on("error")
    def on_session_error(event: events.ErrorEvent):
        print(f"ERROR in AgentSession: {event.error}")
    # ----------------------------------------


    # ----------------------------------------

    # Wait for the user to fully join
    participant = await ctx.wait_for_participant()
    print(f"User {participant.identity} joined. Ready to converse.")

    # Optimized: Small warmup delay to ensure session is stable
    await asyncio.sleep(1.0)
    
    # Proactive Greeting (Running in background task to prevent blocking)
    async def initial_greeting():
        try:
            print("Sending proactive greeting...")
            await session.generate_reply(
                user_input="Introduce yourself as Jarvis and welcome lalkrushna nayak sir."
            )
        except Exception as e:
            print(f"⚠️ Proactive greeting failed: {e}")

    asyncio.create_task(initial_greeting())

    # Keep the entrypoint running
    try:
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        pass


if __name__ == "__main__":
    import sys
    import logging
    import asyncio
    from aiohttp import web
    
    url = os.getenv("LIVEKIT_URL")
    if not url:
        print("❌ Error: LIVEKIT_URL is not set. Please check your .env file.")
        exit(1)

    # Suppress the annoying 'ignoring byte stream' logs
    class IgnoreSessionStreamFilter(logging.Filter):
        def filter(self, record):
            if "ignoring byte stream" in record.getMessage() and "lk.agent.session" in record.getMessage():
                return False
            return True
    
    logging.getLogger().addFilter(IgnoreSessionStreamFilter())
    for handler in logging.root.handlers:
        handler.addFilter(IgnoreSessionStreamFilter())

    # Option 1: Run explicitly as an aiohttp Web Server (e.g. for Render, Heroku or custom webhooks)
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        async def run_web_server():
            print("🚀 Starting LiveKit Agent within a Web Server...")
            worker_opts = agents.WorkerOptions(
                entrypoint_fnc=entrypoint,
                ws_url=url,
                api_key=os.getenv("LIVEKIT_API_KEY"),
                api_secret=os.getenv("LIVEKIT_API_SECRET"),
                agent_name="jarvis",
            )
            worker = agents.Worker(options=worker_opts)
            await worker.start()

            app = web.Application()
            
            async def health_check(request):
                return web.Response(text="LiveKit Agent Web Server is running!")
                
            app.router.add_get("/", health_check)

            runner = web.AppRunner(app)
            await runner.setup()
            
            port = int(os.environ.get("PORT", 8080))
            site = web.TCPSite(runner, "0.0.0.0", port)
            await site.start()
            print(f"✅ Web server successfully started on port {port}")

            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                pass
            finally:
                await worker.shutdown()

        try:
            asyncio.run(run_web_server())
        except KeyboardInterrupt:
            print("Shutting down web server...")

    # Option 2: Default LiveKit CLI (run `start` or `dev`) - Port configured for web hosts
    else:
        if len(sys.argv) == 1:
            sys.argv.append("dev")

        agents.cli.run_app(
            agents.WorkerOptions(
                entrypoint_fnc=entrypoint,
                ws_url=url,
                api_key=os.getenv("LIVEKIT_API_KEY"),
                api_secret=os.getenv("LIVEKIT_API_SECRET"),
                agent_name="jarvis",
                # Fixes "App port not found" on Render/Heroku/Railway default deployment
                host="0.0.0.0",
                port=int(os.getenv("PORT", "0")),
            )
        )
