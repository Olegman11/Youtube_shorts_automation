import os
import sys
import json
import time
import random
import glob
import urllib.request
import urllib.parse
from PIL import Image, ImageDraw, ImageFont, ImageSequence
import numpy as np
import ollama

from moviepy.editor import (  # type: ignore
    VideoFileClip,
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    CompositeAudioClip
)
import moviepy.audio.fx.all as afx  # type: ignore
from moviepy.video.fx.all import speedx, loop  # type: ignore

COMFY_HOST = "127.0.0.1:8188"
HEADER_TEXT = "DAILY QUOTE"
OUTPUT_DIR = "output"
BG_MUSIC_VOLUME = 0.35

WAN_MOTION_PROMPT = (
    "peaceful dreamy nature landscape, blooming flowers sways slowly in warm"
    " wind, colorful butterflies fluttering, golden hour sunlight with soft"
    " lens flare, cinematic slow motion, photorealistic, 8k"
)


def get_font_path():
    candidates = glob.glob("assets/fonts/*.otf") + glob.glob("assets/fonts/*.ttf")
    if candidates:
        return candidates[0]
    return "C:/Windows/Fonts/arialbd.ttf"


def split_text_into_lines(text, max_words=3):
    words = text.split()
    return [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]


def get_fitted_font_and_lines(text, font_path, max_width=760, max_font_size=90, min_font_size=32):
    lines = split_text_into_lines(text, max_words=3)
    current_size = max_font_size
    dummy_img = Image.new("RGBA", (1080, 1920))
    draw = ImageDraw.Draw(dummy_img)

    while current_size >= min_font_size:
        try:
            font = ImageFont.truetype(font_path, size=current_size) if font_path and os.path.exists(font_path) else ImageFont.load_default()
        except Exception:
            font = ImageFont.load_default()

        max_line_w = 0
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=3)
            w = bbox[2] - bbox[0]
            if w > max_line_w:
                max_line_w = w

        if max_line_w <= max_width:
            return font, lines
        current_size -= 2

    return font, lines


def get_header_font(font_path, header_text, max_width=760, initial_size=70):
    current_size = initial_size
    dummy_img = Image.new("RGBA", (1080, 1920))
    draw = ImageDraw.Draw(dummy_img)

    while current_size >= 30:
        try:
            font = ImageFont.truetype(font_path, size=current_size) if font_path and os.path.exists(font_path) else ImageFont.load_default()
        except Exception:
            font = ImageFont.load_default()

        bbox = draw.textbbox((0, 0), header_text, font=font, stroke_width=2)
        if (bbox[2] - bbox[0]) <= max_width:
            return font
        current_size -= 2
    return font


def generate_image_prompt(quote_text):
    flower_types = [
        "blooming peonies and sakura blossoms",
        "wildflower blooming summer field",
        "soft pastel roses in morning dew"
    ]
    color_palettes = [
        "pastel pink, cream and gold",
        "soft lavender, mint green and warm light"
    ]

    chosen_flowers = random.choice(flower_types)
    chosen_colors = random.choice(color_palettes)

    prompt = f"""
    Quote context: "{quote_text}"
    Subject: Dreamy nature landscape with {chosen_flowers}, fluttering butterflies, golden hour sunlight.
    STRICT NEGATIVE: NO PEOPLE, NO FACES, NO BUILDINGS, NO INSTRUMENTS.
    Atmosphere: Soft pastel dreamlike aesthetics, {chosen_colors}.
    Format: Vertical 9:16 aspect ratio, 8k.
    Output ONLY raw prompt text in English.
    """
    try:
        response = ollama.chat(model="llama3.2:latest", messages=[{"role": "user", "content": prompt}])
        return response["message"]["content"].strip()
    except Exception:
        return f"Vertical 9:16 shot of {chosen_flowers}, butterflies, golden hour sunlight, {chosen_colors}, 8k"


