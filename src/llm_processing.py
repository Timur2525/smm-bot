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
from .logger_config import get_logger

logger = get_logger(__name__)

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
            #"response_format": {"type": "json_object"},
            **kwargs
        }
        try:
            response = litellm.completion(**params)
        except Exception as e:
            logger.error(f"Exception during completion: {e}", exc_info=True)
            raise
        if len(response['choices'][0]['message']['content']) > 0:
            content = response['choices'][0]['message']['content'].strip()
            data = json.loads(content.strip())
        if column is None: return data
        else: return data[column]


    def process_dataframe(self, df: pd.DataFrame, columns: list, system_prompt: str, name: str='New_col', list_name: str=None):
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
        if not link or "https://t.me" in link:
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

    llm = LLM_client(MODEL, API_KEY, BASE_URL, default_params={"extra_body": {"reasoning_effort": "high"}}, limit=15)

    df = llm.process_dataframe(df, ['text'], system_prompt=processing_prompt, name='llm_result', list_name='posts')
    df = df.explode('llm_result', ignore_index=True)
    df = df[df['llm_result'].apply(lambda x: isinstance(x, dict))]
    output_filename = 'data/posts_spl.csv'
    df.to_csv(output_filename, index=False, encoding='utf-8')

    norm = json_normalize(df['llm_result'])
    df = pd.concat([df.drop(columns=['llm_result']), norm], axis=1)
    df.to_csv(output_filename, index=False, encoding='utf-8')

    df = parce_source(df, 'sources', name='sources_text', limit=49000)

    df = llm.process_dataframe(df, columns=['summary', 'sources_text'], system_prompt=filter_prompt, name='llm_result')

    norm = json_normalize(df['llm_result'])
    df = pd.concat([df.drop(columns=['llm_result']), norm], axis=1)

    output_filename = 'data/generated_posts_mini_5.csv'
    df.to_csv(output_filename, index=False, encoding='utf-8')

    return df