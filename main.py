from openai import OpenAI
import litellm
import pandas as pd
import time
import os
from dotenv import load_dotenv

load_dotenv()

MODEL = os.getenv('MODEL')
API_KEY = os.getenv('API_KEY')
BASE_URL = os.getenv('BASE_URL')


with open('prompt.txt', encoding='utf-8') as file:
    prompt = ''.join([a for a in file])

with open('topics.txt', encoding='utf-8') as file:
    topics = ''.join([a for a in file])

df = pd.read_csv('posts_last_24h.csv', encoding='utf-8')

def analyze_post(post):
    """
    Отправляет пост в LLM и возвращает словарь с полями:
    topic, summary, source.
    """
    messages = [{ "content": prompt + " " + str(post) + " " + topics,"role": "user"}]
    response = litellm.completion(
                model=MODEL,
                messages=messages,
                base_url=BASE_URL,
                extra_body={"reasoning_effort": "low"},
                api_key=API_KEY
    )
    content = response['choices'][0]['message']['content'].split(';')
    print(content)
    return {'topics': content[0].replace('Тема: ', ""), 'symmary': content[1].replace('Кратко: ', ""), 'source': content[2].replace('Источники: ', "")}

from tqdm import tqdm
tqdm.pandas() 

#results = df['Text'].progress_apply(analyze_post)
#print(results)

print(df['Text'][9])
print(analyze_post(df['Text'][4]))