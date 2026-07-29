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
#  PATHS & CONFIGURATION
# ==========================================
PRIMARY_DIR = "output"
ARCHIVE_DIR = os.path.join(PRIMARY_DIR, "published")

CLIENT_SECRETS_FILE = "client_secret.json"
TOKEN_FILE = "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

# ==========================================
#  1. FIND LATEST VIDEO
# ==========================================
def get_latest_video():
    """Finds the most recently created video file in the output directory."""
    if not os.path.exists(PRIMARY_DIR):
        return None

    files = [f for f in glob.glob(os.path.join(PRIMARY_DIR, "*.mp4")) if os.path.isfile(f)]
    if not files:
        return None

    return max(files, key=os.path.getmtime)

# ==========================================
#  2. YOUTUBE API AUTHENTICATION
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
                raise FileNotFoundError(f"❌ File {CLIENT_SECRETS_FILE} not found!")
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)

# ==========================================
#  3. UPLOAD TO YOUTUBE SHORTS
# ==========================================
def upload_to_youtube(video_path):
    print(f"🚀 Preparing to upload: {os.path.basename(video_path)}")
    youtube = get_youtube_service()

    # Read text from metadata.json
    quote_text = ""
    if os.path.exists("temp/metadata.json"):
        try:
            with open("temp/metadata.json", "r", encoding="utf-8") as f:
                meta = json.load(f)
                quote_text = meta.get("text", "")
        except Exception:
            pass

    # ВОТ ЭТОТ БЛОК:
    title = "Daily Quote ✨ #shorts #motivation #quotes"
    tags = ["shorts", "quotes", "motivation", "inspiration", "mindset"]
    
    if quote_text:
        description = f"{quote_text}\n\n#quotes #motivation #selfimprovement #wisdom #mindset"
    else:
        description = "Daily inspirational quote. Like and subscribe for more content! ✨\n\n#quotes #motivation #inspiration"

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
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
            print(f"⏳ Upload progress: {int(status.progress() * 100)}%")

    video_id = response.get("id")
    print(f"✅ Video published successfully! Link: https://youtube.com/shorts/{video_id}")
    return video_id

# ==========================================
#  4. MOVE TO ARCHIVE
# ==========================================
def archive_published_video(video_path):
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    filename = os.path.basename(video_path)
    dest_path = os.path.join(ARCHIVE_DIR, filename)
    
    shutil.move(video_path, dest_path)
    print(f"📦 Moved published video to archive: {dest_path}")

# ==========================================
#  MAIN ENTRY POINT
# ==========================================
def main():
    latest_video = get_latest_video()

    if not latest_video:
        print("❌ Error: No .mp4 files found for upload!")
        return

    try:
        upload_to_youtube(latest_video)
        archive_published_video(latest_video)
        print("🎉 Step 3 completed successfully!")
    except Exception as e:
        print(f"❌ Error during YouTube upload: {e}")

if __name__ == "__main__":
    main()