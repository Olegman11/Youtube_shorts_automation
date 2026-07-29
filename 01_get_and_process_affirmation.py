import os
import json
import random
import shutil
import asyncio
import edge_tts

# ==========================================
#  CONFIGURATION & PATHS
# ==========================================
VOICE_NAME = "en-US-ChristopherNeural"
TEMP_DIR = "temp"
USED_FILE = "used_quotes.txt"
QUOTES_FILE = os.path.join("assets", "quotes.txt")

def clear_temp_folder():
    """Clear temporary directory."""
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR)
    os.makedirs(TEMP_DIR, exist_ok=True)
    print("🧹 Temporary directory cleaned.")

def load_quotes():
    """Load list of quotes from external text file."""
    if not os.path.exists(QUOTES_FILE):
        raise FileNotFoundError(f"❌ Quotes file not found: {QUOTES_FILE}")
    
    with open(QUOTES_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    
    if not lines:
        raise ValueError(f"❌ Quotes file is empty: {QUOTES_FILE}")
    
    return lines

def get_used_quotes():
    """Retrieve set of previously used quotes."""
    if not os.path.exists(USED_FILE):
        return set()
    with open(USED_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())

def save_used_quote(text):
    """Save used quote to tracking file."""
    with open(USED_FILE, "a", encoding="utf-8") as f:
        f.write(text + "\n")

def select_unique_quote():
    """Select a random quote that has not been processed yet."""
    all_quotes = load_quotes()
    used = get_used_quotes()
    available = [q for q in all_quotes if q not in used]

    if not available:
        print("🔄 All quotes have been processed. Resetting history log!")
        if os.path.exists(USED_FILE):
            os.remove(USED_FILE)
        available = all_quotes.copy()

    selected = random.choice(available)
    save_used_quote(selected)
    print(f"✨ Selected quote ({len(used) + 1}/{len(all_quotes)}): \"{selected}\"")
    return selected

async def generate_voice(text, output_audio_path=os.path.join(TEMP_DIR, "voice.mp3")):
    """Generate audio voiceover via Edge-TTS."""
    print(f"🎙️ Generating voiceover (Voice: {VOICE_NAME})...")
    communicate = edge_tts.Communicate(text, VOICE_NAME, rate="+0%", pitch="+0Hz")
    await communicate.save(output_audio_path)
    print("✅ Voiceover saved to temp/voice.mp3")

def main():
    print("🚀 [1/3] Starting Stage 1: Text Selection & Voice Synthesis...")
    clear_temp_folder()

    quote_text = select_unique_quote()

    metadata = {"text": quote_text}
    meta_path = os.path.join(TEMP_DIR, "metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=4)
    print(f"📝 Metadata saved to {meta_path}")

    asyncio.run(generate_voice(quote_text))
    print("🎉 [1/3] Stage 1 completed successfully!\n")

if __name__ == "__main__":
    main()
