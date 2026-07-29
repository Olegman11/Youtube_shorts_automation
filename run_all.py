import subprocess
import sys

def run_script(script_name):
    print(f"\n==========================================")
    print(f"▶️ Запуск скрипта: {script_name}")
    print(f"==========================================")
    result = subprocess.run([sys.executable, script_name])
    if result.returncode != 0:
        print(f"❌ Ошибка при выполнении {script_name}! Остановка конвейера.")
        sys.exit(result.returncode)

if __name__ == "__main__":
    run_script("01_get_and_process_affirmation.py")
    run_script("02_render_video.py")
    run_script("03_upload_youtube.py")
    print("\n🏆 Все этапы автоматизации успешно пройдены!")