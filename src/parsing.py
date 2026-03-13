import os
import csv
import datetime
import logging
import pandas as pd
import time
from telethon.sync import TelegramClient
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup
import re

def setup_logger(log_file):
    """Настраивает и возвращает логгер."""
    logger = logging.getLogger("telegram_parser")
    
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        
        # Запись в файл
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # Вывод в консоль
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
        logging.getLogger('telethon').setLevel(logging.WARNING)
        
    return logger

def load_channels_from_csv(filepath, logger):
    """Считывает список каналов из CSV файла."""
    channels = []
    if not os.path.exists(filepath):
        logger.error(f"Файл {filepath} не найден.")
        return channels
    
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f, delimiter=',')
        for row in reader:
            channels.append({
                'name': row.get('name', '').strip(),
                'username': row.get('username', '').strip()
            })
    return channels

def get_dialogs_dict(client):
    """Возвращает словарь {Имя_канала: Объект_канала} для поиска без ссылок."""
    dialogs = client.get_dialogs()
    return {dialog.name: dialog.entity for dialog in dialogs}

def fetch_webpage_text(url):
    """Загружает и парсит веб-страницу"""
    logger = logging.getLogger("web_parser")
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        for element in soup(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        
        text = soup.get_text()
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = ' '.join(chunk for chunk in chunks if chunk)
        
        return text
    except Exception as e:
        logger.error(f"Ошибка при загрузке {url}: {e}")
        return None

def fetch_webpage_html(url):
    """Загружает страницу и возвращает список из двух элементов: HTML код и текст"""
    time.sleep(2)
    if not url or not isinstance(url, str):
        return None
    if not url.startswith('http://') and not url.startswith('https://'):
        url = 'https://' + url
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        html_content = soup.prettify()
        for element in soup(["script", "style", "meta", "noscript", "header", "footer"]):
            element.decompose()
        text_content = soup.get_text(separator=' ', strip=True)
        
        return [html_content, text_content]
    except Exception as e:
        print(f"Ошибка при загрузке {url}: {e}")
        return [None, None]

def parse_telegram_data(target_channels = None, channels_csv="channels.csv", media_dir="media", log_file="logs/parsing.log", hours_back=4, save_backup_csv=False):
    """
    Собирает посты, качает медиа и возвращает pandas DataFrame.
    """
    load_dotenv()
    api_id = int(os.getenv('API_ID'))
    api_hash = os.getenv('API_HASH')
    phone = os.getenv('PHONE')

    os.makedirs(media_dir, exist_ok=True)
    logger = setup_logger(log_file)

    logger.info("=== Запуск модуля парсинга Telegram ===")

    # Загрузка каналов
    if target_channels == None: 
        target_channels = load_channels_from_csv(channels_csv, logger)
        if not target_channels:
            logger.error("Список каналов пуст. Возвращаем пустой DataFrame.")
            return pd.DataFrame()

    # Подключение к Telegram
    client = TelegramClient(phone, api_id, api_hash, system_lang_code="ru_RU")
    client.start()

    logger.info("Загрузка диалогов для поиска каналов без ссылок...")
    dialogs_by_name = get_dialogs_dict(client)
    
    time_limit = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours_back)
    all_messages_data = []

    # Основной цикл парсинга
    for channel_info in target_channels:
        channel_name = channel_info['name']
        channel_username = channel_info['username']
        
        if not channel_username and not channel_name:
            logger.warning("Пропуск: У канала нет ни name, ни username.")
            continue
            
        logger.info(f"Обработка канала: {channel_name}")
        
        try:
            # Поиск канала
            if channel_username:
                entity = client.get_entity(channel_username)
            else:
                entity = dialogs_by_name.get(channel_name)
                if not entity:
                    raise ValueError(f"Название '{channel_name}' не найдено среди подписок.")
            
            count = 0
            
            # Перебор сообщений
            for message in client.iter_messages(entity, offset_date=time_limit, reverse=True):
                
                if message.text or message.media:
                    msg_link = f"https://t.me/c/{str(entity.id).replace('-100', '')}/{message.id}"
                    media_path = "" 
                    
                    '''
                    if message.media:
                        file_prefix = f"{entity.id}_{message.id}"
                        logger.info(f"  Скачивание медиа: {message.id}...")
                        downloaded_file = client.download_media(
                            message, 
                            file=os.path.join(media_dir, file_prefix)
                        )
                        if downloaded_file:
                            media_path = downloaded_file
                    '''
                    
                    text = message.text if message.text else ""
                    if len(text) == 0: continue
                    # Добавляем словарь в список
                    all_messages_data.append({
                        "Date": message.date.strftime("%Y-%m-%d %H:%M:%S"),
                        "Channel": channel_name,
                        "Link": msg_link,
                        "Text": text,
                        #"Media_Path": media_path,
                        #"Grouped_ID": message.grouped_id
                    })
                    count += 1
                    
            logger.info(f"Собрано постов: {count} из '{channel_name}'")
            
        except ValueError as ve:
            logger.error(f"Не найден канал '{channel_name}': {ve}")
        except Exception as e:
            logger.exception(f"Ошибка при обработке '{channel_name}': {e}")

    client.disconnect()

    # Превращаем собранные данные в DataFrame
    df = pd.DataFrame(all_messages_data)
    
    # Если данные пустые, создаем пустой DataFrame с нужными колонками
    if df.empty:
        df = pd.DataFrame(columns=["Date", "Channel", "Link", "Text"])#, "Media_Path", "Grouped_ID"])

    logger.info(f"Парсинг завершен. Итого строк в датафрейме: {len(df)}")

    # Опциональное сохранение (бэкап)
    if save_backup_csv and not df.empty:
        backup_name = "data/posts_backup.csv"
        df.to_csv(backup_name, index=False, encoding='utf-8')
        logger.info(f"Резервная копия сохранена в {backup_name}")

    return df
