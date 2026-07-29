import os
import json
import time
import glob
import urllib.request
import urllib.parse
import random
import shutil
import numpy as np
import ollama
from PIL import Image, ImageDraw, ImageFont, ImageSequence

from moviepy import (
    VideoFileClip, AudioFileClip, ImageClip, CompositeVideoClip, CompositeAudioClip, vfx
)
from moviepy.video.io.ImageSequenceClip import ImageSequenceClip

# ==========================================
#  НАСТРОЙКИ И ПАРАМЕТРЫ
# ==========================================
COMFY_HOST = "127.0.0.1:8188"
HEADER_TEXT = "Аффирмация дня от Инессы"
EXTERNAL_SAVE_DIR = r"C:\Affirmations"

# Громкость фоновой музыки (0.35 = 35% от оригинала)
BG_MUSIC_VOLUME = 0.35  

WAN_MOTION_PROMPT = (
    "peaceful dreamy nature landscape, blooming flowers sways slowly in warm wind, "
    "colorful butterflies fluttering, golden hour sunlight with soft lens flare, "
    "cinematic slow motion, photorealistic, 8k"
)

# ==========================================
#  1. ПОИСК ШРИФТА PASSIONS CONFLICT
# ==========================================
def get_passions_font_path():
    """Ищет файл шрифта PassionsConflictRUS-Regular в папке assets/fonts/."""
    candidates = (
        glob.glob("assets/fonts/*PassionsConflict*.*") +
        glob.glob("assets/fonts/*Passions*.*") +
        glob.glob("assets/fonts/*.ttf") +
        glob.glob("assets/fonts/*.otf")
    )
    if candidates:
        selected = candidates[0]
        print(f"🔤 Используется шрифт: {os.path.basename(selected)}")
        return selected
    
    print("⚠️ Шрифт PassionsConflict не найден в assets/fonts/, используется системный...")
    sys_fonts = ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
    for sf in sys_fonts:
        if os.path.exists(sf):
            return sf
    return None

# ==========================================
#  2. АВТО-ПОДГОНКА РАЗМЕРА ШРИФТА И СТРОК
# ==========================================
def split_text_into_lines(text, max_words=3):
    """Разбивает текст на блоки по 2-3 слова."""
    words = text.split()
    return [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]

def get_fitted_font_and_lines(text, font_path, max_width=760, max_font_size=90, min_font_size=32):
    """
    Динамически уменьшает размер шрифта PassionsConflict до тех пор, 
    пока ни одна строка с учетом вензелей не превысит max_width (760px).
    """
    lines = split_text_into_lines(text, max_words=3)
    current_size = max_font_size
    
    dummy_img = Image.new('RGBA', (1080, 1920))
    draw = ImageDraw.Draw(dummy_img)

    while current_size >= min_font_size:
        try:
            if font_path and os.path.exists(font_path):
                font = ImageFont.truetype(font_path, size=current_size)
            else:
                font = ImageFont.load_default()
        except Exception:
            font = ImageFont.load_default()

        # Проверяем максимальную ширину с учетом размашистых рукописных элементов
        max_line_w = 0
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=3)
            w = bbox[2] - bbox[0]
            if w > max_line_w:
                max_line_w = w

        if max_line_w <= max_width:
            print(f"📐 Подогнан размер шрифта: {current_size}px (макс. ширина строки: {max_line_w}px)")
            return font, lines

        current_size -= 2

    return font, lines

def get_header_font(font_path, header_text, max_width=760, initial_size=70):
    """Подгоняет размер шрифта заголовка."""
    current_size = initial_size
    dummy_img = Image.new('RGBA', (1080, 1920))
    draw = ImageDraw.Draw(dummy_img)
    
    while current_size >= 30:
        try:
            if font_path and os.path.exists(font_path):
                font = ImageFont.truetype(font_path, size=current_size)
            else:
                font = ImageFont.load_default()
        except Exception:
            font = ImageFont.load_default()

        bbox = draw.textbbox((0, 0), header_text, font=font, stroke_width=2)
        w = bbox[2] - bbox[0]
        if w <= max_width:
            return font
        current_size -= 2
    return font

