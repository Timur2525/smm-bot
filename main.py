from openai import OpenAI
import litellm
import pandas as pd
import time
import json
import os
from tqdm import tqdm
from dotenv import load_dotenv
import logging

load_dotenv()

MODEL = os.getenv('MODEL')
API_KEY = os.getenv('API_KEY')
BASE_URL = os.getenv('BASE_URL')

INPUT_CSV = 'posts_last_24h.csv'
OUTPUT_CSV = 'final_posts_ready.csv'
LOG_FILE = 'generation.log'


with open('prompt.txt', encoding='utf-8') as file:
    prompt = ''.join([a for a in file])

with open('topics.txt', encoding='utf-8') as file:
    topics = ''.join([a for a in file])

df = pd.read_csv('posts_last_24h.csv', encoding='utf-8')

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Формат логов
formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

# 1. Обработчик для записи в ФАЙЛ (пишем всё: INFO, WARNING, ERROR)
file_handler = logging.FileHandler(LOG_FILE, encoding='utf-8')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(formatter)

# 2. Обработчик для вывода в КОНСОЛЬ (пишем только WARNING и ERROR, чтобы не ломать полосу tqdm)
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.WARNING) 
console_handler.setFormatter(formatter)

logger.addHandler(file_handler)
logger.addHandler(console_handler)

def analyze_post(post):
    """
    Отправляет текст поста в LLM и ожидает JSON-ответ.
    Возвращает словарь с кратким описанием и тремя вариантами.
    """
    messages = [{ "content": prompt + " " + str(post) + " " + topics,"role": "user"}]
    try:
        time.sleep(4.05)
        response = litellm.completion(
                    model=MODEL,
                    messages=messages,
                    base_url=BASE_URL,
                    extra_body={"reasoning_effort": "low"},
                    api_key=API_KEY
        )
        
        content = response['choices'][0]['message']['content'].strip()
        print(content)
        if content.startswith('```json'):
            content = content[7:]
        if content.startswith('```'):
            content = content[3:]
        if content.endswith('```'):
            content = content[:-3]
        
        data = json.loads(content.strip())
        
        return {
            "summary": data.get("summary", ""),
            "var1": data.get("var1", ""),
            "var2": data.get("var2", ""),
            "var3": data.get("var3", "")
        }

    except Exception as e:
        print(f"\n[Ошибка] Не удалось обработать пост: {e}")
        return {
            "summary": "Ошибка генерации",
            "var1": "Ошибка генерации",
            "var2": "Ошибка генерации",
            "var3": "Ошибка генерации"
        }

print("Загрузка постов...")
df = pd.read_csv('posts_last_24h.csv', encoding='utf-8')

tqdm.pandas(desc="Генерация текстов через LLM")
llm_results = df['Text'].progress_apply(analyze_post)
llm_df = pd.DataFrame(llm_results.tolist())

final_df = pd.DataFrame({
    'Дата': df['Date'],
    'Канал': df['Channel'],
    'Ссылка на оригинал': df['Link'],
    'Краткое описание': llm_df['summary'],
    'Вариант 1': llm_df['var1'],
    'Вариант 2': llm_df['var2'],
    'Вариант 3': llm_df['var3']
})

print("\nФрагмент итоговой таблицы:")
print(final_df.head(3))

output_filename = 'final_posts_ready.csv'
final_df.to_csv(output_filename, index=False, encoding='utf-8')
print(f"\nГотово! Результат сохранен в файл: {output_filename}")