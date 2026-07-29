# AutoShorts Pipeline 🎬🤖

An end-to-end Python automation pipeline for generating, rendering, and uploading short-form vertical videos (YouTube Shorts / Reels / TikTok).

This tool automates the entire content creation workflow: selecting quotes/texts, synthesizing voiceovers, generating visual backgrounds via local AI models, dynamic caption typography, audio mixing, and automatic uploading to YouTube via API.

## 🛠 Tech Stack

* **Python 3.10+**
* **ComfyUI API** (Image generation via Flux.1 + animation via Wan2.1)
* **Edge-TTS** (Text-to-speech engine)
* **MoviePy & PIL** (Video composition, custom text rendering, dynamic overlays)
* **YouTube Data API v3** (OAuth2 upload & post-processing)

## ⚡ Key Features

* **Text Processing & Audio Synthesis:** Selects curated content or prompts and generates speech files synchronized with dynamic script durations.
* **AI Visual Generation:**
  * Sends prompts to a local ComfyUI instance to generate base vertical visuals (Flux.1).
  * Animates static images into video clips (Wan2.1 Image-to-Video).
  * Automatically handles aspect ratio scaling and edge artifact clipping.
* **Dynamic Typography Engine:**
  * Auto-scales text size based on line length to fit screen boundaries.
  * Renders custom rounded background boxes with padding adjustments for script fonts.
  * Synchronizes subtitle display timings with audio tracks.
* **Automated Upload & Archiving:**
  * Direct upload to YouTube Shorts with configurable tags and metadata.
  * Automatically moves processed `.mp4` files to a `/published` archive directory to prevent duplicate uploads.

## 📂 Project Structure

```text
├── assets/                  # Custom fonts and background audio (excluded from Git)
├── config.py                # Pipeline settings and path configurations
├── 01_process_audio.py      # Text processing and TTS generation
├── 02_render_video.py       # ComfyUI interaction, rendering, and video editing
├── 03_upload_youtube.py     # YouTube Data API upload script
├── requirements.txt         # Project dependencies
└── .env.example             # Environment variable template