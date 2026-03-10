from src.parsing import parse_telegram_data
from src.llm_processing import generate_posts_with_llm
from src.grouping import group_posts
from src.google_sheets import upload_csv_to_sheets
import pandas as pd
import os
from dotenv import load_dotenv

def main():
    # df_posts = parse_telegram_data(
    #     channels_csv="input/channels.csv", 
    #     media_dir="media", 
    #     days_back=1,
    #     save_backup_csv=True 
    # )
    df_posts = pd.read_csv('data/posts_backup.csv')
    print(df_posts.head())
    
    #grouped_df = group_posts(df_posts)
    #print(grouped_df.head())

    # df_after_llm = generate_posts_with_llm(df_posts, save_backup_csv=True)
    df_after_llm = pd.read_csv('data/generated_posts.csv')
    print(df_after_llm.head())

    load_dotenv()
    SHEET_URL = os.getenv('SHEET_URL')
    upload_csv_to_sheets('data/generated_posts.csv', SHEET_URL)

if __name__ == "__main__":
    main()