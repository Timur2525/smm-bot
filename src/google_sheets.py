import gspread
import pandas as pd

def get_gspread_client():
    return gspread.service_account(filename='credentials.json')

def upload_csv_to_sheets(csv_file_path, spreadsheet_url, worksheet_name="Результат"):
    """
    Выгружает csv файл в Google Таблицу
    """
    gc = gspread.service_account(filename='credentials.json')
    try:
        sh = gc.open_by_url(spreadsheet_url)
        worksheet = sh.worksheet(worksheet_name)
    except Exception as e:
        print(f"Ошибка при доступе к таблице: {e}")
        print("Убедись, что ты дал права редактора email-у сервисного аккаунта!")
        return
    df = pd.read_csv(csv_file_path)
    df = df.fillna("")
    data_to_upload = [df.columns.values.tolist()] + df.values.tolist()
    worksheet.clear()
    worksheet.update('A1', data_to_upload) 
    print("Данные из локального CSV успешно загружены в Google Таблицу!")

def upload_dataframe_to_sheets(df, sheet_url, worksheet_name="Результат"):
    """
    Выгружает DataFrame в Google Таблицу.
    """
    try:
        df = df.fillna("")
        data_to_upload = [df.columns.values.tolist()] + df.values.tolist()
        
        gc = get_gspread_client()
        sh = gc.open_by_url(sheet_url)
        worksheet = sh.worksheet(worksheet_name)
        
        worksheet.clear()
        worksheet.update(values=data_to_upload, range_name='A1')
    except Exception as e:
        print(f"Ошибка при выгрузке данных: {e}")

def get_sheet_as_dataframe(sheet_url, worksheet_name):
    """
    Скачивает весь лист из Google Таблиц и возвращает Pandas DataFrame.
    """
    try:
        gc = get_gspread_client()
        sh = gc.open_by_url(sheet_url)
        worksheet = sh.worksheet(worksheet_name)
        data = worksheet.get_all_values()
        
        if not data:
            print(f"Предупреждение: Лист '{worksheet_name}' пуст.")
            return pd.DataFrame()
        headers = data.pop(0)
        df = pd.DataFrame(data, columns=headers)
        return df
        
    except Exception as e:
        print(f"Ошибка при скачивании листа '{worksheet_name}': {e}")
        return pd.DataFrame()