import os
import asyncio
import requests
import logging
import subprocess
import webbrowser
from pathlib import Path
from dotenv import load_dotenv
from livekit.agents import function_tool
from datetime import datetime

# Always load .env from the project folder, regardless of working directory
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@function_tool
async def google_search(query: str) -> str:
    """
    ALWAYS call this tool when the user asks you to search, look up, or find information online on Google.
    Do NOT answer from your own knowledge — always call this tool first.
    """
    logger.info(f"Query प्राप्त हुई।: {query}")

    api_key = os.getenv("GOOGLE_SEARCH_API_KEY")
    search_engine_id = os.getenv("SEARCH_ENGINE_ID")

    if not api_key or not search_engine_id:
        logger.error("API key या Search Engine ID missing है।")
        return "Environment variables में API key या Search Engine ID missing है।"

    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": api_key,
        "cx": search_engine_id,
        "q": query,
        "num": 3
    }

    logger.info("Google Custom Search API को request भेजी जा रही है...")
    response = await asyncio.to_thread(requests.get, url, params=params)

    if response.status_code != 200:
        logger.error(f"Google API में error आया: {response.status_code} - {response.text}")
        return f"Google Search API में error आया: {response.status_code} - {response.text}"

    data = response.json()
    results = data.get("items", [])

    if not results:
        logger.info("कोई results नहीं मिले।")
        return "कोई results नहीं मिले।"

    formatted = ""
    logger.info("Search results:")
    for i, item in enumerate(results, start=1):
        title = item.get("title", "No title")
        link = item.get("link", "No link")
        snippet = item.get("snippet", "")
        formatted += f"{i}. {title}\n{link}\n{snippet}\n\n"
        logger.info(f"{i}. {title}\n{link}\n{snippet}\n")

    return formatted.strip()

@function_tool
async def search_youtube(query: str) -> str:
    """
    Call this tool when the user specifically wants to search for something on YouTube.
    This will open the YouTube search results page in Chrome.
    """
    logger.info(f"YouTube search request: {query}")
    try:
        search_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        # Force chrome if possible, otherwise use default
        webbrowser.open(search_url)
        return f"✅ YouTube पर '{query}' search किया जा रहा है।"
    except Exception as e:
        logger.error(f"YouTube search error: {e}")
        return f"❌ YouTube search खोलने में समस्या आई: {str(e)}"

@function_tool
async def get_current_datetime() -> str:
    """
    ALWAYS call this tool when the user asks about current time, date, or day.
    """
    from zoneinfo import ZoneInfo
    ist = ZoneInfo("Asia/Kolkata")
    now = datetime.now(ist)
    return now.strftime("Current date & time (IST): %A, %d %B %Y | %I:%M %p")