# ==========================================
#  3. ГЕНЕРАЦИЯ ПРОМПТА В OLLAMA
# ==========================================
def generate_image_prompt(affirmation_text):
    print("🧠 Создаем промпт для чистого природного фона...")
    flower_types = [
        "blooming peonies and sakura blossoms", 
        "wildflower blooming summer field", 
        "soft pastel roses in morning dew", 
        "creamy magnolias in gentle light"
    ]
    color_palettes = [
        "pastel pink, cream and gold", 
        "soft lavender, mint green and warm light", 
        "warm peach and golden sunlight"
    ]
    
    chosen_flowers = random.choice(flower_types)
    chosen_colors = random.choice(color_palettes)

    prompt = f"""
    Affirmation context: "{affirmation_text}"
    Create a detailed photorealistic image generation prompt.
    Subject: A breathtaking, dreamy nature landscape with {chosen_flowers}, fluttering colorful butterflies, gentle breeze swaying flowers and grass, golden hour sunlight with soft lens flare.
    STRICT NEGATIVE INSTRUCTIONS: ABSOLUTELY NO PEOPLE, NO CHILDREN, NO FACES, NO DRUMS, NO INSTRUMENTS, NO BUILDINGS, NO WEIRD OBJECTS. PURE NATURE ONLY.
    Atmosphere: Soft pastel dreamlike aesthetics, peaceful, serene, relaxing, {chosen_colors}.
    Format: Vertical 9:16 aspect ratio, cinematic lighting, 8k resolution.
    Output ONLY raw prompt text in English.
    """
    try:
        response = ollama.chat(model='llama3.2:latest', messages=[{'role': 'user', 'content': prompt}])
        return response['message']['content'].strip()
    except Exception:
        return f"Vertical 9:16 shot of {chosen_flowers}, fluttering butterflies, flowers swaying in gentle breeze, golden hour sunlight, pastel colors {chosen_colors}, 8k resolution, pure nature"

# ==========================================
#  4. ГЕНЕРАЦИЯ СТАРТОВОЙ КАРТИНКИ (FLUX)
# ==========================================
def generate_flux_image(prompt_text, output_path="temp/bg.png"):
    print("🎨 [1/3] Генерируем стартовую картинку в ComfyUI...")
    os.makedirs("temp", exist_ok=True)
    
    if not os.path.exists("flux_api.json"):
        print("⚠️ flux_api.json не найден, создаем розоватый фон-заглушку...")
        img = Image.new('RGB', (1080, 1920), color=(255, 240, 245))
        img.save(output_path)
        return output_path

    with open("flux_api.json", "r", encoding="utf-8") as f:
        workflow = json.load(f)

    random_seed = random.randint(1000000, 9999999999)
    for node_id, node in workflow.items():
        if node.get("class_type") in ["CLIPTextEncode", "FluxPromptNode"]:
            node["inputs"]["text"] = prompt_text
        if "inputs" in node and "seed" in node["inputs"]:
            node["inputs"]["seed"] = random_seed
        if node.get("class_type") in ["EmptyLatentImage", "EmptySD3LatentImage", "EmptyFluxLatentImage"]:
            node["inputs"]["width"] = 1080
            node["inputs"]["height"] = 1920

    p = {"prompt": workflow}
    data = json.dumps(p).encode('utf-8')
    req = urllib.request.Request(f"http://{COMFY_HOST}/prompt", data=data, headers={'Content-Type': 'application/json'})
    
    try:
        response = json.loads(urllib.request.urlopen(req).read())
        prompt_id = response['prompt_id']
    except urllib.error.HTTPError as e:
        print(f"❌ Ошибка FLUX 400: {e.read().decode('utf-8')}")
        raise e

    while True:
        time.sleep(2)
        hist_req = urllib.request.Request(f"http://{COMFY_HOST}/history/{prompt_id}")
        history = json.loads(urllib.request.urlopen(hist_req).read())
        if prompt_id in history:
            outputs = history[prompt_id].get('outputs', {})
            for node_id, node_output in outputs.items():
                if 'images' in node_output:
                    img_info = node_output['images'][0]
                    params = urllib.parse.urlencode({
                        "filename": img_info['filename'], 
                        "subfolder": img_info['subfolder'], 
                        "type": img_info['type']
                    })
                    urllib.request.urlretrieve(f"http://{COMFY_HOST}/view?{params}", output_path)
                    print("✅ Стартовая вертикальная картинка готова!")
                    return output_path
            break
    return output_path

