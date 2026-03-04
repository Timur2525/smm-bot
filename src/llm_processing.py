import os
import json
import time
import logging
import pandas as pd
from tqdm import tqdm
import litellm
from dotenv import load_dotenv

def setup_llm_logger(log_file):
    """Настраивает логгер для модуля LLM."""
    logger = logging.getLogger("llm_generation")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

        # Пишем всё в файл
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)

        # Выводим в консоль только ошибки
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.WARNING) 
        console_handler.setFormatter(formatter)

        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
    return logger

def generate_posts_with_llm(df, prompt_file='input/prompt.txt', topics_file='input/topics.txt', log_file='logs/generation.log', save_backup_csv=False):
    """
    Принимает DataFrame с постами, отправляет их в LLM и возвращает 
    новый DataFrame с сгенерированными текстами.
    """
    # 1. Настройка окружения и логгера
    load_dotenv()
    MODEL = os.getenv('MODEL')
    API_KEY = os.getenv('API_KEY')
    BASE_URL = os.getenv('BASE_URL')
    
    logger = setup_llm_logger(log_file)
    logger.info("=== Запуск этапа генерации текстов через LLM ===")

    # Проверка на пустоту
    if df.empty:
        logger.warning("Получен пустой DataFrame. Отправлять в LLM нечего.")
        return pd.DataFrame()

    # 2. Загрузка промптов
    try:
        with open(prompt_file, encoding='utf-8') as file:
            prompt = file.read()
        with open(topics_file, encoding='utf-8') as file:
            topics = file.read()
    except FileNotFoundError as e:
        logger.error(f"Критическая ошибка: не найден файл промпта или тем ({e})")
        return df

    # 3. Внутренняя функция для обработки одного поста
    def analyze_post(post_text):
        if pd.isna(post_text) or not str(post_text).strip():
            return {"summary": "", "var1": "", "var2": "", "var3": ""}

        messages = [{"content": f"{prompt} \n\nТекст поста:\n{post_text} \n\nТемы:\n{topics}", "role": "user"}]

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

            #print(content)
            if content == 'FALSE':
                return {
                    "topics": "Пост не подходит",
                    "summary": "Пост не подходит",
                    "sources": "Пост не подходит",
                    "var1": "Пост не подходит",
                    "var2": "Пост не подходит",
                    "var3": "Пост не подходит"
                }
            if content.startswith('```json'):
                content = content[7:]
            if content.startswith('```'):
                content = content[3:]
            if content.endswith('```'):
                content = content[:-3]

            data = json.loads(content.strip())
            return {
                "topics": data.get("topics", ""),
                "summary": data.get("summary", ""),
                "sources": data.get("sources", ""),
                "var1": data.get("var1", ""),
                "var2": data.get("var2", ""),
                "var3": data.get("var3", "")
            }

        except Exception as e:
            logger.error(f"Ошибка при обработке поста: {e}")
            return {
                "topics": "Ошибка генерации",
                "summary": "Ошибка генерации",
                "sources": "Ошибка генерации",
                "var1": "Ошибка генерации",
                "var2": "Ошибка генерации",
                "var3": "Ошибка генерации"
            }

    # 4. Применение функции ко всем текстам в DataFrame
    tqdm.pandas(desc="Генерация текстов")
    llm_results = df['Text'].progress_apply(analyze_post)
    
    # 5. Сборка итогового DataFrame
    final_df = pd.DataFrame(llm_results.tolist())

    final_df = df.join(final_df)

    logger.info("Генерация текстов успешно завершена.")

    # 6. Cохранение
    if save_backup_csv:
        output_filename = 'data/generated_posts.csv'
        final_df.to_csv(output_filename, index=False, encoding='utf-8')
        logger.info(f"Резервная копия сохранена в файл: {output_filename}")

    return final_df
