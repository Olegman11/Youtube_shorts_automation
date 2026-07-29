import os
import sys
import json
import time
import random
import glob
import urllib.request
import urllib.parse
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from moviepy.editor import (
    VideoFileClip,
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    CompositeAudioClip,
    afx
)

# ==========================================
#  НАСТРОЙКИ И ПУТИ
# ==========================================
COMFYUI_SERVER = "127.0.0.1:8188"
TEMP_DIR = "temp"
OUTPUT_DIR = "output"
ASSETS_DIR = "assets"
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
MUSIC_DIR = os.path.join(ASSETS_DIR, "music")

HEADER_TEXT = "Аффирмация дня"
DEFAULT_FONT_NAME = "Caveat-Bold.ttf"

os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ==========================================
#  РАБОТА С COMFYUI API
# ==========================================
def check_comfyui_connection():
    """Проверка доступности сервера ComfyUI."""
    try:
        req = urllib.request.Request(f"http://{COMFYUI_SERVER}/system_stats")
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status == 200
    except Exception:
        return False

def queue_prompt(prompt_workflow):
    """Отправка граф-воркфлоу в очередь ComfyUI."""
    p = {"prompt": prompt_workflow}
    data = json.dumps(p).encode('utf-8')
    req = urllib.request.Request(
        f"http://{COMFYUI_SERVER}/prompt", 
        data=data, 
        headers={'Content-Type': 'application/json'}
    )
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read())
    except Exception as e:
        print(f"❌ Ошибка отправки запроса в ComfyUI: {e}")
        return None

def get_history(prompt_id):
    """Получение истории и статуса задачи из ComfyUI."""
    req = urllib.request.Request(f"http://{COMFYUI_SERVER}/history/{prompt_id}")
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read())
    except Exception as e:
        print(f"❌ Ошибка получения истории задачи {prompt_id}: {e}")
        return {}

def wait_for_completion(prompt_id, timeout=600):
    """Ожидание завершения генерации с тайм-аутом."""
    print(f"⏳ Ожидание завершения генерации ComfyUI (ID: {prompt_id})...")
    start_time = time.time()
    while time.time() - start_time < timeout:
        history = get_history(prompt_id)
        if prompt_id in history:
            print("✅ Генерация в ComfyUI успешно завершена!")
            return history[prompt_id]
        time.sleep(3)
    raise TimeoutError(f"⏱️ Превышено время ожидания генерации ({timeout} сек).")

def download_file_from_comfy(filename, subfolder, folder_type, save_path):
    """Скачивание сгенерированного файла из ComfyUI."""
    params = urllib.parse.urlencode({
        "filename": filename,
        "subfolder": subfolder,
        "type": folder_type
    })
    url = f"http://{COMFYUI_SERVER}/view?{params}"
    urllib.request.urlretrieve(url, save_path)
    print(f"💾 Загружен файл из ComfyUI: {save_path}")

# ==========================================
#  ГЕНЕРАЦИЯ FLUX + WAN I2V
# ==========================================
def generate_flux_image(affirmation_text):
    """Генерация первого кадра через Flux API."""
    print("🎨 [Шаг 2.1] Генерация фонового изображения через Flux...")
    
    if not os.path.exists("flux_api.json"):
        raise FileNotFoundError("❌ Файл flux_api.json не найден!")

    with open("flux_api.json", "r", encoding="utf-8") as f:
        workflow = json.load(f)

    seed = random.randint(1, 1125899906842624)
    
    # Модификация seed и промптов в узлах ComfyUI
    for node_id, node_data in workflow.items():
        if "inputs" in node_data:
            if "seed" in node_data["inputs"]:
                node_data["inputs"]["seed"] = seed
            if "noise_seed" in node_data["inputs"]:
                node_data["inputs"]["noise_seed"] = seed

    res = queue_prompt(workflow)
    if not res or "prompt_id" not in res:
        raise RuntimeError("Не удалось поставить задачу Flux в очередь ComfyUI.")

    prompt_id = res["prompt_id"]
    history = wait_for_completion(prompt_id)

    outputs = history.get("outputs", {})
    for node_id, node_output in outputs.items():
        if "images" in node_output and len(node_output["images"]) > 0:
            img_info = node_output["images"][0]
            save_path = os.path.join(TEMP_DIR, "flux_base.png")
            download_file_from_comfy(
                img_info["filename"], 
                img_info.get("subfolder", ""), 
                img_info.get("type", "output"), 
                save_path
            )
            return save_path

    raise FileNotFoundError("❌ Итоговое изображение Flux не найдено в ответе ComfyUI.")