def generate_flux_image(prompt_text, output_path="temp/bg.png"):
    print("🎨 Generating base image via FLUX in ComfyUI...")
    if not os.path.exists("flux_api.json"):
        img = Image.new("RGB", (1080, 1920), color=(255, 240, 245))
        img.save(output_path)
        return output_path

    with open("flux_api.json", "r", encoding="utf-8") as f:
        workflow = json.load(f)

    for node_id, node in workflow.items():
        if node.get("class_type") in ["CLIPTextEncode", "FluxPromptNode"]:
            node["inputs"]["text"] = prompt_text
        if "inputs" in node and "seed" in node["inputs"]:
            node["inputs"]["seed"] = random.randint(1000000, 9999999999)

    req = urllib.request.Request(
        f"http://{COMFY_HOST}/prompt",
        data=json.dumps({"prompt": workflow}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    response = json.loads(urllib.request.urlopen(req).read())
    prompt_id = response["prompt_id"]

    while True:
        time.sleep(2)
        history = json.loads(urllib.request.urlopen(f"http://{COMFY_HOST}/history/{prompt_id}").read())
        if prompt_id in history:
            outputs = history[prompt_id].get("outputs", {})
            for node_id, node_output in outputs.items():
                if "images" in node_output:
                    img_info = node_output["images"][0]
                    params = urllib.parse.urlencode({
                        "filename": img_info["filename"],
                        "subfolder": img_info["subfolder"],
                        "type": img_info["type"]
                    })
                    urllib.request.urlretrieve(f"http://{COMFY_HOST}/view?{params}", output_path)
                    return output_path


def upload_image_to_comfy(image_path):
    url = f"http://{COMFY_HOST}/upload/image"
    with open(image_path, "rb") as f:
        filename = os.path.basename(image_path)
        boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="image"; filename="{filename}"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode("utf-8") + f.read() + f"\r\n--{boundary}--\r\n".encode("utf-8")

        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
        )
        response = json.loads(urllib.request.urlopen(req).read())
        return response.get("name", filename)


def convert_webp_animation_to_mp4(webp_path, target_mp4_path, fps=16):
    im = Image.open(webp_path)
    frames = []
    for frame in ImageSequence.Iterator(im):
        frame_rgb = frame.convert("RGB")
        w, h = frame_rgb.size
        if w > 10 and h > 10:
            frame_rgb = frame_rgb.crop((4, 0, w - 4, h))
        frames.append(np.array(frame_rgb))

    clip = ImageSequenceClip(frames, fps=fps)  # type: ignore
    clip.write_videofile(target_mp4_path, codec="libx264", audio=False, logger=None)
    return target_mp4_path


def generate_wan_video(image_path, output_mp4="temp/bg_video.mp4"):
    print("🎬 Animating image via Wan2.1...")
    uploaded_name = upload_image_to_comfy(image_path)

    with open("wan_i2v_api.json", "r", encoding="utf-8") as f:
        workflow = json.load(f)

    for node_id, node in workflow.items():
        if node.get("class_type") in ["LoadImage", "LoadImageMask"]:
            node["inputs"]["image"] = uploaded_name
        if node.get("class_type") in ["CLIPTextEncode", "WanTextEncode"]:
            node["inputs"]["text"] = WAN_MOTION_PROMPT
        if "inputs" in node and "seed" in node["inputs"]:
            node["inputs"]["seed"] = random.randint(1000000, 9999999999)

    req = urllib.request.Request(
        f"http://{COMFY_HOST}/prompt",
        data=json.dumps({"prompt": workflow}).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    response = json.loads(urllib.request.urlopen(req).read())
    prompt_id = response["prompt_id"]

    raw_download_path = "temp/raw_comfy_output.webp"
    while True:
        time.sleep(3)
        history = json.loads(urllib.request.urlopen(f"http://{COMFY_HOST}/history/{prompt_id}").read())
        if prompt_id in history:
            outputs = history[prompt_id].get("outputs", {})
            for node_id, node_output in outputs.items():
                key = "gifs" if "gifs" in node_output else "images" if "images" in node_output else None
                if key:
                    v_info = node_output[key][0]
                    params = urllib.parse.urlencode({
                        "filename": v_info["filename"],
                        "subfolder": v_info["subfolder"],
                        "type": v_info["type"]
                    })
                    urllib.request.urlretrieve(f"http://{COMFY_HOST}/view?{params}", raw_download_path)
                    convert_webp_animation_to_mp4(raw_download_path, output_mp4, fps=16)
                    return output_mp4


def create_overlay_image(text_lines, main_font, header_font, stroke_width=3):
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    BG_ALPHA = 50

    hdr_bbox = draw.textbbox((0, 0), HEADER_TEXT, font=header_font, stroke_width=2)
    hdr_w, hdr_h = hdr_bbox[2] - hdr_bbox[0], hdr_bbox[3] - hdr_bbox[1]
    hdr_x, hdr_y = (1080 - hdr_w) // 2, 140
    draw.rounded_rectangle(
        [hdr_x - 45, hdr_y - 18, hdr_x + hdr_w + 45, hdr_y + hdr_h + 18],
        radius=20,
        fill=(0, 0, 0, BG_ALPHA)
    )
    draw.text(
        (hdr_x, hdr_y),
        HEADER_TEXT,
        font=header_font,
        fill="#FFF5E1",
        stroke_fill="#2A1A1F",
        stroke_width=2
    )

    if not text_lines:
        return np.array(img)

    line_widths, line_heights, line_top_offsets = [], [], []
    for line_str in text_lines:
        bbox = draw.textbbox((0, 0), line_str, font=main_font, stroke_width=stroke_width)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(bbox[3] - bbox[1])
        line_top_offsets.append(bbox[1])

    line_spacing = 30
    total_text_height = sum(line_heights) + line_spacing * (len(text_lines) - 1)
    start_y = (1920 - total_text_height) // 2 + 30
    max_w = max(line_widths)

    padding_x, padding_y = 75, 50
    bg_x1, bg_x2 = max(40, (1080 - max_w) // 2 - padding_x), min(1040, (1080 + max_w) // 2 + padding_x)
    bg_y1, bg_y2 = start_y - padding_y, start_y + total_text_height + padding_y

    draw.rounded_rectangle(
        [bg_x1, bg_y1, bg_x2, bg_y2],
        radius=35,
        fill=(0, 0, 0, BG_ALPHA)
    )

    current_y = start_y
    for i, line_str in enumerate(text_lines):
        x = (1080 - line_widths[i]) // 2
        draw.text(
            (x, current_y - line_top_offsets[i]),
            line_str,
            font=main_font,
            fill="white",
            stroke_fill="#1A0F12",
            stroke_width=stroke_width
        )
        current_y += line_heights[i] + line_spacing

    return np.array(img)


def assemble_final_shorts():
    print("🚀 Starting video rendering pipeline...")
    if not os.path.exists("temp/metadata.json") or not os.path.exists("temp/voice.mp3"):
        print("❌ Error: Run 01_process_audio.py first!")
        return

    with open("temp/metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    text = meta.get("text", meta.get("affirmation", ""))
    voice_audio = AudioFileClip("temp/voice.mp3")
    total_duration = max(voice_audio.duration + 1.2, 8.0)

    bg_image_path = generate_flux_image(generate_image_prompt(text))
    bg_video_path = generate_wan_video(bg_image_path)

    raw_video = VideoFileClip(bg_video_path).resize((1080, 1920))
    slow_video = speedx(raw_video, factor=0.5)

    video_clip = (
        slow_video.subclip(0, total_duration)
        if slow_video.duration >= total_duration
        else loop(slow_video, duration=total_duration)
    )

    music_dir = "assets/background_music"
    music_files = (
        [os.path.join(music_dir, f) for f in os.listdir(music_dir) if f.endswith(".mp3")]
        if os.path.exists(music_dir)
        else []
    )

    audio_tracks = [voice_audio]
    if music_files:
        bg_music = (
            loop(AudioFileClip(random.choice(music_files)), duration=total_duration)
            .fx(afx.volumex, BG_MUSIC_VOLUME)
        )
        audio_tracks.append(bg_music)

    video_clip = video_clip.set_audio(CompositeAudioClip(audio_tracks))

    font_path = get_font_path()
    main_font, lines = get_fitted_font_and_lines(text, font_path, max_width=760, max_font_size=90)
    header_font = get_header_font(font_path, HEADER_TEXT, max_width=760, initial_size=70)

    text_clips = []
    accumulated_lines = []
    current_time = 0.0
    speech_dur = voice_audio.duration
    total_chars = sum(len(l) for l in lines)

    for idx, line_str in enumerate(lines):
        accumulated_lines.append(line_str)
        duration = (
            (len(line_str) / total_chars) * speech_dur
            if idx < len(lines) - 1
            else total_duration - current_time
        )
        img_arr = create_overlay_image(accumulated_lines, main_font, header_font)
        text_clips.append(
            ImageClip(img_arr)
            .set_start(current_time)
            .set_duration(duration)
        )
        current_time += duration

    final_video = CompositeVideoClip([video_clip] + text_clips)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = f"shorts_{int(time.time())}.mp4"
    out_path = os.path.join(OUTPUT_DIR, filename)

    final_video.write_videofile(
        out_path, fps=24, codec="libx264", audio_codec="aac", preset="fast"
    )
    print(f"🎉 [2/3] Rendering complete! File: {out_path}\n")


if __name__ == "__main__":
    assemble_final_shorts()
