import os
import csv
import datetime
import logging
from telethon.sync import TelegramClient
from dotenv import load_dotenv

load_dotenv()

api_id = int(os.getenv('API_ID'))
api_hash = os.getenv('API_HASH')
phone = os.getenv('PHONE')

# Пути к файлам и папкам
DATA_DIR = "data"
MEDIA_DIR = os.path.join(DATA_DIR, "media")
CHANNELS_CSV = os.path.join(DATA_DIR, "channels.csv")
OUTPUT_CSV = os.path.join(DATA_DIR, "posts_last_24h.csv")
LOG_FILE = os.path.join(DATA_DIR, "parsing.log")

# Создаем папку для медиа, если её нет
os.makedirs(MEDIA_DIR, exist_ok=True)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ОТКЛЮЧАЕМ технический спам от Telethon (оставляем только ошибки)
logging.getLogger('telethon').setLevel(logging.WARNING)

client = TelegramClient(phone, api_id, api_hash, system_lang_code="ru_RU")

def load_channels_from_csv(filepath):
    channels = []
    # Если путь указан без папки data (как в вашем прошлом коде), пробуем найти его в текущей директории
    if not os.path.exists(filepath):
        alt_filepath = "channels.csv"
        if os.path.exists(alt_filepath):
            filepath = alt_filepath
        else:
            logger.error(f"Файл {filepath} не найден. Создайте его.")
            return channels
    
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f, delimiter=',')
        for row in reader:
            channels.append({
                'name': row.get('name', '').strip(),
                'username': row.get('username', '').strip()
            })
    return channels

def main():
    client.start()
    
    target_channels = load_channels_from_csv(CHANNELS_CSV)
    if not target_channels:
        logger.warning("Список каналов пуст или файл не найден. Остановка работы.")
        return

    one_day_ago = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)
    all_messages_data = []

    logger.info("Загрузка списка всех ваших диалогов для поиска каналов без ссылок...")
    dialogs = client.get_dialogs()
    dialogs_by_name = {dialog.name: dialog.entity for dialog in dialogs}
    logger.info(f"Загружено {len(dialogs_by_name)} диалогов.")

    logger.info(f"Начинаем парсинг. В списке {len(target_channels)} каналов.")

    for channel_info in target_channels:
        channel_name = channel_info['name']
        channel_username = channel_info['username']
        
        if not channel_username and not channel_name:
            logger.warning("Пропуск: У канала нет ни name, ни username в CSV.")
            continue
            
        logger.info(f"Обработка канала: {channel_name}")
        
        try:
            # 1. Поиск канала (по username или по name)
            if channel_username:
                entity = client.get_entity(channel_username)
            else:
                entity = dialogs_by_name.get(channel_name)
                if not entity:
                    raise ValueError(f"Название '{channel_name}' не найдено среди ваших подписок.")
            
            count = 0
            
            # 2. Перебор сообщений
            for message in client.iter_messages(entity):
                if message.date < one_day_ago:
                    break
                
                # Берем сообщение, если есть текст ИЛИ медиа
                if message.text or message.media:
                    msg_link = f"https://t.me/c/{str(entity.id).replace('-100', '')}/{message.id}"
                    
                    media_path = ""
                    # 3. Скачивание медиа
                    if message.media:
                        file_prefix = f"{entity.id}_{message.id}"
                        logger.info(f"  Скачивание медиа для поста {message.id}...")
                        downloaded_file = client.download_media(
                            message, 
                            file=os.path.join(MEDIA_DIR, file_prefix)
                        )
                        if downloaded_file:
                            media_path = downloaded_file
                    
                    text = message.text if message.text else ""
                    
                    all_messages_data.append([
                        message.date.strftime("%Y-%m-%d %H:%M:%S"),
                        channel_name, 
                        msg_link,
                        text,
                        media_path,
                        message.grouped_id
                    ])
                    count += 1
                    
            logger.info(f"Собрано постов: {count} из канала '{channel_name}'")
            
        except ValueError as ve:
            logger.error(f"Не удалось найти канал '{channel_name}': {ve}")
        except Exception as e:
            logger.exception(f"Непредвиденная ошибка при обработке канала '{channel_name}': {e}")

    # 4. Сохранение результатов
    logger.info(f"Всего собрано записей: {len(all_messages_data)}. Сохраняем в {OUTPUT_CSV}...")
    try:
        with open(OUTPUT_CSV, "w", encoding="UTF-8", newline='') as f:
            writer = csv.writer(f, delimiter=",")
            writer.writerow(["Date", "Channel", "Link", "Text", "Media_Path", "Grouped_ID"])
            for row in all_messages_data:
                writer.writerow(row)
        logger.info("Парсинг и сохранение успешно завершены!")
    except Exception as e:
        logger.exception(f"Ошибка при сохранении файла {OUTPUT_CSV}: {e}")

if __name__ == "__main__":
    main()
