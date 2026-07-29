import os
import glob
import json
import time
import shutil
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# ==========================================
#  НАСТРОЙКИ И ПУТИ
# ==========================================
PRIMARY_DIR = r"C:\Affirmations"
FALLBACK_DIR = "output"
ARCHIVE_DIR = os.path.join(PRIMARY_DIR, "published")

CLIENT_SECRETS_FILE = "client_secret.json"
TOKEN_FILE = "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

# Расширенный список тегов для алгоритмов YouTube
YOUTUBE_TAGS = [
    "shorts", "аффирмации", "аффирмация дня", "инесса", "медитация", 
    "мантра", "сила мысли", "позитивное мышление", "саморазвитие", 
    "осознанность", "счастье", "богатство", "любовь", "вселенная", 
    "вдохновение", "психология", "благополучие", "affirmations", "meditation"
]

# ==========================================
#  1. НАДЁЖНЫЙ ПОИСК САМОГО СВЕЖЕГО ВИДЕО
# ==========================================
def get_latest_video():
    """Ищет самое свежее видео в C:\\Affirmations или в папке output."""
    files = []
    
    if os.path.exists(PRIMARY_DIR):
        files.extend([f for f in glob.glob(os.path.join(PRIMARY_DIR, "*.mp4")) if os.path.isfile(f)])
        
    if not files and os.path.exists(FALLBACK_DIR):
        files.extend([f for f in glob.glob(os.path.join(FALLBACK_DIR, "*.mp4")) if os.path.isfile(f)])

    if not files:
        return None

    return max(files, key=os.path.getmtime)

# ==========================================
#  2. АВТОРИЗАЦИЯ YOUTUBE API
# ==========================================
def get_youtube_service():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CLIENT_SECRETS_FILE):
                raise FileNotFoundError(f"❌ Не найден файл {CLIENT_SECRETS_FILE}! Положите его рядом со скриптом.")
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)

# ==========================================
#  3. ПУБЛИКАЦИЯ
# ==========================================
def upload_to_youtube(video_path):
    print(f"🚀 Подготовка к публикации на YouTube файла: {os.path.basename(video_path)}")
    youtube = get_youtube_service()

    # Достаем текст аффирмации
    affirmation_text = ""
    if os.path.exists("temp/metadata.json"):
        try:
            with open("temp/metadata.json", "r", encoding="utf-8") as f:
                meta = json.load(f)
                affirmation_text = meta.get("affirmation", "")
        except Exception:
            pass

    title = "Аффирмация дня от Инессы ✨ #shorts #аффирмации"
    
    # Формируем расширенное описание с призывом и хэштегами
    call_to_action = (
        "\n\n💞💞💞\n\n"
        "Повторяй эту аффирмацию как можно чаще в течение одного месяца и увидишь результат😊💕\n\n"
        "#аффирмации #медитация #мантра #богатство #радость #жизнь #вселенная "
        "#любовь #психология #счастье #силамысли #позитивноемышление #цитаты "
        "#благополучие #саморазвитие #осознанность #affirmations #meditation #inspiration #намерение #mantra"
    )

    if affirmation_text:
        description = f"{affirmation_text}{call_to_action}"
    else:
        description = f"Аффирмация дня от Инессы. Наполните свой день гармонией и светом! ✨{call_to_action}"

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": YOUTUBE_TAGS,
            "categoryId": "22"  # People & Blogs
        },
        "status": {
            "privacyStatus": "public",
            "selfMade": True
        }
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"⏳ Прогресс загрузки: {int(status.progress() * 100)}%")

    video_id = response.get("id")
    print(f"✅ Видео успешно опубликовано! Ссылка: https://youtube.com/shorts/{video_id}")
    return video_id

# ==========================================
#  4. АРХИВАЦИЯ ПОСЛЕ ПУБЛИКАЦИИ
# ==========================================
def archive_published_video(video_path):
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    filename = os.path.basename(video_path)
    dest_path = os.path.join(ARCHIVE_DIR, filename)
    
    shutil.move(video_path, dest_path)
    print(f"📦 Опубликованный файл убран в архив: {dest_path}")

# ==========================================
#  ТОЧКА ВХОДА
# ==========================================
def main():
    latest_video = get_latest_video()

    if not latest_video:
        print("❌ Ошибка: Не найдено ни одного .mp4 файла для публикации!")
        return

    try:
        upload_to_youtube(latest_video)
        archive_published_video(latest_video)
        print("🎉 [3/3] Загрузка на YouTube завершена!")
    except Exception as e:
        print(f"❌ Ошибка во время загрузки на YouTube: {e}")

if __name__ == "__main__":
    main()