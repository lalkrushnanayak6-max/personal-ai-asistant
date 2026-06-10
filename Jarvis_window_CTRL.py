import os
import subprocess
import logging
import sys
import asyncio
import time
from pathlib import Path
from fuzzywuzzy import process

try:
    from livekit.agents import function_tool
except ImportError:
    def function_tool(func): 
        return func

try:
    import win32gui
    import win32con
except ImportError:
    win32gui = None
    win32con = None

try:
    import pygetwindow as gw
except ImportError:
    gw = None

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

# App command map - Dynamically resolve paths where possible
LOCAL_APP_DATA = os.environ.get('LOCALAPPDATA', '')
PROGRAM_FILES = os.environ.get('ProgramFiles', 'C:\\Program Files')
PROGRAM_FILES_X86 = os.environ.get('ProgramFiles(x86)', 'C:\\Program Files (x86)')

APP_MAPPINGS = {
    "notepad": "notepad",
    "calculator": "calc",
    "chrome": os.path.join(PROGRAM_FILES, "Google\\Chrome\\Application\\chrome.exe"),
    "vlc": os.path.join(PROGRAM_FILES, "VideoLAN\\VLC\\vlc.exe"),
    "command prompt": "cmd",
    "control panel": "control",
    "settings": "ms-settings:",
    "paint": "mspaint",
    "vs code": os.path.join(LOCAL_APP_DATA, "Programs\\Microsoft VS Code\\bin\\code.cmd"),
    "postman": os.path.join(LOCAL_APP_DATA, "Postman\\Postman.exe"),
    "whatsapp": "whatsapp:"
}

# -------------------------
# Global cache and indexing
# -------------------------
_INDEX_CACHE = {
    "items": [],
    "last_scan": 0
}
CACHE_DURATION = 300 # 5 minutes

async def focus_window(title_keyword: str) -> bool:
    if not win32gui:
        logger.warning("⚠ win32gui not available")
        return False

    await asyncio.sleep(0.5)  # Give time for window to appear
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
        await asyncio.sleep(0.5)
    return False

# Internal sync function for background thread
def _scan_index_sync(base_dirs):
    item_index = []
    for base_dir in base_dirs:
        if not os.path.exists(base_dir):
            continue
        try:
            for root, dirs, files in os.walk(base_dir):
                depth = root.count(os.sep) - base_dir.count(os.sep)
                if depth > 2:
                    del dirs[:]
                    continue
                for d in dirs:
                    item_index.append({"name": d, "path": os.path.join(root, d), "type": "folder"})
                for f in files:
                    item_index.append({"name": f, "path": os.path.join(root, f), "type": "file"})
        except Exception as e:
            logger.error(f"Error indexing {base_dir}: {e}")
    return item_index

# Index files/folders with caching without freezing AI loop
async def get_index(base_dirs):
    current_time = time.time()
    if _INDEX_CACHE["items"] and (current_time - _INDEX_CACHE["last_scan"] < CACHE_DURATION):
        logger.info("Using cached folder index.")
        return _INDEX_CACHE["items"]

    logger.info("Scanning drives for index in background (this may take a moment)...")
    item_index = await asyncio.to_thread(_scan_index_sync, base_dirs)

    _INDEX_CACHE["items"] = item_index
    _INDEX_CACHE["last_scan"] = current_time
    logger.info(f"✅ Indexed {len(item_index)} items.")
    return item_index

async def search_item(query, index, item_type):
    filtered = [item for item in index if item["type"] == item_type]
    choices = [item["name"] for item in filtered]
    if not choices:
        return None
    
    # Simple keyword match first
    for item in filtered:
        if query.lower() == item["name"].lower():
            return item

    # Fuzzy match if no exact match
    best_match, score = process.extractOne(query, choices)
    logger.info(f"🔍 Matched '{query}' to '{best_match}' with score {score}")
    if score > 80: # Higher threshold for better accuracy
        for item in filtered:
            if item["name"] == best_match:
                return item
    return None

# App control
@function_tool
async def open(app_title: str) -> str:
    """
    Opens a specified application or system tool.
    Args:
        app_title: The name of the application to open (e.g., 'Notepad', 'Chrome', 'VS Code').
    """
    app_title_clean = app_title.lower().strip()
    app_command = APP_MAPPINGS.get(app_title_clean)
    
    if not app_command:
        # Try finding in PATH if not in mapping
        app_command = app_title_clean

    try:
        logger.info(f"Launching app: {app_title_clean} via {app_command}")
        os.startfile(app_command)
        
        # Try to focus
        focused = await focus_window(app_title_clean)
        if focused:
            return f"{app_title} खुल गया है और focus में है।"
        else:
            return f"{app_title} Launch कर दिया गया है।"
    except Exception as e:
        logger.error(f"App launch error: {e}")
        return f"माफ़ कीजिये, {app_title} को खोलने में समस्या आ रही है: {str(e)}"

@function_tool
async def close(window_title: str) -> str:
    """Closes an open window by its title keyword."""
    if not win32gui:
        return "Window बंद करने के लिए आवश्यक modules missing हैं।"

    found = False
    def enumHandler(hwnd, _):
        nonlocal found
        if win32gui.IsWindowVisible(hwnd):
            if window_title.lower() in win32gui.GetWindowText(hwnd).lower():
                win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
                found = True

    try:
        win32gui.EnumWindows(enumHandler, None)
        if found:
            return f"{window_title} को बंद करने का command भेज दिया गया है।"
        return f"{window_title} नाम की कोई window नहीं मिली।"
    except Exception as e:
        return f"Window बंद करने में error आया: {str(e)}"

# Jarvis command logic
@function_tool
async def folder_file(command: str) -> str:
    """
    Handles file and folder operations like opening, creating, renaming, or deleting.
    Args:
        command: The user's command description (e.g., 'open folder movies', 'delete file test.txt').
    """
    folders_to_index = ["D:/", os.path.join(os.path.expanduser("~"), "Documents")]
    index = await get_index(folders_to_index)
    command_lower = command.lower()

    # Create folder
    if "create folder" in command_lower:
        folder_name = command_lower.split("create folder")[-1].strip()
        path = os.path.join("D:/", folder_name)
        try:
            os.makedirs(path, exist_ok=True)
            return f"✅ D drive में '{folder_name}' folder create हो गया है।"
        except Exception as e:
            return f"❌ Folder create नहीं हो पाया: {e}"

    # Open folder or file
    item_type = "folder" if "folder" in command_lower else "file"
    search_query = command_lower.replace("open", "").replace("folder", "").replace("file", "").strip()
    
    item = await search_item(search_query, index, item_type)
    if item:
        try:
            os.startfile(item["path"])
            await focus_window(item["name"])
            return f"✅ {item_type.capitalize()} '{item['name']}' खोल दिया गया है।"
        except Exception as e:
            return f"❌ {item_type} खोलने में error आया: {e}"

    return f"माफ़ कीजिये, मुझे '{search_query}' नाम का कोई {item_type} नहीं मिला।"
