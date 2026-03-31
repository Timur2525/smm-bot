import gspread
import pandas as pd
from gspread_formatting import (
    format_cell_range, 
    cellFormat, 
    Color, 
    Borders, 
    Border, 
    set_column_widths, 
    set_row_height,
    textFormat
)
from .logger_config import get_logger

logger = get_logger(__name__)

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

def upload_dataframe_to_sheets(df_new, sheet_url, worksheet_name, date_column="Date"):
    """
    Добавляет новые данные, сортирует их (новые сверху) и сохраняет в Google Таблицу.
    Создает лист, если его нет.
    """
    try:
        gc = get_gspread_client()
        sh = gc.open_by_url(sheet_url)
        
        # Проверяем, существует ли лист, если нет - создаем
        try:
            worksheet = sh.worksheet(worksheet_name)
        except gspread.exceptions.WorksheetNotFound:
            print(f"Лист '{worksheet_name}' не найден, создаем новый...")
            worksheet = sh.add_worksheet(title=worksheet_name, rows="1", cols=20)
            df_existing = pd.DataFrame()
        else:
            df_existing = get_sheet_as_dataframe(sheet_url, worksheet_name)

        # Объединение старыех и новых данных
        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        df_combined = df_combined.drop_duplicates(keep='last')

        # Сортировка
        if date_column in df_combined.columns:
            df_combined[date_column] = pd.to_datetime(df_combined[date_column], errors='coerce')
            df_combined = df_combined.sort_values(by=date_column, ascending=False, na_position='last')
        else:
            print(f"Предупреждение: Колонка с датой '{date_column}' не найдена. Сортировка не применена.")

        if date_column in df_combined.columns:
            df_combined[date_column] = df_combined[date_column].astype(str)

        df_combined = df_combined.fillna("")
        data_to_upload = [df_combined.columns.values.tolist()] + df_combined.values.tolist()
        worksheet.clear()
        worksheet.update(values=data_to_upload, range_name='A1')
        
        rows_count = len(df_combined) + 1
        cols_count = len(df_combined.columns)
        worksheet.freeze(1, 1)
        header_format = cellFormat(
            backgroundColor=Color(0.6, 0.9, 0.6), 
            textFormat=textFormat(bold=True)
        )
        format_cell_range(worksheet, 'A1:J1', header_format)
        data_range = f'A1:{chr(64 + cols_count)}{rows_count}'
        border_style = Border(style='SOLID')
        cells_format = cellFormat(
            wrapStrategy='WRAP',
            borders=Borders(
                top=border_style,
                bottom=border_style,
                left=border_style,
                right=border_style
            )
        )
        format_cell_range(worksheet, data_range, cells_format)
        col_widths = [
            ('A', 85), ('B', 92), ('C', 75), ('D', 300), ('E', 80),
            ('F', 300), ('G', 150), ('H', 150), ('I', 90), ('J', 250)
        ]
        set_column_widths(worksheet, col_widths)
        if rows_count > 1:
            set_row_height(worksheet, f'2:{rows_count}', 206)

        print(f"Успешно сохранено {len(df_new)} новых постов. Форматирование применено.")

    except Exception as e:
        print(f"Ошибка при выгрузке данных: {e}")

        print(f"Успешно сохранено {len(df_new)} новых постов на лист '{worksheet_name}'. Всего записей: {len(df_combined)}")

    except Exception as e:
        print(f"Ошибка при выгрузке данных: {e}")

def get_sheet_as_dataframe(sheet_url, worksheet_name):
    """
    Скачивает весь лист из Google Таблиц и возвращает Pandas DataFrame.
    Если лист пустой или не существует, возвращает пустой DataFrame.
    """
    try:
        gc = get_gspread_client()
        sh = gc.open_by_url(sheet_url)
        worksheet = sh.worksheet(worksheet_name)
        data = worksheet.get_all_values()
        
        if not data:
            return pd.DataFrame()
            
        headers = data.pop(0)
        df = pd.DataFrame(data, columns=headers)
        return df
    except gspread.exceptions.WorksheetNotFound:
        return pd.DataFrame()
    except Exception as e:
        print(f"Ошибка при чтении данных: {e}")
        return pd.DataFrame()