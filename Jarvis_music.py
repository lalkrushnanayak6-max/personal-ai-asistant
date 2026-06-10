import os
import logging
import asyncio
import webbrowser
import requests
import re
from pathlib import Path
from dotenv import load_dotenv
from livekit.agents import function_tool

# Always load .env from the project folder, regardless of working directory
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

logger = logging.getLogger(__name__)

@function_tool
async def play_music(song_name: str) -> str:
    """
    Call this tool when the user wants to play a specific song, artist, or music.
    This will find a direct YouTube link and start playing it with auto-play enabled.
    """
    logger.info(f"Direct Music playback request: {song_name}")
    
    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("SEARCH_ENGINE_ID")
    
    # Method 1: Try to find a direct link using Google Search API (Reliable)
    if api_key and search_engine_id:
        try:
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                "key": api_key,
                "cx": search_engine_id,
                "q": f"site:youtube.com {song_name} official audio",
                "num": 1
            }
            response = await asyncio.to_thread(requests.get, url, params=params)
            
            if response.status_code == 200:
                data = response.json()
                items = data.get("items", [])
                if items:
                    direct_link = items[0].get("link")
                    if "youtube.com/watch?v=" in direct_link:
                        direct_link += "&autoplay=1"
                    
                    logger.info(f"Found via API: {direct_link}")
                    webbrowser.open(direct_link)
                    return f"✅ '{song_name}' play किया जा रहा है! एन्जॉय करें।"
        except Exception as e:
            logger.error(f"API Search failed: {e}")

    # Method 2: Scrape the first video ID from YouTube Directly (Robust Fallback)
    try:
        logger.info("Scraping YouTube for first video ID...")
        search_query = song_name.replace(' ', '+')
        search_url = f"https://www.youtube.com/results?search_query={search_query}"
        
        # Get the page content
        response = await asyncio.to_thread(requests.get, search_url)
        html = response.text
        
        # Find all video IDs using regex: watch?v=XXXXXXXXXXX
        video_ids = re.findall(r"watch\?v=([a-zA-Z0-9_-]{11})", html)
        
        if video_ids:
            # Open the very first video ID found
            final_url = f"https://www.youtube.com/watch?v={video_ids[0]}&autoplay=1"
            logger.info(f"Direct ID launch: {final_url}")
            webbrowser.open(final_url)
            return f"✅ '{song_name}' डायरेक्ट प्ले किया जा रहा है!"
        else:
            # Final fallback to standard search result if extraction fails
            webbrowser.open(search_url)
            return f"✅ YouTube पर '{song_name}' search किया गया है।"
            
    except Exception as e:
        logger.error(f"Playback error: {e}")
        return f"❌ म्यूजिक प्ले करने में असमर्थ: {str(e)}"
