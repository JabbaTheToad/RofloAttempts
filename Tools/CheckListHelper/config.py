import os
import json


# Конфигурация приложения
class Config:
    APP_TITLE = "Тестирование проектов - Чек-лист"
    APP_GEOMETRY = "1600x900"
    DATA_FILE = "projects_data.json"
    TEMPLATES_DIR = "checklist_templates"
    MILESTONES_DIR = "milestones"
    EXPORTS_DIR = "exports"
    THEME_FILE = "theme_settings.json"  # Файл для сохранения настроек темы

    # Настройки интерфейса
    CANVAS_HEIGHT = 500  # Высота области чек-листа
    CHECKLIST_ITEM_WIDTH = 40  # Ширина текста пункта

    # Настройки ширины колонок в дереве проектов
    TREE_COLUMN_WIDTHS = {
        "name": 200,
        "version": 80,
        "template": 120,
        "milestone": 100
    }

    # Светлая тема (по умолчанию)
    LIGHT_THEME = {
        "name": "Светлая",
        "bg": "#FFFFFF",
        "fg": "#000000",
        "select_bg": "#0078D7",
        "select_fg": "#FFFFFF",
        "button_bg": "#F0F0F0",
        "button_fg": "#000000",
        "entry_bg": "#FFFFFF",
        "entry_fg": "#000000",
        "tree_bg": "#FFFFFF",
        "tree_fg": "#000000",
        "tree_select_bg": "#0078D7",
        "tree_select_fg": "#FFFFFF",
        "notebook_bg": "#F0F0F0",
        "notebook_fg": "#000000",
        "notebook_select_bg": "#FFFFFF",
        "notebook_select_fg": "#000000",
        "progress_bg": "#0078D7",
        "status_done": "#4CAF50",
        "status_bug": "#F44336",
        "status_none": "#9E9E9E",
        "description_bg": "#FFF3E0",
        "description_fg": "#BF360C",
        "milestone_bg": "#E8EAF6",
        "milestone_fg": "#1A237E",
        "separator": "#CCCCCC",
        "hover_bg": "#E5F1FB",
        "yougile_bg": "#E3F2FD",  # Светло-голубой для Yougile
        "yougile_fg": "#0D47A1"  # Темно-синий для Yougile
    }

    # Тёмная тема
    DARK_THEME = {
        "name": "Тёмная",
        "bg": "#2D2D2D",
        "fg": "#FFFFFF",
        "select_bg": "#0078D7",
        "select_fg": "#FFFFFF",
        "button_bg": "#3C3C3C",
        "button_fg": "#FFFFFF",
        "entry_bg": "#3C3C3C",
        "entry_fg": "#FFFFFF",
        "tree_bg": "#252526",
        "tree_fg": "#FFFFFF",
        "tree_select_bg": "#0078D7",
        "tree_select_fg": "#FFFFFF",
        "notebook_bg": "#2D2D2D",
        "notebook_fg": "#FFFFFF",
        "notebook_select_bg": "#3C3C3C",
        "notebook_select_fg": "#FFFFFF",
        "progress_bg": "#0078D7",
        "status_done": "#4CAF50",
        "status_bug": "#F44336",
        "status_none": "#757575",
        "description_bg": "#1E3A5F",
        "description_fg": "#BBDEFB",
        "milestone_bg": "#1A237E",
        "milestone_fg": "#E8EAF6",
        "separator": "#555555",
        "hover_bg": "#3C3C3C",
        "yougile_bg": "#0D47A1",  # Темно-синий для Yougile
        "yougile_fg": "#E3F2FD"  # Светло-голубой для Yougile
    }

    # Текущая тема (по умолчанию светлая)
    current_theme = LIGHT_THEME.copy()

    @classmethod
    def load_theme(cls):
        """Загружает сохраненную тему"""
        try:
            if os.path.exists(cls.THEME_FILE):
                with open(cls.THEME_FILE, 'r', encoding='utf-8') as f:
                    theme_data = json.load(f)
                    if theme_data.get("theme") == "dark":
                        cls.current_theme = cls.DARK_THEME.copy()
                    else:
                        cls.current_theme = cls.LIGHT_THEME.copy()
        except:
            pass

    @classmethod
    def save_theme(cls, is_dark):
        """Сохраняет настройки темы"""
        try:
            with open(cls.THEME_FILE, 'w', encoding='utf-8') as f:
                json.dump({"theme": "dark" if is_dark else "light"}, f)
        except:
            pass

    @classmethod
    def toggle_theme(cls):
        """Переключает тему"""
        if cls.current_theme["name"] == "Светлая":
            cls.current_theme = cls.DARK_THEME.copy()
            cls.save_theme(True)
        else:
            cls.current_theme = cls.LIGHT_THEME.copy()
            cls.save_theme(False)
        return cls.current_theme


# Загружаем сохраненную тему при импорте
Config.load_theme()


# Функция для получения актуальных цветов
def get_colors():
    """Возвращает актуальные цвета из текущей темы"""
    return {
        "done": Config.current_theme["status_done"],
        "bug": Config.current_theme["status_bug"],
        "none": Config.current_theme["status_none"],
        "selected": Config.current_theme["select_bg"],
        "description_bg": Config.current_theme["description_bg"],
        "description_fg": Config.current_theme["description_fg"],
        "milestone_bg": Config.current_theme["milestone_bg"],
        "milestone_fg": Config.current_theme["milestone_fg"],
        "yougile_bg": Config.current_theme["yougile_bg"],
        "yougile_fg": Config.current_theme["yougile_fg"]
    }


# Экспортируем функцию для получения цветов
__all__ = ['Config', 'get_colors', 'get_template_path', 'get_milestone_path', 'get_data_path', 'get_exports_dir']


# Пути к файлам
def get_template_path(filename):
    """Возвращает полный путь к файлу шаблона"""
    return os.path.join(Config.TEMPLATES_DIR, filename)


def get_milestone_path(filename):
    """Возвращает полный путь к файлу этапа"""
    return os.path.join(Config.MILESTONES_DIR, filename)


def get_data_path():
    """Возвращает полный путь к файлу данных"""
    return Config.DATA_FILE


def get_exports_dir():
    """Возвращает путь к директории экспорта"""
    exports_dir = Config.EXPORTS_DIR
    if not os.path.exists(exports_dir):
        os.makedirs(exports_dir)
    return exports_dir