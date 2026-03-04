from src.parsing import parse_telegram_data
from src.llm_processing import generate_posts_with_llm
from src.grouping import group_posts
import pandas as pd
def main():
    df_posts = parse_telegram_data(
        channels_csv="input/channels.csv", 
        media_dir="media", 
        days_back=1,
        save_backup_csv=True 
    )
    #df_posts = pd.read_csv('posts_backup.csv')
    print(df_posts.head())
    print(len(df_posts))
    
    #grouped_df = group_posts(df_posts)
    #print(grouped_df.head())

    df_after_llm = generate_posts_with_llm(df_posts, save_backup_csv=True)
    print(df_after_llm.head())

if __name__ == "__main__":
    main()