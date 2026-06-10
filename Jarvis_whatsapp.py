import asyncio
import logging
import subprocess
import pyautogui
import os
from pathlib import Path
from dotenv import load_dotenv
from livekit.agents import function_tool
from keyboard_mouse_CTRL import controller

logger = logging.getLogger(__name__)

async def _click_whatsapp_call_button(button_type="video"):
    """Scans the WhatsApp window for green pixels to find the call buttons."""
    try:
        import pygetwindow as gw
        windows = gw.getWindowsWithTitle("WhatsApp")
        if not windows:
            return
            
        win = windows[0]
        win.activate()
        await asyncio.sleep(1)
        
        # Define search area (Top-right corner of the window)
        search_x_start = win.left + int(win.width * 0.70)
        search_x_end = win.right
        search_y_start = win.top
        search_y_end = win.top + 150
        
        # WhatsApp Green Color (Approx RGB)
        target_color = (37, 211, 102) # Standard WhatsApp Green
        found = False
        
        logger.info(f"Scanning area for {button_type}...")
        
        # Quickly scan for the green button
        # Video is typically further right than Audio
        step = 10 # Scan every 10 pixels for speed
        for x in range(search_x_end, search_x_start, -step if button_type == "video" else step):
            for y in range(search_y_start, search_y_end, step):
                if pyautogui.pixelMatchesColor(x, y, target_color, tolerance=30):
                    logger.info(f"Found call button at {x}, {y}")
                    pyautogui.click(x, y)
                    await asyncio.sleep(0.5)
                    pyautogui.click(x, y) # Double click to ensure activation
                    found = True
                    break
            if found: break
            
        if not found:
            logger.warning("Could not visually locate green buttons, trying relative fallback.")
            pyautogui.click(win.left + win.width - 120, win.top + 45)
            
    except Exception as e:
        logger.error(f"Visual click error: {e}")

async def _navigate_to_whatsapp_contact(contact: str) -> bool:
    """Helper to open WhatsApp and navigate to a contact's chat."""
    try:
        # 1. Open WhatsApp (Using protocol URI)
        logger.info(f"Opening WhatsApp to find {contact}...")
        import os as _os
        _os.startfile("whatsapp:")
        await asyncio.sleep(4) # Wait for app to load/focus

        # 2. Focus Search Bar (Ctrl+F)
        logger.info("Searching for contact...")
        controller.activate("my_secret_token")
        await controller.press_hotkey(["ctrl", "f"])
        await asyncio.sleep(1)

        # 3. Type Contact Name
        await controller.type_text(contact)
        await asyncio.sleep(2)

        # 4. Navigate to Results and Select
        logger.info("Selecting contact from results...")
        await controller.press_key("down")
        await asyncio.sleep(0.5)
        await controller.press_key("enter")
        await asyncio.sleep(2)
        return True
    except Exception as e:
        logger.error(f"WhatsApp navigation error: {e}")
        return False

@function_tool
async def send_whatsapp_message(contact: str, message: str) -> str:
    """
    Sends a WhatsApp message to a specific contact.
    Args:
        contact: The name of the contact to message (e.g., 'Javier', 'Mom').
        message: The text message to send.
    """
    if await _navigate_to_whatsapp_contact(contact):
        try:
            # 5. Type Message and Enter
            logger.info(f"Typing message to {contact}...")
            await controller.type_text(message)
            await asyncio.sleep(1)
            await controller.press_key("enter")
            
            controller.deactivate()
            return f"✅ '{contact}' को WhatsApp message भेज दिया गया है।"
        except Exception as e:
            logger.error(f"WhatsApp message error: {e}")
            controller.deactivate()
            return f"❌ Message भेजने में समस्या आई: {str(e)}"
    
    controller.deactivate()
    return f"❌ WhatsApp में '{contact}' को ढूँढने में समस्या आई।"

@function_tool
async def whatsapp_audio_call(contact: str) -> str:
    """
    ALWAYS use this tool when the user asks to "Audio Call", "Voice Call", or "Call" someone on WhatsApp.
    """
    if await _navigate_to_whatsapp_contact(contact):
        try:
            logger.info(f"Initiating audio call via coordinate click...")
            await asyncio.sleep(2.0) # Wait for UI to stabilize
            await _click_whatsapp_call_button(button_type="audio")
            
            controller.deactivate()
            return f"✅ '{contact}' को WhatsApp audio call किया जा रहा है।"
        except Exception as e:
            logger.error(f"WhatsApp audio call error: {e}")
            controller.deactivate()
            return f"❌ Audio call करने में समस्या आई: {str(e)}"
    
    controller.deactivate()
    return f"❌ WhatsApp में '{contact}' को ढूँढने में समस्या आई।"

@function_tool
async def whatsapp_video_call(contact: str) -> str:
    """
    ALWAYS use this tool when the user asks for a "Video Call" or "Face-to-Face" on WhatsApp.
    """
    if await _navigate_to_whatsapp_contact(contact):
        try:
            logger.info(f"Initiating video call via coordinate click...")
            await asyncio.sleep(2.0) # Wait for UI to stabilize
            await _click_whatsapp_call_button(button_type="video")
            
            controller.deactivate()
            return f"✅ '{contact}' को WhatsApp video call किया जा रहा है।"
        except Exception as e:
            logger.error(f"WhatsApp video call error: {e}")
            controller.deactivate()
            return f"❌ Video call करने में समस्या आई: {str(e)}"
    
    controller.deactivate()
    return f"❌ WhatsApp में '{contact}' को ढूँढने में समस्या आई।"
