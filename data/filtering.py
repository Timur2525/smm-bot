import os
import csv
import pandas as pd
import mawo_pymorphy3
from mawo_razdel import tokenize
from mawo_pymorphy3 import create_analyzer

analyzer = create_analyzer()

def lemmer(text):
    text = list(tokenize(text))
    return set([analyzer.parse(t.text)[0].normal_form for t in text])

df = pd.read_csv('posts_last_24h.csv', encoding='utf-8')

df['lemm_text'] = df['Text'].map(lemmer)

print(df.head(5))