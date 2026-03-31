import os
import csv
import logging
import pandas as pd
import time
from telethon.sync import TelegramClient
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime,timezone, timedelta
from datetime import tzinfo
from zoneinfo import ZoneInfo
from .logger_config import get_logger

logger = get_logger(__name__)

def get_telegram_config():
    """Загружает конфиг из .env и возвращает словарь параметров."""
    load_dotenv()
    return {
        "api_id": int(os.getenv('API_ID')),
        "api_hash": os.getenv('API_HASH'),
        "phone": os.getenv('PHONE'),
        "proxy": {
            "proxy_type": os.getenv('PROXY_TYPE'),
            "addr": os.getenv('PROXY_ADDR'),
            "port": int(os.getenv('PROXY_PORT')),
            "username": os.getenv('PROXY_USERNAME'),
            "password": os.getenv('PROXY_PASSWORD'),
            "rdns": True
        }
    }

def create_client(config):
    """Создает экземпляр TelegramClient."""
    return TelegramClient(
        config["phone"], config["api_id"], config["api_hash"],
        proxy=config["proxy"], 
        system_lang_code="ru_RU", timeout=20, 
        connection_retries=10, retry_delay=10
    )

def get_date_limits(date_start, date_end):
    """Вычисляет границы временного диапазона."""
    ekb_tz = ZoneInfo("Asia/Yekaterinburg")
    if isinstance(date_start, str):
        date_start = pd.to_datetime(date_start)
        if date_start.tzinfo is None: date_start = date_start.tz_localize('UTC')

    if isinstance(date_end, str):
        date_end = pd.to_datetime(date_end)
        if date_end.tzinfo is None: date_end = date_end.tz_localize('UTC')

    return date_start, date_end

def resolve_entity(client, channel_info, dialogs_by_name):
    """Находит entity канала по username или имени."""
    username = channel_info.get('username')
    name = channel_info.get('name')

    if username:
        return client.get_entity(username)
    
    if name:
        entity = dialogs_by_name.get(name)
        if not entity:
            raise ValueError(f"Канал '{name}' не найден в подписках.")
        return entity
    
    raise ValueError("У канала нет ни username, ни name.")

def process_message(message, entity, channel_name, tz):
    """Превращает объект Message в словарь с данными."""
    if not message.text:
        return None
    local_time = message.date.astimezone(tz)
    chat_id_str = str(entity.id).replace('-100', '')
    link = f"https://t.me/c/{chat_id_str}/{message.id}"

    return {
        "date": local_time.strftime("%Y-%m-%d %H:%M:%S"),
        "channel": channel_name,
        "link": link,
        "text": message.text,
    }

def fetch_messages_from_channel(client, entity, channel_name, date_start, date_end, tz):
    """Скачивает и парсит сообщения из одного канала."""
    messages_data = []
    count = 0
    for message in client.iter_messages(entity, offset_date=date_end):
        if message.date < date_start:
            break
        
        msg_dict = process_message(message, entity, channel_name, tz)
        if msg_dict:
            messages_data.append(msg_dict)
            count += 1
            
    logger.info(f"Собрано постов: {count} из '{channel_name}'")
    return messages_data

def parse_telegram_data(target_channels=None, date_start=None, date_end=None, time_zone=ZoneInfo("Asia/Yekaterinburg")):

    config = get_telegram_config()
    client = create_client(config)
    date_start, date_end = get_date_limits(date_start, date_end)

    if not target_channels:
        logger.error("The target channel list is empty")
        return pd.DataFrame()
    
    data = []

    with client:
        client.start()
        dialogs_by_name = {}
        needs_dialogs = any(not ch.get('username') for ch in target_channels)
        if needs_dialogs:
            logger.info("Загрузка диалогов...")
            dialogs_by_name = get_dialogs_dict(client)
        for channel_info in target_channels:
            try:
                entity = resolve_entity(client, channel_info, dialogs_by_name)
                channel_data = fetch_messages_from_channel(client, entity, channel_info['name'], date_start, date_end, time_zone)
                data.extend(channel_data)
            except Exception as e:
                logger.exception(f"Ошибка при обработке канала {channel_info.get('name')}: {e}")
    
    df = pd.DataFrame(data)
    return df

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
        return [None, None]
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
        logger.error(f"Ошибка при загрузке {url}: {e}")
        return [None, None]
