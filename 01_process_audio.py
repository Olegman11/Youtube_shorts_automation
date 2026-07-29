import asyncio
import json
import os
import random
import shutil
import edge_tts

# ==========================================
#  SETTINGS
# ==========================================
VOICE_NAME = "en-US-JennyNeural"  # Natural English Voice
TEMP_DIR = "temp"

# ==========================================
#  DEMO QUOTES DATABASE
# ==========================================
QUOTES_DATABASE = [
    "Success is the sum of small efforts repeated day in and day out.",
    "The secret of getting ahead is simply getting started.",
    "Discipline is the bridge between goals and accomplishment.",
    "Small daily improvements over time lead to stunning results.",
    "Your future is created by what you do today, not tomorrow.",
    "Focus on the process, and the results will follow naturally.",
    "Mistakes are proof that you are trying and moving forward.",
    "Dream big, start small, but most importantly, start now.",
    (
        "The best time to start was yesterday. The second best time is"
        " now."
    ),
    "Every obstacle contains the seed of an equal or greater opportunity.",
]


# ==========================================
#  1. CLEAR TEMP DIRECTORY
# ==========================================
def clear_temp_folder():
  """Cleans up the temporary directory before rendering."""
  if os.path.exists(TEMP_DIR):
    shutil.rmtree(TEMP_DIR)
  os.makedirs(TEMP_DIR, exist_ok=True)
  print("🧹 Temporary directory cleaned.")


# ==========================================
#  2. GET RANDOM QUOTE
# ==========================================
def get_random_quote():
  """Selects a random quote from the database."""
  selected = random.choice(QUOTES_DATABASE)
  print(f"✨ Selected quote: «{selected}»")
  return selected


# ==========================================
#  3. TEXT-TO-SPEECH GENERATION
# ==========================================
async def generate_voice(text, output_audio_path="temp/voice.mp3"):
  print(f"🎙️ Synthesizing voiceover ({VOICE_NAME})...")
  communicate = edge_tts.Communicate(text, VOICE_NAME, rate="+0%", pitch="+0Hz")
  await communicate.save(output_audio_path)
  print("✅ Audio file successfully saved!")


# ==========================================
#  MAIN ENTRY POINT
# ==========================================
def main():
  print("🚀 [1/3] Step 1: Text processing & TTS Generation...")
  clear_temp_folder()

  # 1. Get random quote
  quote_text = get_random_quote()

  # 2. Save metadata
  metadata = {"text": quote_text}
  with open("temp/metadata.json", "w", encoding="utf-8") as f:
    json.dump(metadata, f, ensure_ascii=False, indent=4)

  # 3. Generate TTS Audio
  asyncio.run(generate_voice(quote_text))
  print("🎉 Step 1 completed successfully!\n")


if __name__ == "__main__":
  main()