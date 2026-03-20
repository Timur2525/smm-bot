import os
import json
import time
import logging
import pandas as pd
from pandas import json_normalize
from tqdm import tqdm
import litellm
from dotenv import load_dotenv
from src.parsing import fetch_webpage_html
from src.parsing import fetch_webpage_text
from ratelimit import limits, sleep_and_retry
from typing import Optional, Dict, Any
from tenacity import retry, stop_after_attempt, wait_exponential

def setup_llm_logger(log_file):
    """Настраивает логгер для модуля LLM."""
    logger = logging.getLogger("llm_generation")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)

        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.WARNING) 
        console_handler.setFormatter(formatter)

        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
    return logger

logger = logging.getLogger(__name__)

class LLM_client:
    def __init__(self, model: str, api_key: str, base_url: str, default_params: Optional[Dict[str, Any]], limit: int = 15):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url
        self.default_params = default_params
        self.limit = limit

    @sleep_and_retry
    @limits(calls=14, period=60)
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=60))
    def call(self, user_prompt: str, system_prompt: str=None, column: str=None, **kwargs) -> Dict[str, Any]:
        if system_prompt is None:
            return {}
        params = {
            **self.default_params,
            "model": self.model,
            "api_key": self.api_key,
            "base_url": self.base_url,
            "messages": [{"content": f"{system_prompt} \n\n {user_prompt}", "role": "user"}],
            **kwargs
        }
        try:
            response = litellm.completion(**params)
        except Exception as e:
            logger.error(f"Exception during completion: {e}", exc_info=True)
            raise
        content = response['choices'][0]['message']['content'].strip()
        data = json.loads(content.strip())
        if column is None: return data
        else: return data[column]


    def process_dataframe(self, df: pd.DataFrame, columns: list, system_prompt: str, name: str='New_col', list_name: str=None ):
        def make_prompt(row):
            values = [str(col) + ": \n" + str(row[col]) for col in columns]
            prompt = '\n\n'.join(values)
            return prompt
        tqdm.pandas(desc="Обработка")
        data = df.progress_apply(lambda row: self.call(user_prompt=make_prompt(row), system_prompt=system_prompt, column=list_name), axis=1)
        data.name = name
        return pd.concat([df, data], axis=1)

def get_combined_text_from_urls(sources_list: list):
    sources_text = []
    for link in sources_list:
        link = link.strip()
        if not link:
            continue
        sources_data = fetch_webpage_text(link)
        if sources_data is not None:
            sources_text.append(f"Содержимое ссылки {link} : {sources_data}")
        else:
            logger.warning(f"Пропущена недоступная ссылка: {link}")
    return sources_text

def parce_source(df, column: str, name: str='sources_text', limit=49999):
    tqdm.pandas(desc="Ссылки")
    data = df.progress_apply(lambda row: "\n\n".join(get_combined_text_from_urls(row[column].split(',')))[:limit], axis=1)
    data.name = name
    return pd.concat([df, data], axis=1)

def generate(df, processing_prompt, filter_prompt):
    logging.basicConfig(level=logging.INFO)
    load_dotenv()
    MODEL = os.getenv('MODEL')
    API_KEY = os.getenv('API_KEY')
    BASE_URL = os.getenv('BASE_URL')

    llm = LLM_client(MODEL, API_KEY, BASE_URL, default_params={"extra_body": {"reasoning_effort": "medium"}}, limit=15)

    df = llm.process_dataframe(df, ['Text'], system_prompt=processing_prompt, name='llm_result', list_name='posts')
    df = df.explode('llm_result', ignore_index=True)
    norm = json_normalize(df['llm_result'])
    df = pd.concat([df.drop(columns=['llm_result']), norm], axis=1)

    df = parce_source(df, 'sources', name='sources_text', limit=1000)

    df = llm.process_dataframe(df, columns=['summary', 'sources_text'], system_prompt=filter_prompt, name='llm_result')

    norm = json_normalize(df['llm_result'])
    df = pd.concat([df.drop(columns=['llm_result']), norm], axis=1)

    output_filename = 'data/generated_posts_mini_5.csv'
    df.to_csv(output_filename, index=False, encoding='utf-8')

    return df


