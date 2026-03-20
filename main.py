from src.parsing import parse_telegram_data
from src.llm_processing import generate_posts_with_llm
from src.llm_processing import generate
from src.grouping import group_posts
from src.google_sheets import upload_dataframe_to_sheets
from src.google_sheets import upload_csv_to_sheets
from src.google_sheets import get_sheet_as_dataframe
import pandas as pd
import os
from dotenv import load_dotenv
from datetime import datetime,timezone

def main():

    load_dotenv()
    SHEET_URL = os.getenv('SHEET_URL')

    df_channels = get_sheet_as_dataframe(SHEET_URL, "Каналы")
    df_topics = get_sheet_as_dataframe(SHEET_URL, "Темы")
    df_prompt = get_sheet_as_dataframe(SHEET_URL, "Промпт")

    if df_channels.empty or df_prompt.empty:
        print("ОШИБКА: Не удалось загрузить Каналы или Промпт. Завершение.")
        return

    df_channels = df_channels[df_channels['name'] != ""] 
    channels_list = df_channels.to_dict('records')
    topics_list = df_topics['topic'][df_topics['topic'] != ""].tolist()
    topics_text = ", ".join(topics_list)
    prompt_text = str(df_prompt['prompt'].iloc[0])
    #print(prompt_text)
    filter_prompt = str(df_prompt['prompt'].iloc[1])

    # date_start = datetime.strptime("2026-03-11 11:00:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    # date_end   = datetime.strptime("2026-03-18 13:25:00", "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)

    # df_posts = parse_telegram_data(
    #     target_channels=channels_list, 
    #     media_dir="media", 
    #     hours_back=6,
    #     date_start=date_start, 
    #     date_end=date_end
    # )

    df_posts = pd.read_csv('data/posts_backup.csv')
    if df_posts.empty: 
        print("Остановка: Не удалось спарсить каналы.")
        return  

    
    print(df_posts.head())
    
    #grouped_df = group_posts(df_posts)
    #print(grouped_df.head())

    # df_after_llm = generate_posts_with_llm(df_posts, prompt_text, topics_text, save_backup_csv=True)
    df_after_llm = generate(df_posts, processing_prompt=prompt_text + "ТЕМЫ: " + topics_text + "ТЕКСТ ПОСТА: \n", filter_prompt=filter_prompt)
    # df_after_llm = pd.read_csv('data/generated_posts.csv')
    print(df_after_llm.head())

    #df_after_llm = pd.read_csv('data/generated_posts.csv')
    #del df_after_llm['sources_html']
    #print(len(str(df_after_llm[''])))
    if not df_after_llm.empty:
        upload_dataframe_to_sheets(df_after_llm, SHEET_URL, worksheet_name="Результат")
if __name__ == "__main__":
    main()