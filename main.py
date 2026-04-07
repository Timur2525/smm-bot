from src.parsing import parse_telegram_data
from src.llm_processing import generate
from src.google_sheets import upload_dataframe_to_sheets
from src.google_sheets import upload_csv_to_sheets
from src.google_sheets import get_sheet_as_dataframe
from src.logger_config import setup_logging, get_logger
import pandas as pd
import os
from dotenv import load_dotenv
from datetime import datetime,timezone, timedelta
from zoneinfo import ZoneInfo

setup_logging()
logger = get_logger("src")

def main():

    load_dotenv()
    SHEET_URL = os.getenv('SHEET_URL')

    logger.info("Start main.py")

    # название недели
    now = datetime.now()
    year, week_num, _ = now.isocalendar()
    sheet_name = f"{year}-W{week_num:02d}"

    df_channels = get_sheet_as_dataframe(SHEET_URL, "Каналы")
    df_channels = df_channels[df_channels['name'] != ""] 
    channels_list = df_channels.to_dict('records')

    df_topics = get_sheet_as_dataframe(SHEET_URL, "Темы")
    topics_list = df_topics['topic'][df_topics['topic'] != ""].tolist()
    topics_text = ", ".join(topics_list)

    df_prompt = get_sheet_as_dataframe(SHEET_URL, "Промпт")
    prompt_text = str(df_prompt['prompt'].iloc[0])
    filter_prompt = str(df_prompt['prompt'].iloc[1])

    ekb_tz = ZoneInfo("Asia/Yekaterinburg")

    if df_channels.empty or df_prompt.empty:
        logger.error("ОШИБКА: Не удалось загрузить Каналы или Промпт. Завершение.")
        return

    date_start = None
    try:
        if not os.path.exists("input/last_date.txt"):
            default_date = datetime.now() - timedelta(days=1)
            with open('input/last_date.txt', "w") as f:
                f.write(default_date.strftime("%Y-%m-%d %H:%M:%S"))
            date_start = default_date
        else:
            with open('input/last_date.txt', 'r') as f:
                date_start = datetime.fromisoformat(f.read().strip())
    except:
        date_start = datetime.now(timezone.utc) - timedelta(hours=24)
    date_end = datetime.now(timezone.utc)
    start_ekb = date_start.astimezone(ekb_tz)
    end_ekb = date_end.astimezone(ekb_tz)

    logger.info("start parsing")
    
    # df_posts = parse_telegram_data(
    #     target_channels=channels_list,
    #     date_start=start_ekb, 
    #     date_end=end_ekb,
    #     time_zone=ekb_tz
    # )

    df_posts = pd.read_csv("data/posts_backup_mini.csv")
    df_posts = df_posts[df_posts['channel'] == 'База знаний AI'].head(2)

    logger.info("start llm processing")

    df_after_llm = generate(df_posts, processing_prompt=prompt_text + "ТЕМЫ: " + topics_text + "ТЕКСТ ПОСТА: \n", filter_prompt=filter_prompt)
    df_after_llm = df_after_llm[df_after_llm['trigger'] != "FALSE"]
    if not df_after_llm.empty:
        upload_dataframe_to_sheets(df_after_llm, SHEET_URL, worksheet_name=sheet_name)
        with open('input/last_date.txt', 'w') as f:
            f.write(date_end.isoformat())
if __name__ == "__main__":
    main()