# def generate_posts_with_llm(df, prompt, topics, log_file='logs/generation.log', save_backup_csv=False):
#     """
#     Принимает DataFrame с постами, отправляет их в LLM и возвращает 
#     новый DataFrame с сгенерированными текстами.
#     """

#     load_dotenv()
#     MODEL = os.getenv('MODEL')
#     API_KEY = os.getenv('API_KEY')
#     BASE_URL = os.getenv('BASE_URL')
    
#     logger = setup_llm_logger(log_file)
#     logger.info("=== Запуск этапа генерации текстов через LLM ===")

#     if df.empty:
#         logger.warning("Получен пустой DataFrame. Отправлять в LLM нечего.")
#         return pd.DataFrame()
#     try:
#         if not prompt:
#             logger.error("Критическая ошибка: текст промпта пустой!")
#             return df
#     except FileNotFoundError as e:
#         logger.error(f"Критическая ошибка: не найден файл промпта или тем ({e})")
#         return df

#     def analyze_post(post_text):
#         if pd.isna(post_text) or not str(post_text).strip():
#             return {"summary": ""}

#         messages = [{"content": f"{prompt} \n\nТекст поста:\n{post_text} \n\nТемы:\n{topics}", "role": "user"}]

#         try:
#             time.sleep(4.05)
#             response = litellm.completion(
#                 model=MODEL,
#                 messages=messages,
#                 base_url=BASE_URL,
#                 extra_body={"reasoning_effort": "medium"},
#                 api_key=API_KEY
#             )
            
#             content = response['choices'][0]['message']['content'].strip()

#             if content.startswith('```json'):
#                 content = content[7:]
#             if content.startswith('```'):
#                 content = content[3:]
#             if content.endswith('```'):
#                 content = content[:-3]

#             data = json.loads(content.strip())
#             try:
#                 for post in data.get('posts', ''):
#                     sources_str = post.get('sources', '')
#                     sources_list = sources_str.split(', ') if sources_str else []
                    
#                     sources_text = []
#                     sources_html = []
                    
#                     for link in sources_list:
#                         link = link.strip()
#                         if not link:
#                             continue
                            
#                         sources_data = fetch_webpage_html(link)
#                         if sources_data[0] is not None and sources_data[1] is not None:
#                             sources_html.append(f"Содержимое ссылки {link} : {sources_data[0]}")
#                             sources_text.append(f"Содержимое ссылки {link} : {sources_data[1]}")
#                         else:
#                             logger.warning(f"Пропущена недоступная ссылка: {link}")
                    
#                     post['sources_text'] = "\n\n\n".join(sources_text)[:49990]
#                     post['sources_html'] = "\n\n\n".join(sources_html)[:49990]
                    
#                 return data['posts']

#             except Exception as inner_e:
#                 logger.error(f"Ошибка при обработке источников: {inner_e}")
#                 return data

#         except Exception as e:
#             logger.error(f"Ошибка при обработке поста: {e}")
#             return {
#                 "topics": "Ошибка генерации",
#                 "flag": "FALSE",
#                 "summary": "Ошибка генерации",
#                 "sources": "Ошибка генерации"
#             }
    
#     tqdm.pandas(desc="Генерация текстов")
#     llm_result = df['Text'].progress_apply(analyze_post)
#     llm_result.name = 'llm_result'
#     final = pd.concat([df, llm_result], axis=1)
#     final = final.explode('llm_result', ignore_index=True)
#     norm = json_normalize(final['llm_result'])
#     norm.index = final.index
#     final = pd.concat([final.drop(columns=['llm_result']), norm], axis=1)

#     if save_backup_csv:
#         output_filename = 'data/generated_posts.csv'
#         final.to_csv(output_filename, index=False, encoding='utf-8')
#         logger.info(f"Резервная копия сохранена в файл: {output_filename}")

#     logger.info("Генерация текстов успешно завершена.")
#     return final
