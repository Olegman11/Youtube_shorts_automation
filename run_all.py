import subprocess
import sys
import os

def run_script(script_name):
    print(f"\n==========================================")
    print(f"🚀 Запуск скрипта: {script_name}")
    print(f"==========================================\n")
    
    # Запускаем скрипт и передаем вывод прямо в консоль
    result = subprocess.run([sys.executable, script_name])
    
    if result.returncode != 0:
        print(f"\n❌ Ошибка при выполнении {script_name}! Останавливаем автозапуск.")
        sys.exit(1)

if __name__ == "__main__":
    print("==========================================")
    print("   🤖 АВТОМАТИЧЕСКИЙ ГЕНЕРАТОР SHORTS    ")
    print("==========================================")

    # ШАГ 1: Текст и Озвучка
    print("\n---> ШАГ 1/3: Анализ трендов, генерация текста и TTS <---")
    run_script("01_get_and_process_affirmation.py")

    # ШАГ 2: Генерация FLUX + Wan2.1 + Рендер
    print("\n---> ШАГ 2/3: Генерация фона в FLUX и монтаж Shorts <---")
    run_script("02_render_video.py")

    # ШАГ 3: Загрузка на YouTube
    print("\n---> ШАГ 3/3: Публикация на YouTube <---")
    # Раскомментируйте, когда будете готовы публиковать
    run_script("03_upload_youtube.py")

    print("\n🎉 ПОЛНЫЙ ЦИКЛ ЗАВЕРШЕН!")