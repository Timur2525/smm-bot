import os
import json
import time
import logging
from datetime import datetime
from telethon.sync import TelegramClient
from telethon.errors import FloodWaitError
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)
logging.getLogger('telethon').setLevel(logging.WARNING)

load_dotenv()
api_id = int(os.getenv('API_ID'))
api_hash = os.getenv('API_HASH')
phone = os.getenv('PHONE')

# --- НАСТРОЙКИ ---
SOURCE_CHANNEL = 'ТЕСТ2'
TARGET_CHANNEL = 'ТЕСТ'       
STATE_FILE = 'last_id.txt'

EXPORT_DIR = 'export'
MEDIA_DIR = os.path.join(EXPORT_DIR, 'media')
JSON_FILE = os.path.join(EXPORT_DIR, 'messages.json')
os.makedirs(MEDIA_DIR, exist_ok=True)

def get_last_id():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r') as f:
            content = f.read().strip()
            if content.isdigit():
                return int(content)
    return 0 

def save_last_id(message_id):
    with open(STATE_FILE, 'w') as f:
        f.write(str(message_id))

def get_channel_entity(client, identifier, dialogs_dict):
    try:
        return client.get_entity(identifier)
    except ValueError:
        entity = dialogs_dict.get(identifier)
        if entity:
            return entity
        raise ValueError(f"Канал '{identifier}' не найден.")

def save_to_json(message_data):
    """Добавляет информацию о сообщении в JSON файл в стиле Telegram Export."""
    if not os.path.exists(JSON_FILE):
        with open(JSON_FILE, 'w', encoding='utf-8') as f:
            json.dump({"name": SOURCE_CHANNEL, "messages": []}, f, ensure_ascii=False, indent=4)
    with open(JSON_FILE, 'r', encoding='utf-8') as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            data = {"name": SOURCE_CHANNEL, "messages": []}
    data["messages"].append(message_data)
    with open(JSON_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def main():
    client = TelegramClient(phone, api_id, api_hash, system_lang_code="ru_RU")
    client.start()
    
    logger.info("Загрузка диалогов...")
    dialogs = client.get_dialogs()
    dialogs_by_name = {dialog.name: dialog.entity for dialog in dialogs}

    last_id = get_last_id()
    
    try:
        source_entity = get_channel_entity(client, SOURCE_CHANNEL, dialogs_by_name)
        target_entity = get_channel_entity(client, TARGET_CHANNEL, dialogs_by_name)
        
        logger.info(f"Начинаем копирование (от своего имени) после ID: {last_id}")
        
        count = 0
        
        for message in client.iter_messages(source_entity, reverse=True, min_id=last_id):
            if message.action:
                save_last_id(message.id)
                continue
            if not message.text and not message.media:
                save_last_id(message.id)
                continue

            try:
                logger.info(f"Обработка сообщения ID {message.id}...")
                
                text = message.text if message.text else ""
                media_path = ""
                
                # 1. СКАЧИВАНИЕ МЕДИА
                if message.media:
                    file_name = f"message_{message.id}"
                    logger.info(f"  Скачивание медиа...")
                    downloaded_file = client.download_media(
                        message, 
                        file=os.path.join(MEDIA_DIR, file_name)
                    )
                    if downloaded_file:
                        media_path = downloaded_file.replace("\\", "/") 

                # 2. СОХРАНЕНИЕ В JSON
                msg_data = {
                    "id": message.id,
                    "date": message.date.isoformat(),
                    "text": text,
                    "media_path": media_path,
                    "grouped_id": message.grouped_id
                }
                save_to_json(msg_data)
                try:
                    if media_path:
                        if len(text) > 1024:
                            client.send_file(target_entity, file=media_path)
                            client.send_message(target_entity, text)
                        else:
                            client.send_file(target_entity, file=media_path, caption=text)
                    elif text:
                        client.send_message(target_entity, text)
                        
                except FloodWaitError as e:
                    logger.warning(f"Сработал лимит Telegram. Спим {e.seconds} секунд...")
                    time.sleep(e.seconds + 2) 
                    if media_path:
                        if len(text) > 1024:
                            client.send_file(target_entity, file=media_path)
                            client.send_message(target_entity, text)
                        else:
                            client.send_file(target_entity, file=media_path, caption=text)
                    else:
                        client.send_message(target_entity, text)
                save_last_id(message.id)
                count += 1
                time.sleep(5)
                
            except Exception as inner_e:
                logger.error(f"Ошибка при обработке сообщения {message.id}: {inner_e}")
                
    except Exception as e:
        logger.error(f"Произошла критическая ошибка: {e}")
    finally:
        logger.info(f"Работа завершена. Всего скопировано сообщений: {count}")
        client.disconnect()

if __name__ == "__main__":
    main()
