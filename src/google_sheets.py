import gspread
import pandas as pd

def upload_csv_to_sheets(csv_file_path, spreadsheet_url, sheet_name="Лист1"):
    # 1. Авторизация по ключу сервисного аккаунта
    gc = gspread.service_account(filename='credentials.json')

    # 2. Открытие таблицы по ссылке 
    try:
        sh = gc.open_by_url(spreadsheet_url)
        worksheet = sh.worksheet(sheet_name)
    except Exception as e:
        print(f"Ошибка при доступе к таблице: {e}")
        print("Убедись, что ты дал права редактора email-у сервисного аккаунта!")
        return

    # 3. Чтение данных из локального CSV
    df = pd.read_csv(csv_file_path)

    # 4. Преобразование DataFrame в формат "список списков" (list of lists)
    df = df.fillna("")
    data_to_upload = [df.columns.values.tolist()] + df.values.tolist()

    worksheet.clear()
    
    worksheet.update('A1', data_to_upload) 

    print("✅ Данные из локального CSV успешно загружены в Google Таблицу!")