def generate_wan_video(image_path):
    """Анимация изображения через Wan2.1 Image-to-Video API."""
    print("🎬 [Шаг 2.2] Анимация кадра через Wan 2.1 I2V...")

    if not os.path.exists("wan_i2v_api.json"):
        print("⚠️ wan_i2v_api.json не найден. Пропускаем I2V и используем статичное фото.")
        return None

    with open("wan_i2v_api.json", "r", encoding="utf-8") as f:
        workflow = json.load(f)

    seed = random.randint(1, 1125899906842624)

    for node_id, node_data in workflow.items():
        if "inputs" in node_data:
            if "seed" in node_data["inputs"]:
                node_data["inputs"]["seed"] = seed
            if "image" in node_data["inputs"] and node_data.get("class_type") == "LoadImage":
                node_data["inputs"]["image"] = os.path.abspath(image_path)

    res = queue_prompt(workflow)
    if not res or "prompt_id" not in res:
        print("⚠️ Ошибка запуска Wan I2V. Испольуем статичный кадр.")
        return None

    prompt_id = res["prompt_id"]
    try:
        history = wait_for_completion(prompt_id, timeout=900)
    except Exception as e:
        print(f"⚠️ Ошибка выполнения Wan I2V ({e}). Переходим на статичный кадр.")
        return None

    outputs = history.get("outputs", {})
    for node_id, node_output in outputs.items():
        if "gifs" in node_output and len(node_output["gifs"]) > 0:
            video_info = node_output["gifs"][0]
            save_path = os.path.join(TEMP_DIR, "wan_animated.mp4")
            download_file_from_comfy(
                video_info["filename"], 
                video_info.get("subfolder", ""), 
                video_info.get("type", "output"), 
                save_path
            )
            return save_path
        if "images" in node_output and len(node_output["images"]) > 0:
            # Для нод, сохраняющих MP4 через SaveAnimatedWEBP / VHS
            video_info = node_output["images"][0]
            if video_info["filename"].endswith(".mp4"):
                save_path = os.path.join(TEMP_DIR, "wan_animated.mp4")
                download_file_from_comfy(
                    video_info["filename"], 
                    video_info.get("subfolder", ""), 
                    video_info.get("type", "output"), 
                    save_path
                )
                return save_path

    return None

# ==========================================
#  ОТРИСОВКА ОВЕРЛЕЕВ И ТЕКСТА (PIL)
# ==========================================
def get_font(font_name, size):
    """Безопасная загрузка шрифта."""
    font_path = os.path.join(FONTS_DIR, font_name)
    if os.path.exists(font_path):
        try:
            return ImageFont.truetype(font_path, size)
        except Exception:
            pass
    try:
        return ImageFont.truetype(DEFAULT_FONT_NAME, size)
    except Exception:
        return ImageFont.load_default()

def wrap_text(text, font, max_width, draw):
    """Разбиение текста на строки по ширине."""
    words = text.split()
    lines = []
    current_line = []

    for word in words:
        test_line = ' '.join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]

    if current_line:
        lines.append(' '.join(current_line))
    return lines

