import requests
import json
import os
import time
from collections import defaultdict
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

# ========== КОНФИГУРАЦИЯ ==========
CONFIG_FILE = "yougile_config.json"
SERVICE_ACCOUNT_JSON = "service_account.json"
SPREADSHEET_ID = "id"  # ЗАМЕНИТЕ НА ВАШ ID
PROJECT_NAME = "разрабы"  # Фиксированный проект
LAST_RUN_FILE = "last_run.json"  # Файл для хранения времени последнего запуска

# Ключевые слова для категоризации
CATEGORY_KEYWORDS = {
    "example1": [ "ex1","ex2"
    ],
    "example2": [ "ex3","ex4"
    ],
    "example3": [ "ex5","ex6"
    ],
    "example4": [ "ex7","ex8"
      
    ],
    "example5": [ "ex9","ex10"
    ],
    "example6": [ "ex11","ex12"   
    ],
    "example7": [ "ex13","ex14" 
    ],
    "example8": [ "ex15","ex16"
    ]
}


# ========== РАБОТА С YOUGILE API ==========
def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return None


def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def get_token(company_id, login, password):
    url = "https://ru.yougile.com/api-v2/auth/keys"
    payload = {"login": login, "password": password, "companyId": company_id}
    headers = {"Content-Type": "application/json"}
    resp = requests.post(url, json=payload, headers=headers)
    resp.raise_for_status()
    data = resp.json()
    token = data.get("key")
    if not token:
        raise Exception("Не удалось получить токен.")
    return token


def ensure_token():
    config = load_config()
    if config and "token" in config:
        return config["token"]
    print("Для авторизации в YouGile потребуется Company ID, email и пароль.")
    company_id = input("Company ID: ").strip()
    login = input("Email: ").strip()
    password = input("Пароль: ").strip()
    token = get_token(company_id, login, password)
    save_config({"companyId": company_id, "login": login, "token": token})
    return token


def api_get_all(url, token, params=None):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    all_items = []
    offset = 0
    limit = 100
    while True:
        p = params.copy() if params else {}
        p["limit"] = limit
        p["offset"] = offset
        resp = requests.get(url, headers=headers, params=p)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("content", [])
        all_items.extend(items)
        if not data.get("paging", {}).get("next", False):
            break
        offset += limit
    return all_items


def get_projects(token):
    return api_get_all("https://ru.yougile.com/api-v2/projects", token, {"includeDeleted": False, "limit": 100})


def get_boards(token, project_id):
    return api_get_all("https://ru.yougile.com/api-v2/boards", token, {"projectId": project_id, "limit": 100})


def get_columns(token, board_id):
    return api_get_all("https://ru.yougile.com/api-v2/columns", token, {"boardId": board_id, "limit": 100})


def get_tasks_by_column(token, column_id):
    return api_get_all("https://ru.yougile.com/api-v2/task-list", token, {"columnId": column_id, "limit": 200})


def is_target_column(column_title):
    if not column_title:
        return False
    title_lower = column_title.lower()
    keywords = ["принято", "в работе", "закрыт", "архив", "done", "completed", "готово", "сделано"]
    return any(kw in title_lower for kw in keywords)


def categorize_task(title, description):
    text = (title + " " + (description or "")).lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if len(kw) <= 4:
                if kw in text:
                    return category
            else:
                if kw in text:
                    return category
                if kw[:-1] in text and len(kw) > 3:
                    return category
    return "Прочее"


# ========== РАБОТА С ПОСЛЕДНИМ ЗАПУСКОМ ==========
def load_last_run():
    """Загружает время последнего запуска"""
    if os.path.exists(LAST_RUN_FILE):
        with open(LAST_RUN_FILE, "r") as f:
            data = json.load(f)
            return data.get("last_run")
    return None


def save_last_run(timestamp):
    """Сохраняет время текущего запуска"""
    with open(LAST_RUN_FILE, "w") as f:
        json.dump({"last_run": timestamp}, f)


