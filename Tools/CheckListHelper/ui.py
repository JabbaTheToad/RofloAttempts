import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import os
import logging
import subprocess
import platform
import getpass
from datetime import datetime
from config import Config, get_exports_dir
from models import ProjectModel
from templates import TemplateManager
from milestones import MilestoneManager
from checklist_ui import ChecklistTab, BulkOperationsPanel, StatsPanel
from export import ExportManager
from yougile_auth import YougileAPI, YougileAuthDialog


class ChecklistApp:
    def __init__(self, root):
        self.root = root
        self.root.title(Config.APP_TITLE)
        self.root.geometry(Config.APP_GEOMETRY)

        # Применяем тему
        self.apply_theme()

        # Инициализация менеджеров
        self.project_model = ProjectModel()
        self.template_manager = TemplateManager()
        self.milestone_manager = MilestoneManager()
        self.export_manager = ExportManager()

        # Инициализация Yougile API
        self.yougile_api = YougileAPI()

        # Загружаем токен Yougile
        self.load_yougile_token()

        # Загружаем данные
        self.project_model.load_data()

        # UI элементы
        self.projects_tree = None
        self.type_label = None
        self.current_name_label = None
        self.current_version_label = None
        self.current_milestone_label = None
        self.notebook = None
        self.checklist_tabs = {}
        self.bulk_panel = None
        self.stats_panel = None
        self.is_loading = False
        self.left_panel_visible = True
        self.left_content = None
        self.left_header = None
        self.main_frame = None
        self.toggle_btn = None
        self.theme_btn = None

        # Переменная для пути экспорта
        self.exports_dir = tk.StringVar(value=get_exports_dir())

        # Создаем интерфейс
        self.setup_ui()

    def get_permanent_user_id(self):
        """
        Возвращает постоянный идентификатор пользователя на основе имени пользователя и компьютера
        """
        try:
            # Получаем имя пользователя системы
            username = getpass.getuser()
            # Получаем имя компьютера
            hostname = platform.node()
            # Создаем постоянный ID
            permanent_id = f"{username}@{hostname}"
            logger = logging.getLogger('ChecklistApp.Yougile')
            logger.info(f"Постоянный ID пользователя: {permanent_id}")
            return permanent_id
        except Exception as e:
            logger.error(f"Ошибка получения постоянного ID: {e}")
            # Запасной вариант - используем фиксированное значение
            return "default_user"

    def load_yougile_token(self):
        """Загружает сохраненный токен Yougile при запуске"""
        logger = logging.getLogger('ChecklistApp.Yougile')

        logger.info("=" * 50)
        logger.info("ЗАГРУЗКА ТОКЕНА YOUGILE")
        logger.info("=" * 50)

        # Используем постоянный ID вместо id(self.root)
        user_id = self.get_permanent_user_id()
        logger.info(f"Постоянный ID пользователя: {user_id}")

        # Загружаем токен из файла
        saved_token = self.yougile_api.get_user_token(user_id)

        if saved_token:
            logger.info(f"Найден сохраненный токен для пользователя: {saved_token.get('login')}")
            logger.info(f"Company ID: {saved_token.get('company_id')}")
            logger.info(f"API ключ: {saved_token.get('api_key', '')[:20]}...")
            logger.info(f"Создан: {saved_token.get('created_at')}")

            # Проверяем, работает ли токен
            logger.info("Проверка работоспособности токена...")
            token_works = self.yougile_api.test_token(saved_token['api_key'])

            if token_works:
                logger.info("✅ Токен работает, устанавливаем текущего пользователя")
                self.yougile_api.set_current_user(
                    user_id,
                    saved_token['company_id'],
                    saved_token['login'],
                    saved_token['api_key']
                )
                logger.info(f"✅ Авторизация Yougile загружена для пользователя {saved_token['login']}")
                return True
            else:
                logger.warning("❌ Токен не работает, удаляем его")
                self.yougile_api.remove_token(user_id)
        else:
            logger.warning("❌ Сохраненный токен не найден")
            logger.info(f"Проверка файла {self.yougile_api.token_file}:")
            if os.path.exists(self.yougile_api.token_file):
                logger.info(f"Файл существует, размер: {os.path.getsize(self.yougile_api.token_file)} байт")
                try:
                    with open(self.yougile_api.token_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                        logger.debug(f"Содержимое файла: {content[:200]}...")
                except Exception as e:
                    logger.error(f"Ошибка чтения файла: {e}")
            else:
                logger.info(f"Файл {self.yougile_api.token_file} не существует")

        logger.info("ℹ️ Авторизация Yougile не найдена")
        return False

    def apply_theme(self):
        """Применяет текущую тему к корневому окну"""
        self.root.configure(bg=Config.current_theme["bg"])

        # Настройка стилей для ttk виджетов
        style = ttk.Style()

        # Определяем доступные темы
        available_themes = style.theme_names()
        if 'clam' in available_themes:
            style.theme_use('clam')

        # Настраиваем цвета для различных элементов
        style.configure(".",
                        background=Config.current_theme["bg"],
                        foreground=Config.current_theme["fg"],
                        fieldbackground=Config.current_theme["entry_bg"],
                        selectbackground=Config.current_theme["select_bg"],
                        selectforeground=Config.current_theme["select_fg"])

        style.configure("TLabel",
                        background=Config.current_theme["bg"],
                        foreground=Config.current_theme["fg"])

        style.configure("TFrame",
                        background=Config.current_theme["bg"])

        style.configure("TLabelframe",
                        background=Config.current_theme["bg"],
                        foreground=Config.current_theme["fg"])

        style.configure("TLabelframe.Label",
                        background=Config.current_theme["bg"],
                        foreground=Config.current_theme["fg"])

        style.configure("TButton",
                        background=Config.current_theme["button_bg"],
                        foreground=Config.current_theme["button_fg"],
                        bordercolor=Config.current_theme["separator"],
                        focuscolor=Config.current_theme["select_bg"])

        style.map("TButton",
                  background=[('active', Config.current_theme["hover_bg"])],
                  foreground=[('active', Config.current_theme["fg"])])

        style.configure("TEntry",
                        fieldbackground=Config.current_theme["entry_bg"],
                        foreground=Config.current_theme["entry_fg"],
                        insertcolor=Config.current_theme["fg"])

        style.configure("TCombobox",
                        fieldbackground=Config.current_theme["entry_bg"],
                        foreground=Config.current_theme["entry_fg"],
                        selectbackground=Config.current_theme["select_bg"],
                        selectforeground=Config.current_theme["select_fg"])

        style.configure("TNotebook",
                        background=Config.current_theme["notebook_bg"],
                        foreground=Config.current_theme["notebook_fg"])

        style.configure("TNotebook.Tab",
                        background=Config.current_theme["button_bg"],
                        foreground=Config.current_theme["button_fg"],
                        padding=[10, 2])

        style.map("TNotebook.Tab",
                  background=[('selected', Config.current_theme["notebook_select_bg"])],
                  foreground=[('selected', Config.current_theme["notebook_select_fg"])])

        style.configure("Treeview",
                        background=Config.current_theme["tree_bg"],
                        foreground=Config.current_theme["tree_fg"],
                        fieldbackground=Config.current_theme["tree_bg"],
                        selectbackground=Config.current_theme["tree_select_bg"],
                        selectforeground=Config.current_theme["tree_select_fg"])

        style.configure("Treeview.Heading",
                        background=Config.current_theme["button_bg"],
                        foreground=Config.current_theme["button_fg"])

        style.map("Treeview",
                  background=[('selected', Config.current_theme["tree_select_bg"])],
                  foreground=[('selected', Config.current_theme["tree_select_fg"])])

        style.configure("Vertical.TScrollbar",
                        background=Config.current_theme["button_bg"],
                        troughcolor=Config.current_theme["bg"],
                        arrowcolor=Config.current_theme["fg"])

        style.configure("Horizontal.TScrollbar",
                        background=Config.current_theme["button_bg"],
                        troughcolor=Config.current_theme["bg"],
                        arrowcolor=Config.current_theme["fg"])

        style.configure("TSeparator",
                        background=Config.current_theme["separator"])

        # Стили для прогресс-бара
        style.configure("green.Horizontal.TProgressbar",
                        background=Config.current_theme["status_done"],
                        troughcolor=Config.current_theme["bg"])
        style.configure("yellow.Horizontal.TProgressbar",
                        background="#FFC107",
                        troughcolor=Config.current_theme["bg"])
        style.configure("red.Horizontal.TProgressbar",
                        background=Config.current_theme["status_bug"],
                        troughcolor=Config.current_theme["bg"])

        # Стили для кнопок массовых операций
        style.configure("Success.TButton",
                        background=Config.current_theme["status_done"],
                        foreground="white")
        style.configure("Warning.TButton",
                        background="#FFC107",
                        foreground="black")
        style.configure("Danger.TButton",
                        background=Config.current_theme["status_bug"],
                        foreground="white")

    def toggle_theme(self):
        """Переключает тему и обновляет интерфейс"""
        Config.toggle_theme()
        self.apply_theme()

        # Обновляем все дочерние окна
        self.update_widgets_theme(self.root)

        # Обновляем кнопку темы
        theme_text = "🌙 Тёмная тема" if Config.current_theme["name"] == "Светлая" else "☀️ Светлая тема"
        self.theme_btn.config(text=theme_text)

        # Перерисовываем текущие чек-листы
        if hasattr(self, 'checklist_tabs'):
            for tab in self.checklist_tabs.values():
                if hasattr(tab, 'update_theme'):
                    tab.update_theme()

    def update_widgets_theme(self, widget):
        """Рекурсивно обновляет тему для всех виджетов"""
        try:
            if isinstance(widget, (tk.Label, tk.Button, tk.Frame, tk.Canvas, tk.Text)):
                if isinstance(widget, tk.Label):
                    widget.configure(bg=Config.current_theme["bg"],
                                     fg=Config.current_theme["fg"])
                elif isinstance(widget, tk.Button):
                    widget.configure(bg=Config.current_theme["button_bg"],
                                     fg=Config.current_theme["button_fg"],
                                     activebackground=Config.current_theme["hover_bg"])
                elif isinstance(widget, tk.Frame):
                    widget.configure(bg=Config.current_theme["bg"])
                elif isinstance(widget, tk.Canvas):
                    widget.configure(bg=Config.current_theme["bg"])
                elif isinstance(widget, tk.Text):
                    widget.configure(bg=Config.current_theme["entry_bg"],
                                     fg=Config.current_theme["entry_fg"],
                                     insertbackground=Config.current_theme["fg"])
        except:
            pass

        # Рекурсивно обновляем дочерние виджеты
        for child in widget.winfo_children():
            self.update_widgets_theme(child)

    def setup_ui(self):
        """Создание пользовательского интерфейса"""
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Верхняя панель с кнопкой темы
        top_bar = ttk.Frame(self.main_frame)
        top_bar.pack(fill=tk.X, pady=(0, 10))

        theme_text = "🌙 Тёмная тема" if Config.current_theme["name"] == "Светлая" else "☀️ Светлая тема"
        self.theme_btn = ttk.Button(top_bar, text=theme_text,
                                    command=self.toggle_theme)
        self.theme_btn.pack(side=tk.RIGHT)

        # Основной контейнер для левой и правой панелей
        content_frame = ttk.Frame(self.main_frame)
        content_frame.pack(fill=tk.BOTH, expand=True)

        # Левая панель (с кнопкой в заголовке)
        self.setup_left_panel(content_frame)

        # Правая панель
        self.setup_right_panel(content_frame)

        # Обновляем дерево проектов
        self.update_projects_tree()

    def setup_left_panel(self, parent):
        """Создание левой панели с деревом проектов"""
        left_container = ttk.Frame(parent)
        left_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=False, padx=(0, 10))

        # Верхняя панель с заголовком и кнопкой (всегда видна)
        header_frame = ttk.Frame(left_container)
        header_frame.pack(fill=tk.X, pady=(0, 5))

        # Кнопка переключения (всегда справа)
        self.toggle_btn = ttk.Button(header_frame, text="◀", width=3,
                                     command=self.toggle_left_panel)
        self.toggle_btn.pack(side=tk.RIGHT)

        # Заголовок (будет скрываться)
        self.left_header = ttk.Frame(header_frame)
        self.left_header.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Label(self.left_header, text="Проекты и объекты",
                  font=('Arial', 10, 'bold')).pack(side=tk.LEFT)

        # Контейнер для остального содержимого (будет скрываться)
        self.left_content = ttk.Frame(left_container)
        self.left_content.pack(fill=tk.BOTH, expand=True)

        # Кнопки управления
        btn_frame = ttk.Frame(self.left_content)
        btn_frame.pack(fill=tk.X, pady=5)

        ttk.Button(btn_frame, text="➕ Проект",
                   command=self.add_project_dialog).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="➕ Объект",
                   command=self.add_object_dialog).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="✏️ Редактировать",
                   command=self.edit_item_dialog).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🗑️ Удалить",
                   command=self.delete_item).pack(side=tk.LEFT, padx=2)

        # Дерево проектов с прокруткой
        tree_frame = ttk.Frame(self.left_content)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        tree_scrollbar = ttk.Scrollbar(tree_frame)
        tree_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.projects_tree = ttk.Treeview(tree_frame, columns=("version", "template", "milestone"),
                                          selectmode="browse",
                                          yscrollcommand=tree_scrollbar.set,
                                          height=25)
        self.projects_tree.heading("#0", text="Название")
        self.projects_tree.heading("version", text="Версия")
        self.projects_tree.heading("template", text="Шаблон")
        self.projects_tree.heading("milestone", text="Этап")
        self.projects_tree.column("#0", width=Config.TREE_COLUMN_WIDTHS["name"])
        self.projects_tree.column("version", width=Config.TREE_COLUMN_WIDTHS["version"])
        self.projects_tree.column("template", width=Config.TREE_COLUMN_WIDTHS["template"])
        self.projects_tree.column("milestone", width=100)

        self.projects_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scrollbar.config(command=self.projects_tree.yview)

        self.projects_tree.bind('<<TreeviewSelect>>', self.on_tree_select)
        self.projects_tree.bind('<Double-Button-1>', self.on_item_double_click)

    def toggle_left_panel(self):
        """Скрывает или показывает содержимое левой панели"""
        if self.left_panel_visible:
            # Скрываем заголовок и содержимое
            self.left_header.pack_forget()
            self.left_content.pack_forget()
            self.toggle_btn.config(text="▶")
            self.left_panel_visible = False
        else:
            # Показываем заголовок и содержимое
            self.left_header.pack(side=tk.LEFT, fill=tk.X, expand=True)
            self.left_content.pack(fill=tk.BOTH, expand=True)
            self.toggle_btn.config(text="◀")
            self.left_panel_visible = True

    def on_item_double_click(self, event):
        """Обработчик двойного клика по элементу"""
        self.edit_item_dialog()

    def edit_item_dialog(self):
        """Диалог редактирования выбранного элемента"""
        selection = self.projects_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите элемент для редактирования")
            return

        item = selection[0]
        parent = self.projects_tree.parent(item)

        if not parent:  # Проект
            self.edit_project_dialog()
        else:  # Объект
            self.edit_object_dialog()

    def edit_project_dialog(self):
        """Диалог редактирования проекта с поддержкой Yougile"""
        if not self.project_model.current_project:
            messagebox.showwarning("Внимание", "Сначала выберите проект")
            return

        project_name = self.project_model.current_project
        project_data = self.project_model.projects[project_name]

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Редактирование проекта: {project_name}")
        dialog.geometry("500x550")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        # Основной контейнер с прокруткой
        main_canvas = tk.Canvas(dialog, highlightthickness=0)
        main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        main_scrollbar = ttk.Scrollbar(dialog, orient=tk.VERTICAL, command=main_canvas.yview)
        main_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        main_canvas.configure(yscrollcommand=main_scrollbar.set)

        content_frame = ttk.Frame(main_canvas)
        main_canvas.create_window((0, 0), window=content_frame, anchor="nw")

        def configure_content(event):
            main_canvas.configure(scrollregion=main_canvas.bbox("all"))
            main_canvas.itemconfig("inner_frame", width=main_canvas.winfo_width())

        content_frame.bind("<Configure>", configure_content)
        main_canvas.bind("<Configure>", lambda e: main_canvas.itemconfig("inner_frame", width=e.width))

        # Название проекта
        ttk.Label(content_frame, text="Название проекта:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        name_entry = ttk.Entry(content_frame, width=50)
        name_entry.insert(0, project_name)
        name_entry.pack(pady=5, padx=10)

        # Версия проекта
        ttk.Label(content_frame, text="Версия проекта:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        version_entry = ttk.Entry(content_frame, width=50)
        version_entry.insert(0, project_data.get("version", "1.0.0"))
        version_entry.pack(pady=5, padx=10)

        # Шаблон чек-листов
        ttk.Label(content_frame, text="Шаблон чек-листов:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        template_combo = ttk.Combobox(content_frame, values=self.template_manager.get_template_names(),
                                      state="readonly", width=47)
        template_combo.set(project_data.get("template", ""))
        template_combo.pack(pady=5, padx=10)

        # Этап разработки
        ttk.Label(content_frame, text="Текущий этап разработки:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        milestone_combo = ttk.Combobox(content_frame, values=[""] + self.milestone_manager.get_milestone_names(),
                                       state="readonly", width=47)
        milestone_combo.set(project_data.get("current_milestone", ""))
        milestone_combo.pack(pady=5, padx=10)

        # Yougile интеграция
        yougile_frame = ttk.LabelFrame(content_frame, text="Интеграция с Yougile", padding="10")
        yougile_frame.pack(fill=tk.X, padx=10, pady=10)

        # Используем постоянный ID вместо id(self.root)
        user_id = self.get_permanent_user_id()
        saved_token = self.yougile_api.get_user_token(user_id)

        yougile_config = project_data.get("yougile", {})

        if saved_token and self.yougile_api.api_key:
            # Убеждаемся, что API ключ установлен
            self.yougile_api.api_key = saved_token['api_key']

            # Переменные для хранения выбранных значений
            selected_project_id = tk.StringVar(value=yougile_config.get("project_id", ""))
            selected_board_id = tk.StringVar(value=yougile_config.get("board_id", ""))
            selected_column_id = tk.StringVar(value=yougile_config.get("column_id", ""))

            # Списки для хранения данных
            projects_list = []
            boards_list = []
            columns_list = []

            # Загружаем проекты
            def load_projects():
                nonlocal projects_list
                try:
                    success, projects = self.yougile_api.get_projects()
                    if success:
                        projects_list = projects
                        project_combo['values'] = [p.get('title', 'Без названия') for p in projects]

                        # Устанавливаем выбранный проект
                        if selected_project_id.get():
                            for i, p in enumerate(projects):
                                if p.get('id') == selected_project_id.get():
                                    project_combo.current(i)
                                    load_boards(p.get('id'))
                                    break
                    else:
                        print(f"Ошибка загрузки проектов: {projects}")
                except Exception as e:
                    print(f"Исключение при загрузке проектов: {e}")

            # Загружаем доски для выбранного проекта
            def load_boards(project_id):
                nonlocal boards_list
                try:
                    success, boards = self.yougile_api.get_boards_by_project(project_id)
                    if success:
                        boards_list = boards
                        board_combo['values'] = [b.get('title', 'Без названия') for b in boards]
                        board_combo.set('')
                        selected_board_id.set('')

                        # Устанавливаем выбранную доску
                        if yougile_config.get("board_id"):
                            for i, b in enumerate(boards):
                                if b.get('id') == yougile_config.get("board_id"):
                                    board_combo.current(i)
                                    selected_board_id.set(b.get('id'))
                                    load_columns(b.get('id'))
                                    break
                    else:
                        print(f"Ошибка загрузки досок: {boards}")
                except Exception as e:
                    print(f"Ошибка загрузки досок: {e}")

            # Загружаем колонки для выбранной доски
            def load_columns(board_id):
                nonlocal columns_list
                try:
                    success, columns = self.yougile_api.get_columns(board_id)
                    if success:
                        columns_list = columns
                        column_combo['values'] = [c.get('title', 'Без названия') for c in columns]
                        column_combo.set('')
                        selected_column_id.set('')

                        # Устанавливаем выбранную колонку
                        if yougile_config.get("column_id"):
                            for i, c in enumerate(columns):
                                if c.get('id') == yougile_config.get("column_id"):
                                    column_combo.current(i)
                                    selected_column_id.set(c.get('id'))
                                    break
                    else:
                        print(f"Ошибка загрузки колонок: {columns}")
                except Exception as e:
                    print(f"Ошибка загрузки колонок: {e}")

            # Обработчики выбора
            def on_project_select(event):
                selection = project_combo.current()
                if selection >= 0 and selection < len(projects_list):
                    project = projects_list[selection]
                    selected_project_id.set(project.get('id'))
                    load_boards(project.get('id'))

            def on_board_select(event):
                selection = board_combo.current()
                if selection >= 0 and selection < len(boards_list):
                    board = boards_list[selection]
                    selected_board_id.set(board.get('id'))
                    load_columns(board.get('id'))

            def on_column_select(event):
                selection = column_combo.current()
                if selection >= 0 and selection < len(columns_list):
                    column = columns_list[selection]
                    selected_column_id.set(column.get('id'))

            # Создаем выпадающие списки
            ttk.Label(yougile_frame, text="Выберите проект:").pack(anchor=tk.W, pady=2)
            project_combo = ttk.Combobox(yougile_frame, state="readonly", width=50)
            project_combo.pack(fill=tk.X, pady=2)
            project_combo.bind('<<ComboboxSelected>>', on_project_select)

            ttk.Label(yougile_frame, text="Выберите доску:").pack(anchor=tk.W, pady=2)
            board_combo = ttk.Combobox(yougile_frame, state="readonly", width=50)
            board_combo.pack(fill=tk.X, pady=2)
            board_combo.bind('<<ComboboxSelected>>', on_board_select)

            ttk.Label(yougile_frame, text="Выберите колонку:").pack(anchor=tk.W, pady=2)
            column_combo = ttk.Combobox(yougile_frame, state="readonly", width=50)
            column_combo.pack(fill=tk.X, pady=2)
            column_combo.bind('<<ComboboxSelected>>', on_column_select)

            # Кнопка обновления
            ttk.Button(yougile_frame, text="🔄 Обновить списки", command=load_projects).pack(pady=5)

            # Загружаем проекты
            load_projects()

        else:
            # Если не авторизован, показываем сообщение
            ttk.Label(yougile_frame,
                      text="Для использования интеграции с Yougile необходимо авторизоваться в настройках.",
                      wraplength=400).pack(pady=10)

            ttk.Button(yougile_frame, text="🔑 Перейти к настройкам",
                       command=self.show_settings_dialog).pack(pady=5)

        # Информация о Yougile
        info_label = ttk.Label(yougile_frame,
                               text="При пометке пункта как BUG будет создаваться задача в Yougile",
                               font=('Arial', 9, 'italic'), foreground="gray")
        info_label.pack(pady=5)

        # Кнопки
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=20)

        def save():
            new_name = name_entry.get().strip()
            new_version = version_entry.get().strip()
            new_template = template_combo.get()
            new_milestone = milestone_combo.get() if milestone_combo.get() else None

            # Сохраняем настройки Yougile
            yougile_config = {}

            if saved_token and self.yougile_api.api_key:
                yougile_config = {
                    "project_id": selected_project_id.get(),
                    "project_name": project_combo.get() if project_combo.get() else "",
                    "board_id": selected_board_id.get(),
                    "board_name": board_combo.get() if board_combo.get() else "",
                    "column_id": selected_column_id.get(),
                    "column_name": column_combo.get() if column_combo.get() else "",
                    "api_key": saved_token['api_key'],
                    "login": saved_token['login']
                }

            if not new_name:
                messagebox.showerror("Ошибка", "Введите название проекта")
                return

            if not new_template:
                messagebox.showerror("Ошибка", "Выберите шаблон")
                return

            # Если название изменилось
            if new_name != project_name:
                if not self.project_model.rename_project(project_name, new_name):
                    messagebox.showerror("Ошибка", "Проект с таким названием уже существует")
                    return
                self.project_model.current_project = new_name

            # Обновляем версию
            self.project_model.projects[self.project_model.current_project]["version"] = new_version

            # Обновляем этап
            self.project_model.set_project_current_milestone(self.project_model.current_project, new_milestone)

            # Обновляем настройки Yougile
            self.project_model.update_yougile_config(self.project_model.current_project, yougile_config)

            # Если шаблон изменился
            if new_template != project_data.get("template"):
                self.apply_template_to_project_internal(new_template)
            else:
                self.project_model.save_data()
                self.update_projects_tree()

                # Обновляем отображение
                self.current_name_label.config(text=self.project_model.current_project)
                self.current_version_label.config(text=new_version)
                if new_milestone:
                    self.current_milestone_label.config(text=new_milestone)
                else:
                    self.current_milestone_label.config(text="—")

            dialog.destroy()
            messagebox.showinfo("Успех", "Проект успешно обновлен")

        ttk.Button(button_frame, text="💾 Сохранить", command=save, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✕ Отмена", command=dialog.destroy, width=20).pack(side=tk.LEFT, padx=5)

    def edit_object_dialog(self):
        """Диалог редактирования объекта с поддержкой Yougile"""
        if not self.project_model.current_project or not self.project_model.current_object:
            messagebox.showwarning("Внимание", "Сначала выберите объект")
            return

        project_name = self.project_model.current_project
        object_name = self.project_model.current_object
        object_data = self.project_model.projects[project_name]["objects"][object_name]

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Редактирование объекта: {object_name}")
        dialog.geometry("450x350")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        # Основной контейнер с прокруткой
        main_canvas = tk.Canvas(dialog, highlightthickness=0)
        main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        main_scrollbar = ttk.Scrollbar(dialog, orient=tk.VERTICAL, command=main_canvas.yview)
        main_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        main_canvas.configure(yscrollcommand=main_scrollbar.set)

        content_frame = ttk.Frame(main_canvas)
        main_canvas.create_window((0, 0), window=content_frame, anchor="nw")

        def configure_content(event):
            main_canvas.configure(scrollregion=main_canvas.bbox("all"))
            main_canvas.itemconfig("inner_frame", width=main_canvas.winfo_width())

        content_frame.bind("<Configure>", configure_content)
        main_canvas.bind("<Configure>", lambda e: main_canvas.itemconfig("inner_frame", width=e.width))

        # Название объекта
        ttk.Label(content_frame, text="Название объекта:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        name_entry = ttk.Entry(content_frame, width=50)
        name_entry.insert(0, object_name)
        name_entry.pack(pady=5, padx=10)

        # Этап разработки
        ttk.Label(content_frame, text="Текущий этап разработки:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        milestone_combo = ttk.Combobox(content_frame, values=[""] + self.milestone_manager.get_milestone_names(),
                                       state="readonly", width=47)
        milestone_combo.set(object_data.get("current_milestone", ""))
        milestone_combo.pack(pady=5, padx=10)

        # Yougile интеграция для объекта
        yougile_frame = ttk.LabelFrame(content_frame, text="Интеграция с Yougile", padding="10")
        yougile_frame.pack(fill=tk.X, padx=10, pady=10)

        # Проверяем авторизацию
        user_id = id(self.root)
        saved_token = self.yougile_api.get_user_token(user_id)

        yougile_config = object_data.get("yougile", {})

        if saved_token and self.yougile_api.api_key:
            self.yougile_api.api_key = saved_token['api_key']

            # Переменные для хранения выбранных значений
            selected_project_id = tk.StringVar(value=yougile_config.get("project_id", ""))
            selected_board_id = tk.StringVar(value=yougile_config.get("board_id", ""))
            selected_column_id = tk.StringVar(value=yougile_config.get("column_id", ""))

            # Списки для хранения данных
            projects_list = []
            boards_list = []
            columns_list = []

            # Загружаем проекты
            def load_projects():
                nonlocal projects_list
                try:
                    success, projects = self.yougile_api.get_projects()
                    if success:
                        projects_list = projects
                        project_combo['values'] = [p.get('title', 'Без названия') for p in projects]

                        # Устанавливаем выбранный проект
                        if selected_project_id.get():
                            for i, p in enumerate(projects):
                                if p.get('id') == selected_project_id.get():
                                    project_combo.current(i)
                                    load_boards(p.get('id'))
                                    break
                except Exception as e:
                    print(f"Ошибка загрузки проектов: {e}")

            # Загружаем доски для выбранного проекта
            def load_boards(project_id):
                nonlocal boards_list
                try:
                    success, boards = self.yougile_api.get_boards_by_project(project_id)
                    if success:
                        boards_list = boards
                        board_combo['values'] = [b.get('title', 'Без названия') for b in boards]
                        board_combo.set('')
                        selected_board_id.set('')

                        # Устанавливаем выбранную доску
                        if yougile_config.get("board_id"):
                            for i, b in enumerate(boards):
                                if b.get('id') == yougile_config.get("board_id"):
                                    board_combo.current(i)
                                    selected_board_id.set(b.get('id'))
                                    load_columns(b.get('id'))
                                    break
                except Exception as e:
                    print(f"Ошибка загрузки досок: {e}")

            # Загружаем колонки для выбранной доски
            def load_columns(board_id):
                nonlocal columns_list
                try:
                    success, columns = self.yougile_api.get_columns(board_id)
                    if success:
                        columns_list = columns
                        column_combo['values'] = [c.get('title', 'Без названия') for c in columns]
                        column_combo.set('')
                        selected_column_id.set('')

                        # Устанавливаем выбранную колонку
                        if yougile_config.get("column_id"):
                            for i, c in enumerate(columns):
                                if c.get('id') == yougile_config.get("column_id"):
                                    column_combo.current(i)
                                    selected_column_id.set(c.get('id'))
                                    break
                except Exception as e:
                    print(f"Ошибка загрузки колонок: {e}")

            # Обработчики выбора
            def on_project_select(event):
                selection = project_combo.current()
                if selection >= 0 and selection < len(projects_list):
                    project = projects_list[selection]
                    selected_project_id.set(project.get('id'))
                    load_boards(project.get('id'))

            def on_board_select(event):
                selection = board_combo.current()
                if selection >= 0 and selection < len(boards_list):
                    board = boards_list[selection]
                    selected_board_id.set(board.get('id'))
                    load_columns(board.get('id'))

            def on_column_select(event):
                selection = column_combo.current()
                if selection >= 0 and selection < len(columns_list):
                    column = columns_list[selection]
                    selected_column_id.set(column.get('id'))

            # Создаем выпадающие списки
            ttk.Label(yougile_frame, text="Выберите проект:").pack(anchor=tk.W, pady=2)
            project_combo = ttk.Combobox(yougile_frame, state="readonly", width=50)
            project_combo.pack(fill=tk.X, pady=2)
            project_combo.bind('<<ComboboxSelected>>', on_project_select)

            ttk.Label(yougile_frame, text="Выберите доску:").pack(anchor=tk.W, pady=2)
            board_combo = ttk.Combobox(yougile_frame, state="readonly", width=50)
            board_combo.pack(fill=tk.X, pady=2)
            board_combo.bind('<<ComboboxSelected>>', on_board_select)

            ttk.Label(yougile_frame, text="Выберите колонку:").pack(anchor=tk.W, pady=2)
            column_combo = ttk.Combobox(yougile_frame, state="readonly", width=50)
            column_combo.pack(fill=tk.X, pady=2)
            column_combo.bind('<<ComboboxSelected>>', on_column_select)

            # Кнопка обновления
            ttk.Button(yougile_frame, text="🔄 Обновить списки", command=load_projects).pack(pady=5)

            # Загружаем проекты
            load_projects()

        else:
            # Если не авторизован, показываем сообщение
            ttk.Label(yougile_frame,
                      text="Для использования интеграции с Yougile необходимо авторизоваться в настройках.",
                      wraplength=400).pack(pady=10)

            ttk.Button(yougile_frame, text="🔑 Перейти к настройкам",
                       command=self.show_settings_dialog).pack(pady=5)

        # Информация о Yougile
        info_label = ttk.Label(yougile_frame,
                               text="При пометке пункта как BUG будет создаваться задача в Yougile",
                               font=('Arial', 9, 'italic'), foreground="gray")
        info_label.pack(pady=5)

        # Кнопки
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=20)

        def save():
            new_name = name_entry.get().strip()
            new_milestone = milestone_combo.get() if milestone_combo.get() else None

            # Сохраняем настройки Yougile
            yougile_config = {}

            if saved_token and self.yougile_api.api_key:
                yougile_config = {
                    "project_id": selected_project_id.get(),
                    "project_name": project_combo.get() if project_combo.get() else "",
                    "board_id": selected_board_id.get(),
                    "board_name": board_combo.get() if board_combo.get() else "",
                    "column_id": selected_column_id.get(),
                    "column_name": column_combo.get() if column_combo.get() else "",
                    "api_key": saved_token['api_key'],
                    "login": saved_token['login']
                }

            if not new_name:
                messagebox.showerror("Ошибка", "Введите название объекта")
                return

            # Если название изменилось
            if new_name != object_name:
                if not self.project_model.rename_object(project_name, object_name, new_name):
                    messagebox.showerror("Ошибка", "Объект с таким названием уже существует")
                    return
                self.project_model.current_object = new_name

            # Обновляем этап
            self.project_model.set_object_current_milestone(
                self.project_model.current_project, self.project_model.current_object, new_milestone)

            # Обновляем настройки Yougile для объекта
            self.project_model.update_object_yougile_config(
                self.project_model.current_project, self.project_model.current_object, yougile_config)

            self.project_model.save_data()
            self.update_projects_tree()

            # Обновляем отображение
            self.current_name_label.config(text=self.project_model.current_object)
            if new_milestone:
                self.current_milestone_label.config(text=new_milestone)
            else:
                self.current_milestone_label.config(text="—")

            dialog.destroy()
            messagebox.showinfo("Успех", "Объект успешно обновлен")

        ttk.Button(button_frame, text="💾 Сохранить", command=save, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✕ Отмена", command=dialog.destroy, width=20).pack(side=tk.LEFT, padx=5)

    def apply_template_to_project_internal(self, template_name):
        """Внутренний метод применения шаблона к проекту"""
        template_data = self.template_manager.get_template_data(template_name)

        self.project_model.update_project_template(self.project_model.current_project, template_name)
        self.project_model.init_project_checklists(self.project_model.current_project, template_data)

        for object_name in self.project_model.projects[self.project_model.current_project].get("objects", {}):
            self.project_model.init_object_checklists(
                self.project_model.current_project, object_name, template_data)

        self.project_model.save_data()

        if self.project_model.current_object:
            self.rebuild_checklists(template_data, is_object=True)
            self.load_current_data()
        else:
            self.rebuild_checklists(template_data, is_object=False)
            self.load_current_data()

        self.update_projects_tree()

    def setup_right_panel(self, parent):
        """Создание правой панели с чек-листами"""
        right_container = ttk.Frame(parent)
        right_container.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Верхний блок с информацией о текущем элементе
        self.setup_info_block(right_container)

        # Блок с информацией об этапе
        self.setup_milestone_info_block(right_container)

        # Основной блок с чек-листами
        self.setup_checklist_block(right_container)

    def setup_info_block(self, parent):
        """Создает блок с информацией о текущем элементе"""
        info_block = ttk.LabelFrame(parent, text="Текущий элемент", padding="10")
        info_block.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(info_block, text="Тип:", font=('Arial', 9)).grid(row=0, column=0, sticky=tk.W, padx=5)
        self.type_label = ttk.Label(info_block, text="—", font=('Arial', 9, 'bold'))
        self.type_label.grid(row=0, column=1, sticky=tk.W, padx=5)

        ttk.Label(info_block, text="Название:", font=('Arial', 9)).grid(row=0, column=2, sticky=tk.W, padx=(5, 5))
        self.current_name_label = ttk.Label(info_block, text="—", font=('Arial', 9))
        self.current_name_label.grid(row=0, column=3, sticky=tk.W, padx=5)

        ttk.Label(info_block, text="Версия:", font=('Arial', 9)).grid(row=0, column=4, sticky=tk.W, padx=(15, 5))
        self.current_version_label = ttk.Label(info_block, text="—", font=('Arial', 9))
        self.current_version_label.grid(row=0, column=5, sticky=tk.W, padx=5)

        settings_btn = ttk.Button(info_block, text="⚙️", width=3,
                                  command=self.show_settings_dialog)
        settings_btn.grid(row=0, column=6, padx=(15, 5))

    def setup_milestone_info_block(self, parent):
        """Создает блок с информацией о текущем этапе"""
        milestone_block = ttk.LabelFrame(parent, text="Текущий этап", padding="10")
        milestone_block.pack(fill=tk.X, pady=(0, 10))

        # Название этапа
        ttk.Label(milestone_block, text="Этап:", font=('Arial', 9)).grid(row=0, column=0, sticky=tk.W, padx=5)
        self.current_milestone_label = ttk.Label(milestone_block, text="—",
                                                 font=('Arial', 9, 'bold'),
                                                 foreground=Config.current_theme["milestone_fg"])
        self.current_milestone_label.grid(row=0, column=1, sticky=tk.W, padx=5)

        # Кнопка для смены этапа
        ttk.Button(milestone_block, text="✏️ Сменить этап",
                   command=self.edit_item_dialog).grid(row=0, column=2, padx=(20, 5))

        # Прогресс по этапу
        self.milestone_progress_label = ttk.Label(milestone_block, text="",
                                                  font=('Arial', 9, 'italic'))
        self.milestone_progress_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5, padx=5)

    def setup_checklist_block(self, parent):
        """Создает блок с чек-листами и массовыми операциями"""
        checklist_block = ttk.Frame(parent)
        checklist_block.pack(fill=tk.BOTH, expand=True, pady=10)

        # Горизонтальный контейнер для чек-листов и массовых операций
        horizontal_container = ttk.Frame(checklist_block)
        horizontal_container.pack(fill=tk.BOTH, expand=True)

        # Ноутбук с чек-листами
        notebook_frame = ttk.Frame(horizontal_container)
        notebook_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.notebook = ttk.Notebook(notebook_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Привязываем событие смены вкладки
        self.notebook.bind('<<NotebookTabChanged>>', self.on_tab_changed)

        # Панель массовых операций
        self.bulk_panel = BulkOperationsPanel(horizontal_container, self)

        # Панель статистики
        self.stats_panel = StatsPanel(checklist_block, self)
        self.stats_panel.pack(fill=tk.X, pady=(10, 0))

    def show_item_description(self, tab_name, item_name, description):
        """Отображает описание выбранного пункта в панели массовых операций"""
        if self.bulk_panel:
            self.bulk_panel.show_description(tab_name, item_name, description)

    def center_window(self, window):
        """Центрирует окно относительно главного"""
        window.update_idletasks()

        main_x = self.root.winfo_x()
        main_y = self.root.winfo_y()
        main_width = self.root.winfo_width()
        main_height = self.root.winfo_height()

        window_width = window.winfo_width()
        window_height = window.winfo_height()

        x = main_x + (main_width // 2) - (window_width // 2)
        y = main_y + (main_height // 2) - (window_height // 2)

        window.geometry(f"+{x}+{y}")

    def show_settings_dialog(self):
        """Показывает диалог настроек"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Настройки")
        dialog.geometry("700x600")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        notebook = ttk.Notebook(dialog)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.setup_templates_tab(notebook)
        self.setup_milestones_tab(notebook)
        self.setup_yougile_tab(notebook)  # Новая вкладка
        self.setup_export_tab(notebook)

    def setup_templates_tab(self, notebook):
        """Создает вкладку управления шаблонами"""
        tab = ttk.Frame(notebook)
        notebook.add(tab, text="Управление шаблонами")

        list_frame = ttk.LabelFrame(tab, text="Доступные шаблоны", padding="5")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        template_listbox = tk.Listbox(list_frame, height=15)
        template_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=template_listbox.yview)
        template_listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        for template_name in self.template_manager.get_template_names():
            template_listbox.insert(tk.END, template_name)

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(btn_frame, text="📁 Загрузить шаблон",
                   command=lambda: self.import_template_from_settings(template_listbox)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="➕ Новый шаблон",
                   command=lambda: self.create_template_from_settings(template_listbox)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="✏️ Редактировать",
                   command=lambda: self.edit_template_from_settings(template_listbox)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🗑️ Удалить",
                   command=lambda: self.delete_template(template_listbox)).pack(side=tk.LEFT, padx=2)

    def setup_milestones_tab(self, notebook):
        """Создает вкладку управления этапами"""
        tab = ttk.Frame(notebook)
        notebook.add(tab, text="Управление этапами")

        # Информация о формате
        info_frame = ttk.LabelFrame(tab, text="О формате этапов", padding="10")
        info_frame.pack(fill=tk.X, padx=10, pady=5)

        info_text = """Этапы разработки позволяют группировать проверки по стадиям проекта.
Двойным кликом по проекту или объекту в левой панели можно назначить ему текущий этап."""

        ttk.Label(info_frame, text=info_text, justify=tk.LEFT, wraplength=600).pack()

        # Список этапов
        list_frame = ttk.LabelFrame(tab, text="Доступные этапы", padding="5")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        milestone_listbox = tk.Listbox(list_frame, height=10)
        milestone_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=milestone_listbox.yview)
        milestone_listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        for milestone_name in self.milestone_manager.get_milestone_names():
            milestone_listbox.insert(tk.END, milestone_name)

        # Кнопки управления
        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, padx=10, pady=5)

        ttk.Button(btn_frame, text="📁 Загрузить этап",
                   command=lambda: self.import_milestone_from_settings(milestone_listbox)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="➕ Новый этап",
                   command=lambda: self.create_milestone_from_settings(milestone_listbox)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="✏️ Редактировать",
                   command=lambda: self.edit_milestone_from_settings(milestone_listbox)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🗑️ Удалить",
                   command=lambda: self.delete_milestone(milestone_listbox)).pack(side=tk.LEFT, padx=2)

    def setup_yougile_tab(self, notebook):
        """Создает вкладку интеграции с Yougile"""
        tab = ttk.Frame(notebook)
        notebook.add(tab, text="Интеграция с Yougile")

        # Информация о формате
        info_frame = ttk.LabelFrame(tab, text="О интеграции", padding="10")
        info_frame.pack(fill=tk.X, padx=10, pady=5)

        info_text = """Yougile интеграция позволяет автоматически создавать задачи при обнаружении багов.

    После авторизации вы сможете:
    • Выбирать проекты, доски и колонки при редактировании проекта
    • Автоматически создавать задачи с подробным описанием
    • Отслеживать статус багов в Yougile"""

        ttk.Label(info_frame, text=info_text, justify=tk.LEFT, wraplength=600).pack()

        # Статус авторизации
        status_frame = ttk.LabelFrame(tab, text="Статус авторизации", padding="10")
        status_frame.pack(fill=tk.X, padx=10, pady=5)

        # Используем постоянный ID вместо id(self.root)
        user_id = self.get_permanent_user_id()
        saved_token = self.yougile_api.get_user_token(user_id)

        if saved_token and self.yougile_api.api_key:
            status_text = f"✅ Авторизован как: {saved_token['login']}"
            status_color = "green"
        else:
            status_text = "❌ Не авторизован"
            status_color = "red"

        status_label = ttk.Label(status_frame, text=status_text, font=('Arial', 10, 'bold'), foreground=status_color)
        status_label.pack(anchor=tk.W, pady=5)

        # Информация о токене
        if saved_token and self.yougile_api.api_key:
            info_text = f"Токен сохранен и готов к использованию"
            info_label = ttk.Label(status_frame, text=info_text, font=('Arial', 9), foreground="gray")
            info_label.pack(anchor=tk.W, pady=2)

        # Кнопки управления
        button_frame = ttk.Frame(tab)
        button_frame.pack(fill=tk.X, padx=10, pady=20)

        def on_auth_success(auth_data):
            """Обработчик успешной авторизации"""
            # Используем постоянный ID
            permanent_id = self.get_permanent_user_id()

            self.yougile_api.set_current_user(
                permanent_id,
                auth_data['company_id'],
                auth_data['login'],
                auth_data['api_key']
            )

            # Обновляем статус
            status_label.config(
                text=f"✅ Авторизован как: {auth_data['login']}",
                foreground="green"
            )

            # Показываем сообщение
            messagebox.showinfo("Успех",
                                "Авторизация выполнена успешно!\n\nТокен сохранен и будет использоваться при следующих запусках.")

        def show_auth_dialog():
            """Показывает диалог авторизации"""
            from yougile_auth import YougileAuthDialog
            YougileAuthDialog(self.root, callback=on_auth_success)

        def logout():
            """Выход из аккаунта"""
            if messagebox.askyesno("Подтверждение",
                                   "Вы действительно хотите выйти из аккаунта Yougile?\n\nТокен будет удален и при следующем запуске потребуется повторная авторизация."):
                permanent_id = self.get_permanent_user_id()
                self.yougile_api.logout(permanent_id)
                status_label.config(text="❌ Не авторизован", foreground="red")
                messagebox.showinfo("Успех", "Вы вышли из аккаунта Yougile")

        ttk.Button(button_frame, text="🔑 Авторизоваться", command=show_auth_dialog, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="🚪 Выйти", command=logout, width=20).pack(side=tk.LEFT, padx=5)

        return tab

    def setup_export_tab(self, notebook):
        """Создает вкладку экспорта"""
        tab = ttk.Frame(notebook)
        notebook.add(tab, text="Экспорт результатов")

        info_frame = ttk.LabelFrame(tab, text="Текущий проект", padding="10")
        info_frame.pack(fill=tk.X, padx=10, pady=5)

        if self.project_model.current_project:
            ttk.Label(info_frame, text=f"Проект: {self.project_model.current_project}").pack(anchor=tk.W, pady=2)
            ttk.Label(info_frame,
                      text=f"Версия: {self.project_model.get_project_version(self.project_model.current_project)}").pack(
                anchor=tk.W, pady=2)
            if self.project_model.current_object:
                ttk.Label(info_frame, text=f"Объект: {self.project_model.current_object}").pack(anchor=tk.W, pady=2)
        else:
            ttk.Label(info_frame, text="Проект не выбран").pack(anchor=tk.W, pady=2)

        options_frame = ttk.LabelFrame(tab, text="Параметры экспорта", padding="10")
        options_frame.pack(fill=tk.X, padx=10, pady=5)

        format_frame = ttk.Frame(options_frame)
        format_frame.pack(fill=tk.X, pady=5)

        ttk.Label(format_frame, text="Формат:").pack(side=tk.LEFT, padx=5)
        export_format = tk.StringVar(value="excel")
        ttk.Radiobutton(format_frame, text="Excel", variable=export_format,
                        value="excel").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(format_frame, text="PDF", variable=export_format,
                        value="pdf").pack(side=tk.LEFT, padx=10)

        scope_frame = ttk.Frame(options_frame)
        scope_frame.pack(fill=tk.X, pady=5)

        ttk.Label(scope_frame, text="Область:").pack(side=tk.LEFT, padx=5)
        export_scope = tk.StringVar(value="current")
        ttk.Radiobutton(scope_frame, text="Текущий элемент", variable=export_scope,
                        value="current").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(scope_frame, text="Весь проект", variable=export_scope,
                        value="project").pack(side=tk.LEFT, padx=10)

        folder_frame = ttk.LabelFrame(tab, text="Папка для отчетов", padding="10")
        folder_frame.pack(fill=tk.X, padx=10, pady=5)

        path_frame = ttk.Frame(folder_frame)
        path_frame.pack(fill=tk.X, pady=5)

        ttk.Label(path_frame, text="Путь:").pack(side=tk.LEFT, padx=5)
        path_entry = ttk.Entry(path_frame, textvariable=self.exports_dir, width=50)
        path_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)

        folder_buttons = ttk.Frame(folder_frame)
        folder_buttons.pack(fill=tk.X, pady=5)

        ttk.Button(folder_buttons, text="📂 Перейти к отчетам",
                   command=self.open_exports_folder).pack(side=tk.LEFT, padx=5)
        ttk.Button(folder_buttons, text="📁 Выбрать другую папку",
                   command=self.choose_exports_folder).pack(side=tk.LEFT, padx=5)

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(fill=tk.X, padx=10, pady=20)

        def do_export():
            if not self.project_model.current_project:
                messagebox.showerror("Ошибка", "Сначала выберите проект")
                return

            format_type = export_format.get()
            scope_type = export_scope.get()

            self.export_manager.exports_dir = self.exports_dir.get()

            data = self.collect_export_data(scope_type)

            if format_type == "excel":
                success, message = self.export_manager.export_to_excel(data)
            else:
                success, message = self.export_manager.export_to_pdf(data)

            if success:
                if messagebox.askyesno("Успех", f"Данные экспортированы:\n{message}\n\nОткрыть папку с отчетом?"):
                    self.open_exports_folder()
            else:
                messagebox.showerror("Ошибка", f"Не удалось экспортировать:\n{message}")

        export_button_frame = ttk.Frame(btn_frame)
        export_button_frame.pack()

        ttk.Button(export_button_frame, text="📊 Экспортировать",
                   command=do_export).pack(side=tk.LEFT, padx=5)

        info_label = ttk.Label(tab, text="Отчеты сохраняются в выбранную папку",
                               font=('Arial', 9, 'italic'), foreground="gray")
        info_label.pack(side=tk.BOTTOM, pady=10)

    # ========== МЕТОДЫ ДЛЯ РАБОТЫ С ШАБЛОНАМИ ==========

    def import_template_from_settings(self, listbox):
        """Импортирует шаблон из окна настроек"""
        filename = filedialog.askopenfilename(
            title="Выберите файл шаблона",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )

        if filename:
            success, result = self.template_manager.import_template(filename)
            if success:
                listbox.insert(tk.END, result)
                messagebox.showinfo("Успех", f"Шаблон {result} успешно загружен")
            else:
                messagebox.showerror("Ошибка", f"Не удалось загрузить шаблон: {result}")

    def create_template_from_settings(self, listbox):
        """Создает новый шаблон из окна настроек"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Создать новый шаблон")
        dialog.geometry("600x500")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        ttk.Label(dialog, text="Название шаблона:").pack(pady=5)
        name_entry = ttk.Entry(dialog, width=50)
        name_entry.pack(pady=5)

        ttk.Label(dialog, text="Содержимое шаблона (используйте 'desc:' для описаний):").pack(pady=5)

        text_frame = ttk.Frame(dialog)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        text_widget = tk.Text(text_frame, wrap=tk.WORD, width=70, height=20)
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)

        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        example_frame = ttk.LabelFrame(dialog, text="Пример формата с описаниями", padding="5")
        example_frame.pack(fill=tk.X, padx=10, pady=5)

        example_text = """Время
desc: Общее описание раздела "Время"
- Ползунок
desc: Описание пункта "Ползунок"
- Ускорить
desc: Описание пункта "Ускорить"

Настройки
desc: Общее описание раздела "Настройки"
- Кнопка 1
desc: Что делает кнопка 1
- Кнопка 2
desc: Что делает кнопка 2"""

        ttk.Label(example_frame, text=example_text, justify=tk.LEFT).pack()

        def save():
            name = name_entry.get().strip()
            content = text_widget.get(1.0, tk.END).strip()

            if not name:
                messagebox.showerror("Ошибка", "Введите название шаблона")
                return

            if not content:
                messagebox.showerror("Ошибка", "Введите содержимое шаблона")
                return

            success, result = self.template_manager.save_template(name, content)
            if success:
                listbox.insert(tk.END, result.replace('.txt', ''))
                dialog.destroy()
                messagebox.showinfo("Успех", f"Шаблон {result} создан")
            else:
                messagebox.showerror("Ошибка", f"Не удалось сохранить шаблон: {result}")

        ttk.Button(dialog, text="Сохранить", command=save).pack(pady=10)

    def edit_template_from_settings(self, listbox):
        """Редактирует шаблон из окна настроек"""
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите шаблон для редактирования")
            return

        template_name = listbox.get(selection[0])
        filename = template_name if template_name.endswith('.txt') else template_name + '.txt'
        filepath = os.path.join(self.template_manager.templates_dir, filename)

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить шаблон: {e}")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Редактирование шаблона: {template_name}")
        dialog.geometry("600x500")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        text_frame = ttk.Frame(dialog)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        text_widget = tk.Text(text_frame, wrap=tk.WORD, width=70, height=20)
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)

        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        text_widget.insert(1.0, content)

        def save():
            new_content = text_widget.get(1.0, tk.END).strip()
            try:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(new_content)
                self.template_manager.load_templates()
                dialog.destroy()
                messagebox.showinfo("Успех", f"Шаблон {template_name} обновлен")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось сохранить шаблон: {e}")

        ttk.Button(dialog, text="Сохранить", command=save).pack(pady=10)

    def delete_template(self, listbox):
        """Удаляет шаблон"""
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите шаблон для удаления")
            return

        template_name = listbox.get(selection[0])
        filename = template_name if template_name.endswith('.txt') else template_name + '.txt'

        if messagebox.askyesno("Подтверждение", f"Удалить шаблон '{template_name}'?"):
            try:
                filepath = os.path.join(self.template_manager.templates_dir, filename)
                if os.path.exists(filepath):
                    os.remove(filepath)
                listbox.delete(selection[0])
                self.template_manager.load_templates()
                messagebox.showinfo("Успех", f"Шаблон {template_name} удален")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить шаблон: {e}")

    # ========== МЕТОДЫ ДЛЯ РАБОТЫ С ЭТАПАМИ ==========

    def import_milestone_from_settings(self, listbox):
        """Импортирует этап из JSON файла"""
        filename = filedialog.askopenfilename(
            title="Выберите файл этапа",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )

        if filename:
            success, result = self.milestone_manager.import_milestone(filename)
            if success:
                listbox.insert(tk.END, result.replace('.json', ''))
                messagebox.showinfo("Успех", f"Этап {result} успешно загружен")
            else:
                messagebox.showerror("Ошибка", f"Не удалось загрузить этап: {result}")

    def create_milestone_from_settings(self, listbox):
        """Создает новый этап"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Создать новый этап")
        dialog.geometry("650x600")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        # Основной контейнер с прокруткой
        main_canvas = tk.Canvas(dialog, highlightthickness=0)
        main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Скроллбар для основного контейнера
        main_scrollbar = ttk.Scrollbar(dialog, orient=tk.VERTICAL, command=main_canvas.yview)
        main_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        main_canvas.configure(yscrollcommand=main_scrollbar.set)

        # Фрейм для содержимого
        content_frame = ttk.Frame(main_canvas)
        main_canvas.create_window((0, 0), window=content_frame, anchor="nw")

        def configure_content(event):
            main_canvas.configure(scrollregion=main_canvas.bbox("all"))
            main_canvas.itemconfig("inner_frame", width=main_canvas.winfo_width())

        content_frame.bind("<Configure>", configure_content)
        main_canvas.bind("<Configure>", lambda e: main_canvas.itemconfig("inner_frame", width=e.width))

        # Поля ввода
        ttk.Label(content_frame, text="Название этапа:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        name_entry = ttk.Entry(content_frame, width=60)
        name_entry.pack(pady=5, padx=10)

        ttk.Label(content_frame, text="Описание этапа:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        desc_entry = ttk.Entry(content_frame, width=60)
        desc_entry.pack(pady=5, padx=10)

        ttk.Label(content_frame, text="Пункты этапа (каждый пункт с новой строки):",
                  font=('Arial', 10, 'bold')).pack(pady=(10, 5))

        # Текстовое поле с прокруткой
        text_frame = ttk.Frame(content_frame)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        text_widget = tk.Text(text_frame, wrap=tk.WORD, width=70, height=15)
        text_scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
        text_widget.configure(yscrollcommand=text_scrollbar.set)

        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        text_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Пример формата
        example_frame = ttk.LabelFrame(content_frame, text="Пример формата", padding="10")
        example_frame.pack(fill=tk.X, padx=10, pady=10)

        example_text = """Основные поинты (playerStart, housePoint, floorpoint, yard)
Инфрапоинты
навмеш 3d-тур по двору
Видеотур
Подложка жк и лого в инфраструктуре"""

        ttk.Label(example_frame, text=example_text, justify=tk.LEFT, font=('Arial', 9)).pack()

        # Кнопки
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=20)

        def save():
            name = name_entry.get().strip()
            description = desc_entry.get().strip()
            content = text_widget.get(1.0, tk.END).strip()

            if not name:
                messagebox.showerror("Ошибка", "Введите название этапа")
                return

            if not description:
                description = "Нет описания"

            if not content:
                messagebox.showerror("Ошибка", "Введите пункты этапа")
                return

            # Преобразуем текст в список пунктов
            items = []
            for line in content.split('\n'):
                line = line.strip()
                if line:
                    items.append({
                        "name": line,
                        "description": "",
                        "checklist_items": []
                    })

            success, result = self.milestone_manager.save_milestone(name, description, items)
            if success:
                listbox.insert(tk.END, name)
                dialog.destroy()
                messagebox.showinfo("Успех", f"Этап {name} создан")
            else:
                messagebox.showerror("Ошибка", f"Не удалось сохранить этап: {result}")

        ttk.Button(button_frame, text="💾 Сохранить", command=save, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✕ Отмена", command=dialog.destroy, width=20).pack(side=tk.LEFT, padx=5)

    def edit_milestone_from_settings(self, listbox):
        """Редактирует этап"""
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите этап для редактирования")
            return

        milestone_name = listbox.get(selection[0])
        milestone_data = self.milestone_manager.get_milestone_data(milestone_name)

        if not milestone_data:
            return

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Редактирование этапа: {milestone_name}")
        dialog.geometry("650x600")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        # Основной контейнер с прокруткой
        main_canvas = tk.Canvas(dialog, highlightthickness=0)
        main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Скроллбар для основного контейнера
        main_scrollbar = ttk.Scrollbar(dialog, orient=tk.VERTICAL, command=main_canvas.yview)
        main_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        main_canvas.configure(yscrollcommand=main_scrollbar.set)

        # Фрейм для содержимого
        content_frame = ttk.Frame(main_canvas)
        main_canvas.create_window((0, 0), window=content_frame, anchor="nw")

        def configure_content(event):
            main_canvas.configure(scrollregion=main_canvas.bbox("all"))
            main_canvas.itemconfig("inner_frame", width=main_canvas.winfo_width())

        content_frame.bind("<Configure>", configure_content)
        main_canvas.bind("<Configure>", lambda e: main_canvas.itemconfig("inner_frame", width=e.width))

        # Поля ввода
        ttk.Label(content_frame, text="Название этапа:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        name_entry = ttk.Entry(content_frame, width=60)
        name_entry.insert(0, milestone_data["name"])
        name_entry.pack(pady=5, padx=10)

        ttk.Label(content_frame, text="Описание этапа:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        desc_entry = ttk.Entry(content_frame, width=60)
        desc_entry.insert(0, milestone_data.get("description", ""))
        desc_entry.pack(pady=5, padx=10)

        ttk.Label(content_frame, text="Пункты этапа:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))

        # Текстовое поле с прокруткой
        text_frame = ttk.Frame(content_frame)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        text_widget = tk.Text(text_frame, wrap=tk.WORD, width=70, height=15)
        text_scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
        text_widget.configure(yscrollcommand=text_scrollbar.set)

        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        text_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Заполняем существующие пункты
        for item in milestone_data["items"]:
            text_widget.insert(tk.END, item["name"] + "\n")

        # Пример формата
        example_frame = ttk.LabelFrame(content_frame, text="Пример формата", padding="10")
        example_frame.pack(fill=tk.X, padx=10, pady=10)

        example_text = """Основные поинты (playerStart, housePoint, floorpoint, yard)
Инфрапоинты
навмеш 3d-тур по двору
Видеотур"""

        ttk.Label(example_frame, text=example_text, justify=tk.LEFT, font=('Arial', 9)).pack()

        # Кнопки
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=20)

        def save():
            name = name_entry.get().strip()
            description = desc_entry.get().strip()
            content = text_widget.get(1.0, tk.END).strip()

            if not name:
                messagebox.showerror("Ошибка", "Введите название этапа")
                return

            if not content:
                messagebox.showerror("Ошибка", "Введите пункты этапа")
                return

            # Преобразуем текст в список пунктов
            items = []
            for line in content.split('\n'):
                line = line.strip()
                if line:
                    items.append({
                        "name": line,
                        "description": "",
                        "checklist_items": []
                    })

            success, result = self.milestone_manager.save_milestone(name, description, items)
            if success:
                # Обновляем список
                listbox.delete(selection[0])
                listbox.insert(selection[0], name)
                dialog.destroy()
                messagebox.showinfo("Успех", f"Этап {name} обновлен")
            else:
                messagebox.showerror("Ошибка", f"Не удалось сохранить этап: {result}")

        ttk.Button(button_frame, text="💾 Сохранить", command=save, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✕ Отмена", command=dialog.destroy, width=20).pack(side=tk.LEFT, padx=5)

    def delete_milestone(self, listbox):
        """Удаляет этап"""
        selection = listbox.curselection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите этап для удаления")
            return

        milestone_name = listbox.get(selection[0])

        if messagebox.askyesno("Подтверждение", f"Удалить этап '{milestone_name}'?"):
            try:
                # Находим файл по названию
                for filename, data in self.milestone_manager.available_milestones.items():
                    if data["name"] == milestone_name:
                        filepath = os.path.join(self.milestone_manager.milestones_dir, filename)
                        if os.path.exists(filepath):
                            os.remove(filepath)
                        break

                listbox.delete(selection[0])
                self.milestone_manager.load_milestones()
                messagebox.showinfo("Успех", f"Этап {milestone_name} удален")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось удалить этап: {e}")

    # ========== МЕТОДЫ ДЛЯ РАБОТЫ С ЭКСПОРТОМ ==========

    def open_exports_folder(self):
        """Открывает папку с отчетами в проводнике"""
        exports_dir = self.exports_dir.get()

        if not os.path.exists(exports_dir):
            os.makedirs(exports_dir)

        try:
            if platform.system() == 'Windows':
                os.startfile(exports_dir)
            elif platform.system() == 'Darwin':
                subprocess.run(['open', exports_dir])
            else:
                subprocess.run(['xdg-open', exports_dir])
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть папку: {e}")

    def choose_exports_folder(self):
        """Открывает диалог выбора папки для отчетов"""
        folder = filedialog.askdirectory(
            title="Выберите папку для сохранения отчетов",
            initialdir=self.exports_dir.get()
        )

        if folder:
            self.exports_dir.set(folder)
            messagebox.showinfo("Успех", f"Папка для отчетов изменена на:\n{folder}")

    # ========== МЕТОДЫ ДЛЯ РАБОТЫ С ПРОЕКТАМИ ==========

    def update_projects_tree(self):
        """Обновляет дерево проектов и объектов"""
        if self.projects_tree:
            for item in self.projects_tree.get_children():
                self.projects_tree.delete(item)

            for project_name, project_data in self.project_model.projects.items():
                version = project_data.get("version", "—")
                template = project_data.get("template", "—")
                milestone = project_data.get("current_milestone", "")
                project_id = self.projects_tree.insert("", "end", text=project_name,
                                                       values=(version, template, milestone), tags=("project",))

                for object_name, object_data in project_data.get("objects", {}).items():
                    object_milestone = object_data.get("current_milestone", "")
                    self.projects_tree.insert(project_id, "end", text=object_name,
                                              values=("", "", object_milestone), tags=("object",))

                self.projects_tree.item(project_id, open=True)

    def on_tree_select(self, event):
        """Обработчик выбора в дереве"""
        selection = self.projects_tree.selection()
        if selection and not self.is_loading:
            item = selection[0]
            parent = self.projects_tree.parent(item)

            self.is_loading = True

            if not parent:
                project_name = self.projects_tree.item(item, "text")
                self.project_model.current_project = project_name
                self.project_model.current_object = None

                self.type_label.config(text="Проект")
                self.current_name_label.config(text=project_name)
                self.current_version_label.config(text=self.project_model.get_project_version(project_name))

                # Отображаем текущий этап
                current_milestone = self.project_model.get_project_current_milestone(project_name)
                if current_milestone:
                    self.current_milestone_label.config(text=current_milestone)
                else:
                    self.current_milestone_label.config(text="—")

                template_name = self.project_model.get_project_template(project_name)
                template_data = self.template_manager.get_template_data(template_name)
                self.rebuild_checklists(template_data, is_object=False)

            else:
                project_name = self.projects_tree.item(parent, "text")
                object_name = self.projects_tree.item(item, "text")
                self.project_model.current_project = project_name
                self.project_model.current_object = object_name

                self.type_label.config(text="Объект")
                self.current_name_label.config(text=object_name)
                self.current_version_label.config(text=self.project_model.get_project_version(project_name))

                # Отображаем текущий этап
                current_milestone = self.project_model.get_object_current_milestone(project_name, object_name)
                if current_milestone:
                    self.current_milestone_label.config(text=current_milestone)
                else:
                    self.current_milestone_label.config(text="—")

                template_name = self.project_model.get_project_template(project_name)
                template_data = self.template_manager.get_template_data(template_name)
                self.rebuild_checklists(template_data, is_object=True)

            self.is_loading = False
            self.update_progress()

    def rebuild_checklists(self, template_data, is_object=False):
        """Перестраивает чек-листы"""
        for tab in self.notebook.winfo_children():
            tab.destroy()

        self.checklist_tabs = {}

        tabs_to_show = template_data.keys()
        if is_object:
            tabs_to_show = ["Генплан"] if "Генплан" in template_data else []

        for tab_name in tabs_to_show:
            tab_info = template_data.get(tab_name, {})
            items_data = tab_info.get("items", [])
            tab_description = tab_info.get("description")

            tab = ChecklistTab(self.notebook, tab_name, items_data, self, tab_description)
            self.notebook.add(tab.frame, text=tab_name)
            self.checklist_tabs[tab_name] = tab

        self.load_current_data()

    def load_current_data(self):
        """Загружает данные для текущего элемента"""
        if not self.project_model.current_project:
            return

        # Устанавливаем флаг загрузки для всех вкладок
        for tab in self.checklist_tabs.values():
            tab._loading = True

        if not self.project_model.current_object:
            for tab_name, tab in self.checklist_tabs.items():
                if tab_name != "Генплан":
                    for item in tab.items:
                        status, comment = self.project_model.get_project_item_status(
                            self.project_model.current_project, tab_name, item)
                        tab.set_item_status(item, status, comment)
        else:
            if "Генплан" in self.checklist_tabs:
                for item in self.checklist_tabs["Генплан"].items:
                    status, comment = self.project_model.get_object_item_status(
                        self.project_model.current_project,
                        self.project_model.current_object, item)
                    self.checklist_tabs["Генплан"].set_item_status(item, status, comment)

        # Снимаем флаг загрузки после завершения
        def finish_loading():
            for tab in self.checklist_tabs.values():
                tab._loading = False

        # Даем небольшую задержку перед снятием флага, чтобы убедиться,
        # что все вызовы set_item_status завершились
        self.root.after(100, finish_loading)

        self.update_progress()

    def save_item_status(self, tab_name, item, status, comment):
        """Сохраняет статус пункта"""
        if not self.project_model.current_project:
            return

        if not self.project_model.current_object:
            self.project_model.save_project_item_status(
                self.project_model.current_project, tab_name, item, status, comment)
        else:
            self.project_model.save_object_item_status(
                self.project_model.current_project,
                self.project_model.current_object, item, status, comment)

        self.project_model.save_data()
        self.update_progress()

    def update_progress(self):
        """Обновляет прогресс и статистику"""
        if not self.project_model.current_project or self.is_loading:
            return

        total = 0
        done = 0
        bug = 0

        if not self.project_model.current_object:
            for tab_name, tab in self.checklist_tabs.items():
                if tab_name != "Генплан":
                    for item in tab.items:
                        total += 1
                        status = tab.get_item_status(item)
                        if status == 1:
                            done += 1
                        elif status == 2:
                            bug += 1
        else:
            if "Генплан" in self.checklist_tabs:
                for item in self.checklist_tabs["Генплан"].items:
                    total += 1
                    status = self.checklist_tabs["Генплан"].get_item_status(item)
                    if status == 1:
                        done += 1
                    elif status == 2:
                        bug += 1

        self.stats_panel.update_stats(total, done, bug)

        # Обновляем информацию о прогрессе по этапу
        self.update_milestone_progress_info(total, done, bug)

    def update_milestone_progress_info(self, total, done, bug):
        """Обновляет информацию о прогрессе по текущему этапу"""
        if total > 0:
            progress = ((done + bug) / total) * 100
            self.milestone_progress_label.config(
                text=f"Прогресс по этапу: {int(progress)}% (✅ {done} выполнено, 🐞 {bug} багов)")
        else:
            self.milestone_progress_label.config(text="")

    def update_bulk_buttons(self):
        """Обновляет кнопки массовых операций"""
        if not self.bulk_panel:
            return

        current_tab = self.get_current_tab()
        if current_tab:
            has_selection = len(current_tab.get_selected_items()) > 0
            self.bulk_panel.update_buttons(has_selection)

    def get_current_tab(self):
        """Возвращает текущую вкладку"""
        current = self.notebook.select()
        if current:
            tab_name = self.notebook.tab(current, "text")
            return self.checklist_tabs.get(tab_name)
        return None

    def on_tab_changed(self, event):
        """Обработчик смены вкладки"""
        self.update_bulk_buttons()

    def mark_all_done(self):
        """Обработчик кнопки Done"""
        current_tab = self.get_current_tab()
        if current_tab:
            selected = current_tab.get_selected_items()
            if selected:
                current_tab.mark_selected_done()
            else:
                current_tab.mark_all_done()

    def mark_all_bug(self):
        """Обработчик кнопки BUG"""
        current_tab = self.get_current_tab()
        if current_tab:
            selected = current_tab.get_selected_items()
            if selected:
                current_tab.mark_selected_bug()
            else:
                current_tab.mark_all_bug()

    def reset_all(self):
        """Обработчик кнопки сброса"""
        current_tab = self.get_current_tab()
        if current_tab:
            selected = current_tab.get_selected_items()
            if selected:
                current_tab.reset_selected()
            else:
                current_tab.reset_all()

    def add_project_dialog(self):
        """Диалог добавления проекта с выбором этапа и настройками Yougile"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Добавить проект")
        dialog.geometry("500x500")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        # Основной контейнер с прокруткой
        main_canvas = tk.Canvas(dialog, highlightthickness=0)
        main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        main_scrollbar = ttk.Scrollbar(dialog, orient=tk.VERTICAL, command=main_canvas.yview)
        main_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        main_canvas.configure(yscrollcommand=main_scrollbar.set)

        content_frame = ttk.Frame(main_canvas)
        main_canvas.create_window((0, 0), window=content_frame, anchor="nw")

        def configure_content(event):
            main_canvas.configure(scrollregion=main_canvas.bbox("all"))
            main_canvas.itemconfig("inner_frame", width=main_canvas.winfo_width())

        content_frame.bind("<Configure>", configure_content)
        main_canvas.bind("<Configure>", lambda e: main_canvas.itemconfig("inner_frame", width=e.width))

        # Название проекта
        ttk.Label(content_frame, text="Название проекта:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        name_entry = ttk.Entry(content_frame, width=50)
        name_entry.pack(pady=5, padx=10)

        # Версия проекта
        ttk.Label(content_frame, text="Версия проекта:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        version_entry = ttk.Entry(content_frame, width=50)
        version_entry.insert(0, "1.0.0")
        version_entry.pack(pady=5, padx=10)

        # Шаблон чек-листов
        ttk.Label(content_frame, text="Выберите шаблон чек-листов:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        template_combo = ttk.Combobox(content_frame, values=self.template_manager.get_template_names(),
                                      state="readonly", width=47)
        template_combo.pack(pady=5, padx=10)
        if self.template_manager.get_template_names():
            template_combo.current(0)

        # Этап разработки
        ttk.Label(content_frame, text="Начальный этап разработки (необязательно):", font=('Arial', 10, 'bold')).pack(
            pady=(10, 5))
        milestone_combo = ttk.Combobox(content_frame, values=[""] + self.milestone_manager.get_milestone_names(),
                                       state="readonly", width=47)
        milestone_combo.pack(pady=5, padx=10)

        # Yougile интеграция
        yougile_frame = ttk.LabelFrame(content_frame, text="Интеграция с Yougile (необязательно)", padding="10")
        yougile_frame.pack(fill=tk.X, padx=10, pady=10)

        # Проверяем авторизацию
        user_id = id(self.root)
        saved_token = self.yougile_api.get_user_token(user_id)

        if saved_token and self.yougile_api.api_key:
            ttk.Label(yougile_frame,
                      text="Вы сможете настроить интеграцию позже в режиме редактирования проекта.",
                      wraplength=400).pack(pady=10)
        else:
            ttk.Label(yougile_frame,
                      text="Для использования интеграции с Yougile необходимо авторизоваться в настройках.",
                      wraplength=400).pack(pady=10)

            ttk.Button(yougile_frame, text="🔑 Перейти к настройкам",
                       command=self.show_settings_dialog).pack(pady=5)

        # Кнопки
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=20)

        def save():
            name = name_entry.get().strip()
            version = version_entry.get().strip()
            template = template_combo.get()
            milestone = milestone_combo.get() if milestone_combo.get() else None

            if not name:
                messagebox.showerror("Ошибка", "Введите название проекта")
                return

            if not template:
                messagebox.showerror("Ошибка", "Выберите шаблон")
                return

            if self.project_model.add_project(name, version, template, milestone):
                template_data = self.template_manager.get_template_data(template)
                self.project_model.init_project_checklists(name, template_data)
                self.project_model.save_data()
                self.update_projects_tree()
                dialog.destroy()
            else:
                messagebox.showerror("Ошибка", "Проект с таким названием уже существует")

        ttk.Button(button_frame, text="💾 Сохранить", command=save, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✕ Отмена", command=dialog.destroy, width=20).pack(side=tk.LEFT, padx=5)

    def add_object_dialog(self):
        """Диалог добавления объекта с выбором этапа и настройками Yougile"""
        if not self.project_model.current_project:
            messagebox.showwarning("Внимание", "Сначала выберите проект")
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Добавить объект")
        dialog.geometry("450x400")
        dialog.transient(self.root)
        dialog.grab_set()

        self.center_window(dialog)

        # Основной контейнер с прокруткой
        main_canvas = tk.Canvas(dialog, highlightthickness=0)
        main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        main_scrollbar = ttk.Scrollbar(dialog, orient=tk.VERTICAL, command=main_canvas.yview)
        main_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        main_canvas.configure(yscrollcommand=main_scrollbar.set)

        content_frame = ttk.Frame(main_canvas)
        main_canvas.create_window((0, 0), window=content_frame, anchor="nw")

        def configure_content(event):
            main_canvas.configure(scrollregion=main_canvas.bbox("all"))
            main_canvas.itemconfig("inner_frame", width=main_canvas.winfo_width())

        content_frame.bind("<Configure>", configure_content)
        main_canvas.bind("<Configure>", lambda e: main_canvas.itemconfig("inner_frame", width=e.width))

        ttk.Label(content_frame, text=f"Проект: {self.project_model.current_project}",
                  font=('Arial', 10, 'bold')).pack(pady=10)

        ttk.Label(content_frame, text="Название объекта:", font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        name_entry = ttk.Entry(content_frame, width=50)
        name_entry.pack(pady=5, padx=10)

        ttk.Label(content_frame, text="Начальный этап разработки (необязательно):",
                  font=('Arial', 10, 'bold')).pack(pady=(10, 5))
        milestone_combo = ttk.Combobox(content_frame, values=[""] + self.milestone_manager.get_milestone_names(),
                                       state="readonly", width=47)
        milestone_combo.pack(pady=5, padx=10)

        # Yougile интеграция для объекта
        yougile_frame = ttk.LabelFrame(content_frame, text="Интеграция с Yougile (необязательно)", padding="10")
        yougile_frame.pack(fill=tk.X, padx=10, pady=10)

        # Проверяем авторизацию
        user_id = id(self.root)
        saved_token = self.yougile_api.get_user_token(user_id)

        if saved_token and self.yougile_api.api_key:
            ttk.Label(yougile_frame,
                      text="Вы сможете настроить интеграцию позже в режиме редактирования объекта.",
                      wraplength=400).pack(pady=10)
        else:
            ttk.Label(yougile_frame,
                      text="Для использования интеграции с Yougile необходимо авторизоваться в настройках.",
                      wraplength=400).pack(pady=10)

            ttk.Button(yougile_frame, text="🔑 Перейти к настройкам",
                       command=self.show_settings_dialog).pack(pady=5)

        # Кнопки
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=20)

        def save():
            name = name_entry.get().strip()
            milestone = milestone_combo.get() if milestone_combo.get() else None

            if name:
                if self.project_model.add_object(self.project_model.current_project, name):
                    if milestone:
                        self.project_model.set_object_current_milestone(
                            self.project_model.current_project, name, milestone)

                    template_name = self.project_model.get_project_template(self.project_model.current_project)
                    template_data = self.template_manager.get_template_data(template_name)
                    self.project_model.init_object_checklists(
                        self.project_model.current_project, name, template_data)
                    self.project_model.save_data()
                    self.update_projects_tree()
                    dialog.destroy()
                else:
                    messagebox.showerror("Ошибка", "Объект с таким названием уже существует")
            else:
                messagebox.showerror("Ошибка", "Введите название объекта")

        ttk.Button(button_frame, text="💾 Сохранить", command=save, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✕ Отмена", command=dialog.destroy, width=20).pack(side=tk.LEFT, padx=5)

    def delete_item(self):
        """Удаляет выбранный элемент"""
        selection = self.projects_tree.selection()
        if not selection:
            messagebox.showwarning("Внимание", "Выберите элемент для удаления")
            return

        item = selection[0]
        parent = self.projects_tree.parent(item)
        name = self.projects_tree.item(item, "text")

        if not parent:
            if messagebox.askyesno("Подтверждение", f"Удалить проект '{name}'?"):
                if self.project_model.delete_project(name):
                    if self.project_model.current_project == name:
                        self.project_model.current_project = None
                        self.project_model.current_object = None
                        self.type_label.config(text="—")
                        self.current_name_label.config(text="—")
                        self.current_version_label.config(text="—")
                        self.current_milestone_label.config(text="—")

                        for tab in self.notebook.winfo_children():
                            tab.destroy()
                        self.checklist_tabs = {}
                        self.stats_panel.update_stats(0, 0, 0)

                    self.project_model.save_data()
                    self.update_projects_tree()

        else:
            project_name = self.projects_tree.item(parent, "text")
            if messagebox.askyesno("Подтверждение", f"Удалить объект '{name}'?"):
                if self.project_model.delete_object(project_name, name):
                    if self.project_model.current_object == name:
                        self.project_model.current_object = None

                        template_name = self.project_model.get_project_template(project_name)
                        template_data = self.template_manager.get_template_data(template_name)
                        self.rebuild_checklists(template_data, is_object=False)

                        self.type_label.config(text="Проект")
                        self.current_name_label.config(text=project_name)

                        current_milestone = self.project_model.get_project_current_milestone(project_name)
                        if current_milestone:
                            self.current_milestone_label.config(text=current_milestone)
                        else:
                            self.current_milestone_label.config(text="—")

                    self.project_model.save_data()
                    self.update_projects_tree()

    def collect_export_data(self, scope):
        """Собирает данные для экспорта"""
        data = {
            "project_name": self.project_model.current_project,
            "project_version": self.project_model.get_project_version(self.project_model.current_project),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "current_milestone": self.project_model.get_project_current_milestone(self.project_model.current_project),
            "sections": []
        }

        if self.project_model.current_object:
            data["object_name"] = self.project_model.current_object
            data["object_milestone"] = self.project_model.get_object_current_milestone(
                self.project_model.current_project, self.project_model.current_object)

        if scope == "current" and self.project_model.current_object:
            data["type"] = "object"
            section = self.collect_object_data(self.project_model.current_project,
                                               self.project_model.current_object)
            if section:
                data["sections"].append(section)

        elif scope == "current" and not self.project_model.current_object:
            data["type"] = "project_common"
            section = self.collect_project_common_data(self.project_model.current_project)
            if section:
                data["sections"].append(section)

        else:
            data["type"] = "full_project"
            common_section = self.collect_project_common_data(self.project_model.current_project)
            if common_section:
                data["sections"].append(common_section)

            project_data = self.project_model.projects[self.project_model.current_project]
            for object_name in project_data.get("objects", {}):
                object_section = self.collect_object_data(self.project_model.current_project, object_name)
                if object_section:
                    data["sections"].append(object_section)

        return data

    def collect_project_common_data(self, project_name):
        """Собирает данные общих чек-листов проекта"""
        if not self.checklist_tabs:
            return None

        section = {
            "name": "Общие чек-листы",
            "tabs": []
        }

        for tab_name, tab in self.checklist_tabs.items():
            if tab_name != "Генплан":
                tab_data = {
                    "name": tab_name,
                    "description": tab.tab_description,
                    "items": []
                }
                for item in tab.items:
                    item_desc = tab.checklist_items[item].get("description")
                    status = tab.get_item_status(item)
                    comment = tab.checklist_items[item]["comment"]
                    tab_data["items"].append({
                        "name": item,
                        "description": item_desc,
                        "status": status,
                        "status_text": "Done" if status == 1 else "BUG" if status == 2 else "—",
                        "comment": comment or ""
                    })
                section["tabs"].append(tab_data)

        return section

    def collect_object_data(self, project_name, object_name):
        """Собирает данные объекта"""
        if "Генплан" not in self.checklist_tabs:
            return None

        tab = self.checklist_tabs["Генплан"]
        section = {
            "name": f"Объект: {object_name}",
            "tabs": [{
                "name": "Генплан",
                "description": tab.tab_description,
                "items": []
            }]
        }

        for item in tab.items:
            item_desc = tab.checklist_items[item].get("description")
            status = tab.get_item_status(item)
            comment = tab.checklist_items[item]["comment"]
            section["tabs"][0]["items"].append({
                "name": item,
                "description": item_desc,
                "status": status,
                "status_text": "Done" if status == 1 else "BUG" if status == 2 else "—",
                "comment": comment or ""
            })

        return section