def render_text_overlay(text, width=1080, height=1920):
    """Создание полупрозрачного оверлея с заголовком и аффирмацией."""
    print("🖌️ Создание графической плашки с текстом...")
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_header = get_font("Caveat-Bold.ttf", 75)
    font_body = get_font("Caveat-Bold.ttf", 65)

    # 1. Заголовок "Аффирмация дня"
    bbox_h = draw.textbbox((0, 0), HEADER_TEXT, font=font_header)
    w_h = bbox_h[2] - bbox_h[0]
    draw.text(((width - w_h) // 2, 240), HEADER_TEXT, font=font_header, fill=(255, 255, 255, 240))

    # 2. Форматирование текста
    max_text_width = width - 180
    lines = wrap_text(text, font_body, max_text_width, draw)

    line_heights = []
    for line in lines:
        b = draw.textbbox((0, 0), line, font=font_body)
        line_heights.append(b[3] - b[1])

    line_spacing = 22
    total_text_height = sum(line_heights) + (len(lines) - 1) * line_spacing
    
    center_y = height // 2
    start_y = center_y - (total_text_height // 2)

    # 3. Рисование размытой подложки (плашки)
    padding_x = 50
    padding_y = 45
    box_rect = [
        60, 
        start_y - padding_y, 
        width - 60, 
        start_y + total_text_height + padding_y
    ]

    # Слой тени и затемнения
    overlay_box = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    box_draw = ImageDraw.Draw(overlay_box)
    box_draw.rounded_rectangle(box_rect, radius=30, fill=(0, 0, 0, 150))
    
    # Легкое размытие краев плашки
    overlay_box = overlay_box.filter(ImageFilter.GaussianBlur(3))
    img = Image.alpha_composite(img, overlay_box)
    draw = ImageDraw.Draw(img)

    # 4. Вывод текста аффирмации
    current_y = start_y
    for i, line in enumerate(lines):
        b = draw.textbbox((0, 0), line, font=font_body)
        w_l = b[2] - b[0]
        x_pos = (width - w_l) // 2

        # Тень текста
        draw.text((x_pos + 2, current_y + 2), line, font=font_body, fill=(0, 0, 0, 180))
        # Основной белый текст
        draw.text((x_pos, current_y), line, font=font_body, fill=(255, 255, 255, 255))

        current_y += line_heights[i] + line_spacing

    overlay_path = os.path.join(TEMP_DIR, "overlay.png")
    img.save(overlay_path)
    return overlay_path

# ==========================================
#  СБОРКА ЗВУКОВОЙ ДОРОЖКИ (РЕЧЬ + МУЗЫКА)
# ==========================================
def prepare_audio_track(voice_path, target_duration):
    """Сведение голосового файла с фоновой музыкой."""
    voice_clip = AudioFileClip(voice_path)

    music_files = glob.glob(os.path.join(MUSIC_DIR, "*.mp3")) + glob.glob(os.path.join(MUSIC_DIR, "*.wav"))
    
    if not music_files:
        print("🎵 Фоновая музыка в assets/music/ не найдена. Используем только голос.")
        return voice_clip, target_duration

    selected_music = random.choice(music_files)
    print(f"🎵 Подключаем фоновую музыку: {os.path.basename(selected_music)}")

    bg_music = AudioFileClip(selected_music)
    
    # Зацикливание или обрезка музыки
    if bg_music.duration < target_duration:
        loops_count = int(target_duration // bg_music.duration) + 1
        bg_music = afx.audio_loop(bg_music, nloops=loops_count)

    bg_music = bg_music.subclip(0, target_duration)
    # Уменьшаем громкость фоновой музыки до 15%
    bg_music = bg_music.volumex(0.15)
    
    # Плавное затухание в конце
    bg_music = afx.audio_fadeout(bg_music, 1.5)

    final_audio = CompositeAudioClip([voice_clip, bg_music])
    return final_audio, target_duration

# ==========================================
#  ОСНОВНОЙ МОНТАЖ (MOVIEPY)
# ==========================================
def assemble_final_video():
    """Финальный монтаж видео ряда, текста и звука."""
    meta_path = os.path.join(TEMP_DIR, "metadata.json")
    if not os.path.exists(meta_path):
        raise FileNotFoundError("❌ Файл temp/metadata.json не найден. Запустите сначала 01_get_and_process_affirmation.py!")

    with open(meta_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    affirmation_text = metadata.get("affirmation", "")
    voice_path = os.path.join(TEMP_DIR, "voice.mp3")

    if not os.path.exists(voice_path):
        raise FileNotFoundError(f"❌ Голосовой файл {voice_path} не найден.")

    voice_clip = AudioFileClip(voice_path)
    total_duration = voice_clip.duration + 1.5  # Небольшая пауза в конце

    # 1. Получение фонового изображения
    bg_image_path = os.path.join(TEMP_DIR, "flux_base.png")
    if not os.path.exists(bg_image_path):
        bg_image_path = generate_flux_image(affirmation_text)

    # 2. Попытка генерации видео через Wan I2V
    animated_video_path = os.path.join(TEMP_DIR, "wan_animated.mp4")
    if not os.path.exists(animated_video_path):
        animated_video_path = generate_wan_video(bg_image_path)

    # 3. Подготовка фонового клипа
    if animated_video_path and os.path.exists(animated_video_path):
        print("🎬 Используем анимированный видеоряд Wan I2V...")
        base_video = VideoFileClip(animated_video_path)
        if base_video.duration < total_duration:
            loops = int(total_duration // base_video.duration) + 1
            base_video = base_video.loop(n=loops)
        bg_clip = base_video.subclip(0, total_duration).resize((1080, 1920))
    else:
        print("🖼️ Используем статичный фоновый кадр Flux...")
        bg_clip = ImageClip(bg_image_path).set_duration(total_duration).resize((1080, 1920))

    # 4. Создание текстового слоя
    overlay_path = render_text_overlay(affirmation_text)
    txt_clip = ImageClip(overlay_path).set_duration(total_duration)

    # 5. Сведение звука
    final_audio, _ = prepare_audio_track(voice_path, total_duration)

    # 6. Финальное композиционирование
    video = CompositeVideoClip([bg_clip, txt_clip])
    video = video.set_audio(final_audio)

    timestamp = int(time.time())
    output_filename = f"shorts_{timestamp}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)

    print(f"⚙️ Рендеринг итогового файлового видео в {output_path}...")
    video.write_videofile(
        output_path,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        threads=4,
        logger=None
    )

    print(f"🎉 [2/3] Рендеринг успешно завершен: {output_path}\n")

def main():
    print("🚀 [2/3] Старт процесса генерации и визуального рендеринга...")
    if not check_comfyui_connection():
        print(f"⚠️ Внимание: Сервер ComfyUI ({COMFYUI_SERVER}) недоступен!")
        print("Убедитесь, что ComfyUI запущен, прежде чем продолжить.")
    
    assemble_final_video()

if __name__ == "__main__":
    main()