def filter_new_tasks(tasks, last_run_time):
    """Фильтрует задачи, созданные после последнего запуска"""
    if not last_run_time:
        return tasks

    last_run_dt = datetime.fromisoformat(last_run_time)
    new_tasks = []
    for task in tasks:
        created_str = task.get("created", "")
        if created_str:
            try:
                # Парсим дату создания (формат: "09.07.2025 19:06")
                created_dt = datetime.strptime(created_str, "%d.%m.%Y %H:%M")
                if created_dt > last_run_dt:
                    new_tasks.append(task)
            except:
                # Если не удалось распарсить, включаем задачу
                new_tasks.append(task)
        else:
            new_tasks.append(task)
    return new_tasks


# ========== ОТПРАВКА В GOOGLE SHEETS ==========
def update_history_sheet(sheet, stats_data):
    """Добавляет новую строку с историей статистики"""
    try:
        # Пытаемся найти лист "История"
        try:
            history_sheet = sheet.worksheet("История")
        except:
            # Если листа нет, создаём
            history_sheet = sheet.add_worksheet(title="История", rows=1000, cols=20)
            # Добавляем заголовки
            headers = ["Дата запуска", "Всего тикетов", "Принято", "Закрыты", "Архив",
                       "Новых с прошлого раза", "Досок с задачами", "Самая багоёмкая доска"]
            history_sheet.append_row(headers)

        # Добавляем новую строку
        row = [
            stats_data['run_date'],
            stats_data['total_tickets'],
            stats_data['status_counts']['Принято'],
            stats_data['status_counts']['Закрыты'],
            stats_data['status_counts']['Архив'],
            stats_data['new_tasks_count'],
            stats_data['boards_count'],
            stats_data['top_board']
        ]
        history_sheet.append_row(row)
        print(f"✅ История обновлена: {stats_data['run_date']}")
    except Exception as e:
        print(f"⚠️ Не удалось обновить историю: {e}")


def update_main_stats_sheet(sheet, stats_data):
    """Обновляет основной лист с текущей статистикой"""
    main_sheet = sheet.sheet1
    main_sheet.clear()

    main_sheet.append_row([f"Проект: {PROJECT_NAME}"])
    main_sheet.append_row([f"Последнее обновление: {stats_data['run_date']}"])
    main_sheet.append_row(["Всего тикетов", stats_data['total_tickets']])
    main_sheet.append_row(
        [f"Принято: {stats_data['status_counts']['Принято']}  |  Закрыты: {stats_data['status_counts']['Закрыты']}  |  Архив: {stats_data['status_counts']['Архив']}"])
    main_sheet.append_row([f"Новых задач с прошлого запуска: {stats_data['new_tasks_count']}"])
    main_sheet.append_row([])

    main_sheet.append_row(["Распределение багов по доскам (ТОП-10)"])
    main_sheet.append_row(["Доска", "Кол-во тикетов", "Доля"])
    for name, cnt, percent in stats_data['board_stats']:
        main_sheet.append_row([name, cnt, f"{percent:.1f}%"])
    if stats_data.get('other_boards'):
        main_sheet.append_row([stats_data['other_boards']['label'],
                               stats_data['other_boards']['count'],
                               f"{stats_data['other_boards']['percent']:.1f}%"])
    main_sheet.append_row([])

    # Категории
    main_sheet.append_row(["Категоризация по типу проблемы"])
    main_sheet.append_row(["Категория", "Кол-во тикетов", "Доля"])
    for cat, cnt, percent in stats_data['category_stats']:
        main_sheet.append_row([cat, cnt, f"{percent:.0f}%"])
    main_sheet.append_row([])

    # Частые проблемы
    main_sheet.append_row(["Самые частые конкретные проблемы"])
    main_sheet.append_row(["Проблема", "Кол-во тикетов"])
    for issue, cnt in stats_data['issue_stats'][:10]:  # ТОП-10 проблем
        main_sheet.append_row([issue, cnt])

    print("✅ Основная статистика обновлена")


