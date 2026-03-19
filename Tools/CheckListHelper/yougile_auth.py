import requests
import json
import os
import traceback
from datetime import datetime
from tkinter import messagebox, Toplevel, ttk, Label, Entry, Button, Frame, StringVar, BooleanVar, Checkbutton
import tkinter as tk

# Настройка логирования
import logging

logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('YougileAPI')


class YougileAPI:
    """Класс для работы с API Yougile"""

    def __init__(self, api_key=None):
        self.base_url = "https://ru.yougile.com/api-v2"
        self.api_key = api_key
        self.token_file = "yougile_tokens.json"
        self.current_user = None
        self.company_id = None
        self.login = None
        logger.debug(f"YougileAPI инициализирован с api_key: {'есть' if api_key else 'нет'}")

    def get_headers(self):
        """Возвращает заголовки для запросов к API"""
        if not self.api_key:
            logger.debug("get_headers: API ключ отсутствует")
            return {}
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        logger.debug(f"get_headers: заголовки сформированы, ключ: {self.api_key[:10]}...")
        return headers

    # ========== АВТОРИЗАЦИЯ ==========

    def create_api_key(self, company_id, login, password):
        """
        Создает API ключ через авторизацию

        Args:
            company_id: ID компании
            login: Email/логин
            password: Пароль

        Returns:
            tuple: (success, api_key or error_message)
        """
        logger.info(f"create_api_key: попытка авторизации для логина {login}")
        try:
            response = requests.post(
                f'{self.base_url}/auth/keys',
                json={
                    'login': login,
                    'password': password,
                    'companyId': company_id
                },
                timeout=10
            )

            logger.debug(f"create_api_key: статус ответа {response.status_code}")

            if response.status_code == 201:
                data = response.json()
                api_key = data.get('key')
                logger.info(f"create_api_key: успешно получен API ключ: {api_key[:10]}...")
                return True, api_key
            else:
                error_data = response.json()
                error_msg = error_data.get('message', 'Неизвестная ошибка')
                logger.error(f"create_api_key: ошибка {response.status_code}: {error_msg}")
                return False, f"Ошибка {response.status_code}: {error_msg}"

        except requests.exceptions.ConnectionError:
            logger.error("create_api_key: ошибка подключения к серверу Yougile")
            return False, "Ошибка подключения к серверу Yougile"
        except requests.exceptions.Timeout:
            logger.error("create_api_key: превышен таймаут соединения")
            return False, "Превышен таймаут соединения"
        except Exception as e:
            logger.error(f"create_api_key: исключение: {str(e)}")
            logger.error(traceback.format_exc())
            return False, str(e)

    # ========== ПРОВЕРКА ТОКЕНА ==========

    def test_token(self, api_key=None):
        """Проверяет, работает ли токен"""
        test_key = api_key or self.api_key
        if not test_key:
            logger.warning("test_token: нет ключа для проверки")
            return False

        logger.debug(f"test_token: проверка ключа {test_key[:10]}...")

        try:
            headers = {
                'Authorization': f'Bearer {test_key}',
                'Content-Type': 'application/json'
            }
            response = requests.get(
                f'{self.base_url}/projects',
                params={'limit': 1},
                headers=headers,
                timeout=5
            )

            logger.debug(f"test_token: статус ответа {response.status_code}")

            if response.status_code == 200:
                logger.info("test_token: токен работает")
                return True
            elif response.status_code == 401:
                logger.warning("test_token: токен недействителен (401)")
                return False
            else:
                logger.warning(f"test_token: неожиданный статус {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"test_token: ошибка при проверке: {str(e)}")
            return False

    # ========== ПРОЕКТЫ ==========

    def get_projects(self, limit=100):
        """Получает список проектов"""
        logger.debug("get_projects: запрос списка проектов")
        try:
            response = requests.get(
                f'{self.base_url}/projects',
                params={'includeDeleted': 'false', 'limit': limit},
                headers=self.get_headers(),
                timeout=10
            )

            logger.debug(f"get_projects: статус ответа {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                projects = data.get('content', [])
                logger.info(f"get_projects: получено {len(projects)} проектов")
                return True, projects
            else:
                logger.error(f"get_projects: ошибка {response.status_code}")
                return False, f"Ошибка {response.status_code}"

        except Exception as e:
            logger.error(f"get_projects: исключение: {str(e)}")
            logger.error(traceback.format_exc())
            return False, str(e)

    # ========== ДОСКИ ==========

    def get_boards(self, limit=100):
        """Получает список всех досок"""
        logger.debug("get_boards: запрос списка всех досок")
        try:
            response = requests.get(
                f'{self.base_url}/boards',
                params={'limit': limit},
                headers=self.get_headers(),
                timeout=10
            )

            logger.debug(f"get_boards: статус ответа {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                boards = data.get('content', [])
                logger.info(f"get_boards: получено {len(boards)} досок")
                return True, boards
            else:
                logger.error(f"get_boards: ошибка {response.status_code}")
                return False, f"Ошибка {response.status_code}"

        except Exception as e:
            logger.error(f"get_boards: исключение: {str(e)}")
            return False, str(e)

    def get_boards_by_project(self, project_id, limit=100):
        """Получает список досок для конкретного проекта"""
        logger.debug(f"get_boards_by_project: запрос досок для проекта {project_id}")
        try:
            response = requests.get(
                f'{self.base_url}/boards',
                params={'projectId': project_id, 'limit': limit},
                headers=self.get_headers(),
                timeout=10
            )

            logger.debug(f"get_boards_by_project: статус ответа {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                boards = data.get('content', [])
                logger.info(f"get_boards_by_project: получено {len(boards)} досок")
                return True, boards
            else:
                logger.error(f"get_boards_by_project: ошибка {response.status_code}")
                return False, f"Ошибка {response.status_code}"

        except Exception as e:
            logger.error(f"get_boards_by_project: исключение: {str(e)}")
            return False, str(e)

    # ========== КОЛОНКИ ==========

    def get_columns(self, board_id, limit=100):
        """Получает список колонок на доске"""
        logger.debug(f"get_columns: запрос колонок для доски {board_id}")
        try:
            response = requests.get(
                f'{self.base_url}/columns',
                params={'boardId': board_id, 'limit': limit},
                headers=self.get_headers(),
                timeout=10
            )

            logger.debug(f"get_columns: статус ответа {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                columns = data.get('content', [])
                logger.info(f"get_columns: получено {len(columns)} колонок")
                return True, columns
            else:
                logger.error(f"get_columns: ошибка {response.status_code}")
                return False, f"Ошибка {response.status_code}"

        except Exception as e:
            logger.error(f"get_columns: исключение: {str(e)}")
            return False, str(e)

    # ========== ЗАДАЧИ ==========

    def create_task(self, column_id, title, description=""):
        """
        Создает задачу в Yougile

        Args:
            column_id: ID колонки
            title: Заголовок задачи
            description: Описание задачи

        Returns:
            tuple: (success, task_id or error_message)
        """
        logger.info(f"create_task: создание задачи '{title[:30]}...' в колонке {column_id}")
        try:
            # Формируем данные для создания задачи
            task_data = {
                "title": title,
                "columnId": column_id,
                "description": description,
                "archived": False,
                "completed": False,
                "subtasks": [],
                "assigned": [],
                "checklists": [],
                "stickers": {}
            }

            response = requests.post(
                f'{self.base_url}/tasks',
                json=task_data,
                headers=self.get_headers(),
                timeout=10
            )

            logger.debug(f"create_task: статус ответа {response.status_code}")

            if response.status_code == 201:
                data = response.json()
                task_id = data.get('id')
                logger.info(f"create_task: задача успешно создана с ID {task_id}")
                return True, task_id
            else:
                error_data = response.json()
                error_msg = error_data.get('message', 'Неизвестная ошибка')
                logger.error(f"create_task: ошибка {response.status_code}: {error_msg}")
                return False, f"Ошибка {response.status_code}: {error_msg}"

        except requests.exceptions.ConnectionError:
            logger.error("create_task: ошибка подключения к серверу Yougile")
            return False, "Ошибка подключения к серверу Yougile"
        except requests.exceptions.Timeout:
            logger.error("create_task: превышен таймаут соединения")
            return False, "Превышен таймаут соединения"
        except Exception as e:
            logger.error(f"create_task: исключение: {str(e)}")
            logger.error(traceback.format_exc())
            return False, str(e)

    # ========== УПРАВЛЕНИЕ ТОКЕНАМИ ==========

    def load_tokens(self):
        """Загружает сохраненные токены"""
        logger.debug(f"load_tokens: загрузка из файла {self.token_file}")
        try:
            if os.path.exists(self.token_file):
                with open(self.token_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    logger.info(f"load_tokens: загружено {len(data)} записей")
                    logger.debug(f"load_tokens: ключи в файле: {list(data.keys())}")
                    return data
            else:
                logger.info(f"load_tokens: файл {self.token_file} не существует")
        except Exception as e:
            logger.error(f"load_tokens: ошибка загрузки: {e}")
            logger.error(traceback.format_exc())
        return {}

    def save_token(self, user_id, company_id, login, api_key):
        """Сохраняет токен для пользователя"""
        logger.info(f"save_token: сохранение токена для пользователя {user_id}")
        tokens = self.load_tokens()
        tokens[str(user_id)] = {
            "company_id": company_id,
            "login": login,
            "api_key": api_key,
            "created_at": datetime.now().isoformat()
        }
        try:
            with open(self.token_file, 'w', encoding='utf-8') as f:
                json.dump(tokens, f, ensure_ascii=False, indent=2)
            logger.info(f"save_token: токен успешно сохранен")
            return True
        except Exception as e:
            logger.error(f"save_token: ошибка сохранения: {e}")
            logger.error(traceback.format_exc())
            return False

    def get_user_token(self, user_id):
        """Получает токен для пользователя"""
        logger.debug(f"get_user_token: поиск токена для пользователя {user_id}")
        tokens = self.load_tokens()
        token_data = tokens.get(str(user_id))
        if token_data:
            logger.info(f"get_user_token: найден токен для {token_data.get('login')}")
            logger.debug(
                f"get_user_token: данные токена: company_id={token_data.get('company_id')}, api_key={token_data.get('api_key', '')[:10]}...")
        else:
            logger.info(f"get_user_token: токен для пользователя {user_id} не найден")
        return token_data

    def remove_token(self, user_id):
        """Удаляет токен пользователя"""
        logger.info(f"remove_token: удаление токена для пользователя {user_id}")
        tokens = self.load_tokens()
        if str(user_id) in tokens:
            del tokens[str(user_id)]
            try:
                with open(self.token_file, 'w', encoding='utf-8') as f:
                    json.dump(tokens, f, ensure_ascii=False, indent=2)
                logger.info(f"remove_token: токен удален")
                return True
            except Exception as e:
                logger.error(f"remove_token: ошибка удаления: {e}")
        else:
            logger.warning(f"remove_token: токен для пользователя {user_id} не найден")
        return False

    def set_current_user(self, user_id, company_id, login, api_key):
        """Устанавливает текущего пользователя"""
        logger.info(f"set_current_user: установка пользователя {login} (ID: {user_id})")
        self.current_user = user_id
        self.company_id = company_id
        self.login = login
        self.api_key = api_key
        self.save_token(user_id, company_id, login, api_key)

    def logout(self, user_id):
        """Выход из аккаунта"""
        logger.info(f"logout: выход пользователя {user_id}")
        if self.current_user == user_id:
            logger.debug("logout: очистка текущего пользователя")
            self.current_user = None
            self.company_id = None
            self.login = None
            self.api_key = None
        self.remove_token(user_id)


class YougileAuthDialog:
    """Диалог авторизации в Yougile"""

    def __init__(self, parent, callback=None):
        self.parent = parent
        self.callback = callback
        self.result = None
        self.yougile_api = YougileAPI()
        self.logger = logging.getLogger('YougileAuthDialog')

        self.dialog = Toplevel(parent)
        self.dialog.title("Авторизация в Yougile")
        self.dialog.geometry("500x400")
        self.dialog.transient(parent)
        self.dialog.grab_set()

        self.setup_ui()
        self.center_window()

    def center_window(self):
        """Центрирует окно относительно родительского"""
        self.dialog.update_idletasks()

        parent_x = self.parent.winfo_x()
        parent_y = self.parent.winfo_y()
        parent_width = self.parent.winfo_width()
        parent_height = self.parent.winfo_height()

        dialog_width = self.dialog.winfo_width()
        dialog_height = self.dialog.winfo_height()

        x = parent_x + (parent_width // 2) - (dialog_width // 2)
        y = parent_y + (parent_height // 2) - (dialog_height // 2)

        self.dialog.geometry(f"+{x}+{y}")

    def setup_ui(self):
        """Создает интерфейс диалога"""
        # Заголовок
        title_label = Label(
            self.dialog,
            text="🔐 Авторизация в Yougile",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=10)

        # Информация
        info_text = (
            "Для создания API ключа введите:\n\n"
            "1️⃣ **ID компании** - можно найти в настройках Yougile\n"
            "   или нажать Ctrl+Alt+Q (Windows/Linux) / Cmd+Option+Q (Mac)\n\n"
            "2️⃣ **Email/логин** от аккаунта Yougile\n\n"
            "3️⃣ **Пароль** от аккаунта Yougile"
        )
        info_label = Label(self.dialog, text=info_text, justify=tk.LEFT, font=('Arial', 9))
        info_label.pack(pady=10, padx=20)

        # Фрейм для полей ввода
        frame = Frame(self.dialog)
        frame.pack(pady=10, padx=20, fill=tk.X)

        # ID компании
        Label(frame, text="ID компании:", font=('Arial', 10)).grid(row=0, column=0, sticky=tk.W, pady=5)
        self.company_entry = Entry(frame, width=40)
        self.company_entry.grid(row=0, column=1, pady=5, padx=5)

        # Логин
        Label(frame, text="Email/логин:", font=('Arial', 10)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.login_entry = Entry(frame, width=40)
        self.login_entry.grid(row=1, column=1, pady=5, padx=5)

        # Пароль
        Label(frame, text="Пароль:", font=('Arial', 10)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.password_entry = Entry(frame, width=40, show="*")
        self.password_entry.grid(row=2, column=1, pady=5, padx=5)

        # Запомнить меня
        self.remember_var = BooleanVar(value=True)
        remember_cb = Checkbutton(
            frame,
            text="Запомнить меня",
            variable=self.remember_var,
            font=('Arial', 9)
        )
        remember_cb.grid(row=3, column=0, columnspan=2, pady=5)

        # Кнопки
        button_frame = Frame(self.dialog)
        button_frame.pack(pady=20)

        Button(
            button_frame,
            text="✅ Авторизоваться",
            command=self.authenticate,
            width=15,
            bg="#4CAF50",
            fg="white"
        ).pack(side=tk.LEFT, padx=5)

        Button(
            button_frame,
            text="✕ Отмена",
            command=self.dialog.destroy,
            width=15,
            bg="#f44336",
            fg="white"
        ).pack(side=tk.LEFT, padx=5)

    def authenticate(self):
        """Выполняет аутентификацию"""
        company_id = self.company_entry.get().strip()
        login = self.login_entry.get().strip()
        password = self.password_entry.get()

        self.logger.info(f"authenticate: попытка авторизации для {login}")

        if not company_id or not login or not password:
            self.logger.warning("authenticate: не все поля заполнены")
            messagebox.showerror("Ошибка", "Заполните все поля")
            return

        # Показываем индикатор загрузки
        self.show_loading()

        # Выполняем аутентификацию
        success, result = self.yougile_api.create_api_key(company_id, login, password)

        # Закрываем индикатор
        self.hide_loading()

        if success:
            api_key = result
            self.logger.info(f"authenticate: успешная авторизация, получен ключ {api_key[:10]}...")

            # Сохраняем результат
            self.result = {
                "company_id": company_id,
                "login": login,
                "api_key": api_key,
                "remember": self.remember_var.get()
            }

            messagebox.showinfo("Успех", "Авторизация в Yougile выполнена успешно!")

            if self.callback:
                self.callback(self.result)

            self.dialog.destroy()
        else:
            self.logger.error(f"authenticate: ошибка авторизации: {result}")
            messagebox.showerror("Ошибка авторизации", result)

    def show_loading(self):
        """Показывает индикатор загрузки"""
        self.loading_label = Label(self.dialog, text="Подключение к Yougile...", font=('Arial', 9, 'italic'))
        self.loading_label.pack()
        self.dialog.update()

    def hide_loading(self):
        """Скрывает индикатор загрузки"""
        if hasattr(self, 'loading_label'):
            self.loading_label.destroy()


# Класс для обратной совместимости
class YougileBoardSelector:
    """Класс для обратной совместимости"""

    def __init__(self, parent, auth_instance, callback=None):
        logger = logging.getLogger('YougileBoardSelector')
        logger.info("YougileBoardSelector вызван (обратная совместимость)")
        messagebox.showinfo("Информация", "Этот функционал был перемещен в редактор проекта")
        if callback:
            callback(None)