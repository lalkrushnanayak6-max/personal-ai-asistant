import os
import subprocess
import sys
import logging
import asyncio
import time
from fuzzywuzzy import process
from livekit.agents import function_tool

try:
    import pygetwindow as gw
except ImportError:
    gw = None

try:
    import win32gui
    import win32con
except ImportError:
    win32gui = None
    win32con = None

try:
    from pynput.keyboard import Key, Controller as KeyboardController
    keyboard = KeyboardController()
except ImportError:
    keyboard = None

# Setup encoding and logger
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# -------------------------
# Global cache and indexing
# -------------------------
_FILE_INDEX_CACHE = {
    "files": [],
    "last_scan": 0
}
CACHE_DURATION = 300 # 5 minutes

async def focus_window(title_keyword: str) -> bool:
    if not win32gui:
        logger.warning("⚠ win32gui not available")
        return False

    await asyncio.sleep(2)  # Give time for window to appear
    title_keyword = title_keyword.lower().strip()

    def find_window(hwnd, windows):
        if win32gui.IsWindowVisible(hwnd):
            text = win32gui.GetWindowText(hwnd).lower()
            if title_keyword in text:
                windows.append(hwnd)

    for _ in range(5): # More retries
        windows = []
        win32gui.EnumWindows(find_window, windows)
        
        if windows:
            hwnd = windows[0] # Take the first match
            try:
                # 1. Restore if minimized
                if win32gui.IsIconic(hwnd):
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                else:
                    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

                # 2. Force focus using ALT key bypass
                if keyboard:
                    keyboard.press(Key.alt)
                    win32gui.SetForegroundWindow(hwnd)
                    keyboard.release(Key.alt)
                else:
                    win32gui.SetForegroundWindow(hwnd)
                
                logger.info(f"✅ Focused window: {win32gui.GetWindowText(hwnd)}")
                return True
            except Exception as e:
                logger.debug(f"Focus error: {e}")
        await asyncio.sleep(1)
    return False

def _scan_files_sync(base_dirs):
    file_index = []
    for base_dir in base_dirs:
        if not os.path.exists(base_dir):
            continue
        try:
            for root, _, files in os.walk(base_dir):
                depth = root.count(os.sep) - base_dir.count(os.sep)
                if depth > 2:
                    continue
                for f in files:
                    file_index.append({
                        "name": f,
                        "path": os.path.join(root, f),
                        "type": "file"
                    })
        except Exception as e:
            logger.error(f"Error indexing {base_dir}: {e}")
    return file_index

async def get_file_index(base_dirs):
    current_time = time.time()
    if _FILE_INDEX_CACHE["files"] and (current_time - _FILE_INDEX_CACHE["last_scan"] < CACHE_DURATION):
        logger.info("Using cached file index.")
        return _FILE_INDEX_CACHE["files"]

    logger.info("Scanning for files in background (this may take a moment)...")
    file_index = await asyncio.to_thread(_scan_files_sync, base_dirs)

    _FILE_INDEX_CACHE["files"] = file_index
    _FILE_INDEX_CACHE["last_scan"] = current_time
    logger.info(f"✅ Indexed {len(file_index)} files.")
    return file_index

@function_tool
async def Play_file(name: str) -> str:
    """
    Finds and opens a file by its name (e.g., MP4, MP3, PDF, images).
    Args:
        name: The name or partial name of the file to open.
    """
    folders_to_index = ["D:/", os.path.join(os.path.expanduser("~"), "Documents"), os.path.join(os.path.expanduser("~"), "Downloads")]
    index = await get_file_index(folders_to_index)
    query = name.strip().lower()

    if not index:
        return "माफ़ कीजिये, मेरे पास अभी कोई indexed files नहीं हैं।"

    # Try exact match first for performance
    item = next((i for i in index if query == i["name"].lower()), None)

    if not item:
        # Fuzzy match
        choices = [i["name"] for i in index]
        best_match, score = process.extractOne(query, choices)
        logger.info(f"🔍 Matched '{query}' to '{best_match}' (Score: {score})")
        if score > 80:
            item = next((i for i in index if i["name"] == best_match), None)

    if item:
        try:
            logger.info(f"📂 File खोल रहे हैं: {item['path']}")
            os.startfile(item["path"])
            await focus_window(item["name"])
            return f"✅ File '{item['name']}' खोल दी गई है।"
        except Exception as e:
            logger.error(f"❌ File open error: {e}")
            return f"❌ File खोलने में समस्या आई: {str(e)}"
    
    return f"माफ़ कीजिये, मुझे '{name}' नाम की कोई file नहीं मिली।"