def export_other_tasks(sheet, other_tasks, run_date):
    """Экспортирует новые задачи из 'Прочего' на отдельный лист"""
    if not other_tasks:
        print("✅ Нет новых задач в категории 'Прочее'")
        return

    sheet_name = f"Прочее_{run_date}"
    try:
        worksheet = sheet.add_worksheet(title=sheet_name, rows=1000, cols=10)
    except:
        worksheet = sheet.add_worksheet(title=f"Прочее_{run_date}_2", rows=1000, cols=10)

    headers = ["ID задачи", "Проект", "Доска", "Колонка", "Заголовок", "Описание", "Автор", "Дата создания"]
    worksheet.append_row(headers)

    # Пакетная отправка
    batch_size = 50
    rows_data = []
    for task in other_tasks:
        rows_data.append([
            task.get("task_id", ""),
            task.get("project", ""),
            task.get("board", ""),
            task.get("column", ""),
            task.get("title", ""),
            task.get("description", ""),
            task.get("author", ""),
            task.get("created", "")
        ])

    for i in range(0, len(rows_data), batch_size):
        batch = rows_data[i:i + batch_size]
        start_row = len(worksheet.get_all_values()) + 1
        end_row = start_row + len(batch) - 1
        end_col = len(headers)
        cell_range = f"A{start_row}:{chr(64 + end_col)}{end_row}"
        worksheet.update(cell_range, batch, value_input_option="USER_ENTERED")
        time.sleep(0.5)

    print(f"✅ Экспортировано {len(other_tasks)} задач из 'Прочего' на лист '{sheet_name}'")


# ========== ОСНОВНАЯ ЛОГИКА ==========
def collect_tasks(token, project):
    """Собирает все задачи из проекта"""
    all_tasks = []
    boards = get_boards(token, project["id"])

    for board in boards:
        columns = get_columns(token, board["id"])
        target_cols = [col for col in columns if is_target_column(col.get("title", ""))]

        for col in target_cols:
            tasks = get_tasks_by_column(token, col["id"])
            for task in tasks:
                task["_project_title"] = project.get("title", "")
                task["_board_title"] = board.get("title", "")
                task["_column_title"] = col.get("title", "")
            all_tasks.extend(tasks)

    return all_tasks


def analyze_tasks(tasks):
    """Анализирует задачи и возвращает статистику"""
    total = len(tasks)
    status_counts = {"Принято": 0, "Закрыты": 0, "Архив": 0}
    category_counts = defaultdict(int)
    issue_counts = defaultdict(int)
    board_counts = defaultdict(int)
    other_tasks = []

    issue_keywords = {
        "Проваливается под текстуры": ["провал", "проваливается", "под пол", "под текстуры"],
        "Не работает лифт": ["лифт", "не едет лифт"],
        "Нельзя зайти в квартиру": ["нельзя зайти", "не могу зайти"],
        "Некорректная работа поиска": ["поиск", "0 вариантов", "не находит"],
        "Баги избранного": ["избранн", "сердечко"],
        "Проблемы с поинтами": ["поинт", "нет поинта"],
        "Нет квадратуры": ["квадратур", "площад", "метраж"]
    }

    for task in tasks:
        if task.get("archived"):
            status_counts["Архив"] += 1
        elif task.get("completed"):
            status_counts["Закрыты"] += 1
        else:
            status_counts["Принято"] += 1

        board_counts[task.get("_board_title", "Неизвестная")] += 1

        title = task.get("title", "")
        desc = task.get("description", "")
        cat = categorize_task(title, desc)
        category_counts[cat] += 1

        if cat == "Прочее":
            other_tasks.append({
                "project": task.get("_project_title", ""),
                "board": task.get("_board_title", ""),
                "column": task.get("_column_title", ""),
                "title": title,
                "description": desc[:500] if desc else "",
                "task_id": task.get("idTaskCommon", ""),
                "created": task.get("created", ""),
                "author": task.get("author", {}).get("name", "") if isinstance(task.get("author"), dict) else ""
            })

        text = (title + " " + desc).lower()
        for issue_name, keywords in issue_keywords.items():
            if any(kw in text for kw in keywords):
                issue_counts[issue_name] += 1
                break

    # ТОП-10 досок
    sorted_boards = sorted(board_counts.items(), key=lambda x: x[1], reverse=True)
    top10 = sorted_boards[:10]
    board_stats = [(name, cnt, cnt / total * 100) for name, cnt in top10]
    other_cnt = total - sum(cnt for _, cnt in top10)
    other_names = [name for name, _ in sorted_boards[10:]]
    other_label = "Остальные (" + ", ".join(other_names[:5]) + (" и др." if len(other_names) > 5 else "") + ")"

    # Категории
    sorted_cats = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)
    category_stats = [(cat, cnt, cnt / total * 100) for cat, cnt in sorted_cats]

    # Частые проблемы
    sorted_issues = sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)

    return {
        'total_tickets': total,
        'status_counts': status_counts,
        'board_stats': board_stats,
        'other_boards': {'label': other_label, 'count': other_cnt,
                         'percent': other_cnt / total * 100} if other_cnt > 0 else None,
        'category_stats': category_stats,
        'issue_stats': sorted_issues,
        'boards_count': len(board_counts),
        'top_board': sorted_boards[0][0] if sorted_boards else "Нет",
        'other_tasks': other_tasks
    }