# ==========================================
#  5. ЗАГРУЗКА ИЗОБРАЖЕНИЯ В COMFYUI
# ==========================================
def upload_image_to_comfy(image_path):
    url = f"http://{COMFY_HOST}/upload/image"
    with open(image_path, 'rb') as f:
        filename = os.path.basename(image_path)
        boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
        body = (
            f'--{boundary}\r\n'
            f'Content-Disposition: form-data; name="image"; filename="{filename}"\r\n'
            f'Content-Type: image/png\r\n\r\n'
        ).encode('utf-8') + f.read() + f'\r\n--{boundary}--\r\n'.encode('utf-8')

        req = urllib.request.Request(url, data=body)
        req.add_header('Content-Type', f'multipart/form-data; boundary={boundary}')
        response = json.loads(urllib.request.urlopen(req).read())
        return response.get('name', filename)

# ==========================================
#  6. КОНВЕРТАЦИЯ WEBP В MP4 (С УСТРАНЕНИЕМ ДИСТОРШНА)
# ==========================================
def convert_webp_animation_to_mp4(webp_path, target_mp4_path, fps=16):
    print("⚙️ Конвертируем полученную анимацию в формат MP4...")
    im = Image.open(webp_path)
    
    frames = []
    for frame in ImageSequence.Iterator(im):
        frame_rgb = frame.convert('RGB')
        w, h = frame_rgb.size
        # Срезаем по 4 пикселя по краям для устранения левого артефакта кодека ComfyUI
        if w > 10 and h > 10:
            frame_rgb = frame_rgb.crop((4, 0, w - 4, h))
        frames.append(np.array(frame_rgb))

    clip = ImageSequenceClip(frames, fps=fps)
    clip.write_videofile(target_mp4_path, codec="libx264", audio=False, logger=None)
    print("✅ Конвертация в MP4 прошла успешно (краевой дисторшн устранен)!")
    return target_mp4_path

# ==========================================
#  7. АНИМАЦИЯ WAN2.1
# ==========================================
def generate_wan_video(image_path, output_mp4="temp/bg_video.mp4"):
    print("🎬 [2/3] Анимируем картинку с помощью Wan2.1 (81 кадр ~ 5 сек)...")
    
    if not os.path.exists("wan_i2v_api.json"):
        raise FileNotFoundError("Файл wan_i2v_api.json не найден!")

    uploaded_name = upload_image_to_comfy(image_path)
    print(f"📥 Изображение загружено в ComfyUI под именем: {uploaded_name}")

    with open("wan_i2v_api.json", "r", encoding="utf-8") as f:
        workflow = json.load(f)

    random_seed = random.randint(1000000, 9999999999)
    
    for node_id, node in workflow.items():
        if node.get("class_type") in ["LoadImage", "LoadImageMask"]:
            node["inputs"]["image"] = uploaded_name
        if node.get("class_type") in ["CLIPTextEncode", "WanTextEncode", "TextToPrompt"]:
            node["inputs"]["text"] = WAN_MOTION_PROMPT
        if node.get("class_type") in ["WanImageToVideo", "WanVideoTextToVideo"]:
            node["inputs"]["length"] = 81
        if "inputs" in node and "seed" in node["inputs"]:
            node["inputs"]["seed"] = random_seed

    p = {"prompt": workflow}
    data = json.dumps(p).encode('utf-8')
    req = urllib.request.Request(f"http://{COMFY_HOST}/prompt", data=data, headers={'Content-Type': 'application/json'})

    try:
        response = json.loads(urllib.request.urlopen(req).read())
        prompt_id = response['prompt_id']
    except urllib.error.HTTPError as e:
        error_details = e.read().decode('utf-8')
        print(f"\n❌ ОШИБКА COMFYUI 400!\nДетали: {error_details}\n")
        raise e

    print(f"⏳ Ожидаем рендер видео в ComfyUI (ID: {prompt_id})...")
    raw_download_path = "temp/raw_comfy_output.webp"
    
    while True:
        time.sleep(4)
        try:
            hist_req = urllib.request.Request(f"http://{COMFY_HOST}/history/{prompt_id}")
            history = json.loads(urllib.request.urlopen(hist_req).read())
            if prompt_id in history:
                outputs = history[prompt_id].get('outputs', {})
                for node_id, node_output in outputs.items():
                    key = 'gifs' if 'gifs' in node_output else 'images' if 'images' in node_output else None
                    if key:
                        v_info = node_output[key][0]
                        params = urllib.parse.urlencode({
                            "filename": v_info['filename'], 
                            "subfolder": v_info['subfolder'], 
                            "type": v_info['type']
                        })
                        urllib.request.urlretrieve(f"http://{COMFY_HOST}/view?{params}", raw_download_path)
                        
                        convert_webp_animation_to_mp4(raw_download_path, output_mp4, fps=16)
                        return output_mp4
                break
        except Exception:
            pass
    return output_mp4

