import os
import sys
import json
import time
import shutil
import socket
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

# ==========================================
#  НАСТРОЙКИ И КОНСТАНТЫ
# ==========================================
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CLIENT_SECRET_FILE = "client_secret.json"
TOKEN_FILE = "token.json"

OUTPUT_DIR = "output"
PUBLISHED_DIR = "published"
TEMP_DIR = "temp"

os.makedirs(PUBLISHED_DIR, exist_ok=True)

# ==========================================
#  АВТОРИЗАЦИЯ YOUTUBE API (OAUTH2)
# ==========================================
def get_authenticated_service():
    """Получение авторизованного клиента YouTube API."""
    creds = None
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception as e:
            print(f"⚠️ Ошибка чтения token.json: {e}")

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("🔄 Обновление токена доступа Google...")
            try:
                creds.refresh(Request())
            except Exception:
                print("⚠️ Не удалось обновить токен. Запуск авторизации через браузер...")
                flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
                creds = flow.run_local_server(port=0)
        else:
            if not os.path.exists(CLIENT_SECRET_FILE):
                raise FileNotFoundError(
                    f"❌ Файл {CLIENT_SECRET_FILE} не найден!\n"
                    "Загрузите client_secret.json из Google Cloud Console."
                )
            print("🔑 Авторизация в приложении YouTube...")
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)

# ==========================================
#  ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ==========================================
def load_metadata():
    """Загрузка метаданных текущей аффирмации."""
    meta_path = os.path.join(TEMP_DIR, "metadata.json")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def find_latest_video():
    """Поиск не опубликованного MP4 файла в папке output/."""
    if not os.path.exists(OUTPUT_DIR):
        return None
    files = [os.path.join(OUTPUT_DIR, f) for f in os.listdir(OUTPUT_DIR) if f.endswith(".mp4")]
    if not files:
        return None
    files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
    return files[0]

# ==========================================
#  ПРОЦЕСС ЗАГРУЗКИ И ПУБЛИКАЦИИ
# ==========================================
def upload_video_to_youtube():
    print("🚀 [3/3] Старт процесса публикации на YouTube Shorts...")

    video_path = find_latest_video()
    if not video_path:
        print("⚠️ Видеофайлы для выгрузки в папке output/ не найдены.")
        return

    video_filename = os.path.basename(video_path)
    print(f"📹 Выбран файл для публикации: {video_filename}")

    metadata = load_metadata()
    affirmation_text = metadata.get("affirmation", "Ежедневная аффирмация для гармонии и успеха")

    # Формирование заголовка и тегов
    title = "Аффирмация дня ✨ #shorts #аффирмации"
    description = (
        f"{affirmation_text}\n\n"
        "Слушайте эту аффирмацию каждый день, чтобы настроиться на успех, гармонию и внутренний покой.\n\n"
        "#аффирмации #shorts #накаждыйдень #гармония #психология #позитивныйнастрой #успех"
    )
    tags = ["аффирмации", "shorts", "аффирмация дня", "психология", "саморазвитие", "гармония", "медитация"]

    try:
        youtube = get_authenticated_service()
    except Exception as e:
        print(f"❌ Ошибка авторизации YouTube API: {e}")
        return

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
            "categoryId": "22"  # Категория: People & Blogs
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }

    # Загрузка чанками по 4 МБ для стабильности соединения
    media = MediaFileUpload(video_path, chunksize=4 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    print(f"📤 Отправка файла {video_filename} на сервера YouTube...")
    response = None
    retry_count = 0
    max_retries = 5

    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                print(f"⏳ Прогресс загрузки: {int(status.progress() * 100)}%")
        except (HttpError, socket.error, Exception) as error:
            retry_count += 1
            if retry_count > max_retries:
                print(f"❌ Критическая ошибка сети после {max_retries} попыток: {error}")
                return
            print(f"⚠️ Ошибка сети ({error}). Повторная попытка {retry_count}/{max_retries} через 5 секунд...")
            time.sleep(5)

    video_id = response.get("id")
    print(f"\n🎉 Видео успешно опубликовано!")
    print(f"🔗 Ссылка на YouTube Shorts: https://youtube.com/shorts/{video_id}")

    # Перемещение видео в архив
    archived_filename = f"published_{int(time.time())}_{video_filename}"
    archived_path = os.path.join(PUBLISHED_DIR, archived_filename)
    shutil.move(video_path, archived_path)
    print(f"📦 Файл перемещен в архив: {archived_path}\n")

if __name__ == "__main__":
    upload_video_to_youtube()