def run_analysis():
    """Основная функция анализа"""
    print(f"\n{'=' * 60}")
    print(f"Запуск анализа: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 60}")

    # Получаем токен
    token = ensure_token()

    # Находим проект "разрабы"
    projects = get_projects(token)
    target_project = None
    for p in projects:
        if p.get('title', '').lower() == PROJECT_NAME.lower():
            target_project = p
            break

    if not target_project:
        print(f"❌ Проект '{PROJECT_NAME}' не найден!")
        return

    print(f"✅ Найден проект: {target_project['title']}")

    # Загружаем время последнего запуска
    last_run = load_last_run()
    if last_run:
        print(f"📅 Последний запуск: {last_run}")
    else:
        print("📅 Первый запуск, собираем все задачи")

    # Собираем все задачи
    print("📊 Сбор задач...")
    all_tasks = collect_tasks(token, target_project)
    print(f"✅ Всего задач в проекте: {len(all_tasks)}")

    # Фильтруем новые задачи
    new_tasks = filter_new_tasks(all_tasks, last_run)
    print(f"🆕 Новых задач с прошлого запуска: {len(new_tasks)}")

    # Анализируем ВСЕ задачи (для полной статистики)
    print("🔍 Анализ задач...")
    stats = analyze_tasks(all_tasks)
    stats['run_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    stats['new_tasks_count'] = len(new_tasks)

    # Анализируем ТОЛЬКО новые задачи из "Прочего"
    new_other_tasks = []
    if new_tasks:
        new_tasks_stats = analyze_tasks(new_tasks)
        new_other_tasks = new_tasks_stats['other_tasks']
        print(f"📝 Новых задач в категории 'Прочее': {len(new_other_tasks)}")

    # Отправляем в Google Sheets
    if os.path.exists(SERVICE_ACCOUNT_JSON):
        try:
            scopes = ['https://www.googleapis.com/auth/spreadsheets']
            creds = Credentials.from_service_account_file(SERVICE_ACCOUNT_JSON, scopes=scopes)
            client = gspread.authorize(creds)
            sheet = client.open_by_key(SPREADSHEET_ID)

            # Обновляем основную статистику
            update_main_stats_sheet(sheet, stats)

            # Добавляем строку в историю
            update_history_sheet(sheet, stats)

            # Экспортируем НОВЫЕ задачи из "Прочего"
            if new_other_tasks:
                export_other_tasks(sheet, new_other_tasks, datetime.now().strftime('%Y-%m-%d'))

            print("✅ Все данные успешно отправлены в Google Sheets")
        except Exception as e:
            print(f"❌ Ошибка при работе с Google Sheets: {e}")
    else:
        print(f"⚠️ Файл {SERVICE_ACCOUNT_JSON} не найден")

    # Сохраняем время текущего запуска
    save_last_run(datetime.now().isoformat())
    print(f"✅ Время запуска сохранено")
    print(f"{'=' * 60}\n")


# ========== ЗАПУСК ==========
if __name__ == "__main__":
    run_analysis()