"""Headless Voice Bridge for UE 5.8 JAW (NO modal UI — writes floating 3D caption only!).
- Supports ElevenLabs eleven_multilingual_v2 (Hindi, English, 29+ languages) when ELEVENLABS_API_KEY is set.
- Falls back cleanly to Windows SAPI speech synthesis (zero external keys needed).
- Writes live caption text to F:\\JAWP\\JAW_UE\\Saved\\jaw_voice_caption.txt for JAW_HUD_Caption.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

CAP_FILE = r"F:\JAWP\JAW_UE\Saved\jaw_voice_caption.txt"
STATE_FILE = r"F:\JAWP\JAW_UE\Saved\jaw_live_state.txt"

def write_caption(text):
    try:
        os.makedirs(os.path.dirname(CAP_FILE), exist_ok=True)
        with open(CAP_FILE, "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass

def speak_elevenlabs(text):
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        return False
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM").strip()
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    body = json.dumps({
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.78},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "xi-api-key": key,
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
    }, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            mp3_path = r"F:\JAWP\JAW_UE\Saved\jaw_tts.mp3"
            with open(mp3_path, "wb") as out:
                out.write(resp.read())
        ps = f'Add-Type -AssemblyName presentationCore; $p=New-Object System.Windows.Media.MediaPlayer; $p.Open("{mp3_path}"); $p.Play(); Start-Sleep -Seconds 4'
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, creationflags=0x08000000)
        return True
    except Exception:
        return False

def speak_sapi(text):
    safe = text.replace("'", " ")
    ps = f"Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Speak('{safe}')"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, creationflags=0x08000000)

def main():
    state = ""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8", errors="ignore") as f:
            state = f.read().strip()
    reply = "JAWS OREGION online. Explore the Nordic Village, Stone Bridge, and Golden Apple Orchard."
    if "zone=RUN" in state:
        reply = "Run ring active. Moving ahead across South Iceland."
    elif "zone=WALK" in state:
        reply = "Walk ring active. Steady pace toward the next sector."
    if len(sys.argv) > 1:
        reply = " ".join(sys.argv[1:])

    write_caption(reply)
    if not speak_elevenlabs(reply):
        speak_sapi(reply)
    time.sleep(2.0)
    write_caption("")

if __name__ == "__main__":
    main()
