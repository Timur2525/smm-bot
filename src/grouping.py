import pandas as pd
import re
import logging

logger = logging.getLogger("grouping")

def extract_urls(text):
    """Находит все URL в тексте с помощью регулярного выражения."""
    if not isinstance(text, str):
        return []
    # Ищем ссылки, начинающиеся с http или https
    urls = re.findall(r'(https?://[^\s]+)', text)
    return urls

def split_digest(text):
    """
    Разбивает большой пост-дайджест на отдельные новости.
    Ориентируемся на двойные переносы строк или абзацы со ссылками.
    """
    if not isinstance(text, str) or not text.strip():
        return []

    # Шаг 1: Разбиваем текст по двойному переносу строки
    blocks = re.split(r'\n\s*\n', text)
    
    sub_posts = []
    current_post = []
    
    for block in blocks:
        block = block.strip()
        if not block:
            continue
            
        if len(block) < 50 and not extract_urls(block):
            current_post.append(block)
        else:
            current_post.append(block)
            sub_posts.append("\n".join(current_post))
            current_post = []
            
    if current_post:
        if sub_posts:
            sub_posts[-1] += "\n" + "\n".join(current_post)
        else:
            sub_posts.append("\n".join(current_post))
            
    return sub_posts

def group_posts(df):
    """
    Главная функция. Принимает исходный DataFrame, разделяет дайджесты 
    и группирует новости по одинаковым ссылкам-источникам.
    """
    logger.info("=== Запуск этапа: Разделение и группировка новостей ===")
    
    if df.empty:
        logger.warning("Получен пустой DataFrame.")
        return df

    exploded_data = []
    
    for _, row in df.iterrows():
        text = str(row.get('Text', ''))
        sub_posts = split_digest(text)
        
        for sub_text in sub_posts:
            if len(sub_text.strip()) > 30: 
                urls = extract_urls(sub_text)
                
                exploded_data.append({
                    'Date': row.get('Date'),
                    'Channel': str(row.get('Channel')),
                    'Link': row.get('Link'),
                    'Media_Path': row.get('Media_Path', ''),
                    'Text': sub_text,
                    'Extracted_URLs': tuple(urls)
                })
                
    exploded_df = pd.DataFrame(exploded_data)
    logger.info(f"После разбиения дайджестов получено {len(exploded_df)} подпостов.")

    if exploded_df.empty:
        return exploded_df
    
    grouped_data = []
    used_indices = set()
    
    for i in range(len(exploded_df)):
        if i in used_indices:
            continue
            
        base_row = exploded_df.iloc[i]
        base_urls = set(base_row['Extracted_URLs'])
        base_text = base_row['Text']
        base_channels = {base_row['Channel']}
        
        for j in range(i + 1, len(exploded_df)):
            if j in used_indices:
                continue
                
            compare_row = exploded_df.iloc[j]
            compare_urls = set(compare_row['Extracted_URLs'])
            
            common_urls = base_urls.intersection(compare_urls)
            real_sources = [url for url in common_urls if 't.me' not in url]
            
            if real_sources:
                base_channels.add(compare_row['Channel'])
                base_text += f"\n\n--- [Дополнение из {compare_row['Channel']}] ---\n" + compare_row['Text']
                used_indices.add(j)
                
        grouped_data.append({
            'Date': base_row['Date'],
            'Channel': ", ".join(base_channels),
            'Link': base_row['Link'],
            'Media_Path': base_row['Media_Path'],
            'Text': base_text,
            'Source_Links': ", ".join(base_urls)
        })
        used_indices.add(i)

    final_grouped_df = pd.DataFrame(grouped_data)
    logger.info(f"После группировки дубликатов осталось {len(final_grouped_df)} уникальных новостей.")
    
    return final_grouped_df