# ==========================================
#  8. ОТРИСОВКА ТЕКСТА И ПОДЛОЖКИ (С ЗАПАСОМ ПОД РУКОПИСНЫЙ ШРИФТ)
# ==========================================
def create_overlay_image(text_lines, main_font, header_font, stroke_width=3):
    img = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    BG_ALPHA = 50  # Элегантная полупрозрачная плашка

    # 1. Заголовок
    hdr_bbox = draw.textbbox((0, 0), HEADER_TEXT, font=header_font, stroke_width=2)
    hdr_w = hdr_bbox[2] - hdr_bbox[0]
    hdr_h = hdr_bbox[3] - hdr_bbox[1]
    hdr_x = (1080 - hdr_w) // 2
    hdr_y = 140

    pad_hdr_x = 45
    pad_hdr_y = 18
    draw.rounded_rectangle(
        [hdr_x - pad_hdr_x, hdr_y - pad_hdr_y, hdr_x + hdr_w + pad_hdr_x, hdr_y + hdr_h + pad_hdr_y],
        radius=20,
        fill=(0, 0, 0, BG_ALPHA)
    )
    draw.text((hdr_x, hdr_y), HEADER_TEXT, font=header_font, fill='#FFF5E1', stroke_fill='#2A1A1F', stroke_width=2)

    if not text_lines:
        return np.array(img)

    # 2. Основной текст с учетом размашистых завитков PassionsConflict
    line_widths = []
    line_heights = []
    line_top_offsets = []

    for line in text_lines:
        bbox = draw.textbbox((0, 0), line, font=main_font, stroke_width=stroke_width)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        line_widths.append(w)
        line_heights.append(h)
        line_top_offsets.append(bbox[1])

    line_spacing = 30
    total_text_height = sum(line_heights) + line_spacing * (len(text_lines) - 1)
    start_y = (1920 - total_text_height) // 2 + 30

    max_w = max(line_widths) if line_widths else 0

    # Запас подложки под рукописные хвосты букв
    padding_x = 75  
    padding_y = 50  

    bg_x1 = max(40, (1080 - max_w) // 2 - padding_x)
    bg_x2 = min(1040, (1080 + max_w) // 2 + padding_x)
    bg_y1 = start_y - padding_y
    bg_y2 = start_y + total_text_height + padding_y

    # Отрисовка плашки
    draw.rounded_rectangle([bg_x1, bg_y1, bg_x2, bg_y2], radius=35, fill=(0, 0, 0, BG_ALPHA))

    # Выравнивание строк по центру с учетом смещения завитков
    current_y = start_y
    for i, line in enumerate(text_lines):
        x = (1080 - line_widths[i]) // 2
        draw.text((x, current_y - line_top_offsets[i]), line, font=main_font, fill='white', stroke_fill='#1A0F12', stroke_width=stroke_width)
        current_y += line_heights[i] + line_spacing

    return np.array(img)

# ==========================================
#  9. ГЛАВНАЯ СБОРКА И МОНТАЖ SHORTS
# ==========================================
def assemble_final_shorts():
    print("🚀 Старт полной сборки Shorts...")

    if not os.path.exists("temp/metadata.json") or not os.path.exists("temp/voice.mp3"):
        print("❌ Ошибка: Сначала запустите 01_get_and_process_affirmation.py!")
        return

    with open("temp/metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    text = meta["affirmation"]
    voice_audio = AudioFileClip("temp/voice.mp3")
    total_duration = max(voice_audio.duration + 1.2, 8.0)

    # 1. Генерация картинки (FLUX)
    img_prompt = generate_image_prompt(text)
    bg_image_path = generate_flux_image(img_prompt)

    # 2. Анимация Wan2.1
    bg_video_path = generate_wan_video(bg_image_path)

    # 3. Подгонка видео
    raw_video = VideoFileClip(bg_video_path).resized((1080, 1920))
    slow_video = raw_video.with_effects([vfx.MultiplySpeed(0.5)])

    if slow_video.duration >= total_duration:
        video_clip = slow_video.subclipped(0, total_duration)
    else:
        video_clip = slow_video.with_effects([vfx.Loop(duration=total_duration)])

    # 4. Фоновая музыка (громкость установлена на 35%)
    music_dir = "assets/background_music"
    music_files = [os.path.join(music_dir, f) for f in os.listdir(music_dir) if f.endswith('.mp3')] if os.path.exists(music_dir) else []
    
    audio_tracks = [voice_audio]
    if music_files:
        chosen_music = random.choice(music_files)
        print(f"🎵 Подключаем фоновую музыку: {os.path.basename(chosen_music)} (громкость {int(BG_MUSIC_VOLUME*100)}%)")
        bg_music = AudioFileClip(chosen_music).with_effects([vfx.Loop(duration=total_duration)]).with_volume_scaled(BG_MUSIC_VOLUME)
        audio_tracks.append(bg_music)

    video_clip = video_clip.with_audio(CompositeAudioClip(audio_tracks))

    # 5. Загрузка шрифта PassionsConflict и авто-подгонка под ширину 760px
    font_path = get_passions_font_path()
    main_font, lines = get_fitted_font_and_lines(text, font_path, max_width=760, max_font_size=90)
    header_font = get_header_font(font_path, HEADER_TEXT, max_width=760, initial_size=70)

    # 6. Синхронизация текста с голосом
    text_clips = []
    accumulated_lines = []
    current_time = 0.0
    speech_dur = voice_audio.duration
    total_chars = sum(len(l) for l in lines)

    for idx, line in enumerate(lines):
        accumulated_lines.append(line)
        duration = (len(line) / total_chars) * speech_dur
        if idx == len(lines) - 1:
            duration = total_duration - current_time

        img_arr = create_overlay_image(accumulated_lines, main_font, header_font)
        t_clip = ImageClip(img_arr).with_start(current_time).with_duration(duration)
        text_clips.append(t_clip)
        current_time += duration

    # 7. Финальный рендер
    final_video = CompositeVideoClip([video_clip] + text_clips)
    
    os.makedirs("output", exist_ok=True)
    filename = f"shorts_{int(time.time())}.mp4"
    out_path = os.path.join("output", filename)
    
    final_video.write_videofile(out_path, fps=24, codec="libx264", audio_codec="aac", preset="fast")
    print(f"\n🎉 ПОЛНЫЙ ЦИКЛ ЗАВЕРШЕН! Видео сохранено в: {out_path}")

    # 8. Копия в C:\Affirmations
    try:
        os.makedirs(EXTERNAL_SAVE_DIR, exist_ok=True)
        external_path = os.path.join(EXTERNAL_SAVE_DIR, filename)
        shutil.copy(out_path, external_path)
        print(f"📁 Копия видео сохранена в: {external_path}")
    except Exception as e:
        print(f"⚠️ Не удалось скопировать файл в {EXTERNAL_SAVE_DIR}: {e}")

# ==========================================
#  ТОЧКА ВХОДА ДЛЯ ЗАПУСКА
# ==========================================
if __name__ == "__main__":
    assemble_final_shorts()