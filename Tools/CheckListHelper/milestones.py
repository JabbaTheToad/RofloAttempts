import os
import json
import re
from config import Config, get_milestone_path


class MilestoneManager:
    """Менеджер этапов разработки"""

    def __init__(self):
        self.available_milestones = {}
        self.milestones_dir = Config.MILESTONES_DIR
        self._ensure_milestones_dir()
        self.load_milestones()

    def _ensure_milestones_dir(self):
        """Создает директорию для этапов если её нет"""
        if not os.path.exists(self.milestones_dir):
            os.makedirs(self.milestones_dir)
            self._create_default_milestones()

    def _create_default_milestones(self):
        """Создает этапы по умолчанию"""
        default_milestones = {
            "Этап 1 (Базовый).json": {
                "name": "Этап 1 (Базовый)",
                "description": "Первичная настройка проекта и базовые точки",
                "items": [
                    {
                        "name": "Основные поинты",
                        "description": "playerStart, housePoint, floorpoint, yard",
                        "checklist_items": [
                            "playerStart - точка старта игрока",
                            "housePoint - точка дома",
                            "floorpoint - точка этажа",
                            "yard - точка двора"
                        ]
                    },
                    {
                        "name": "Инфрапоинты",
                        "description": "Точки инфраструктуры на карте",
                        "checklist_items": [
                            "Инфрапоинты образования",
                            "Инфрапоинты медицины",
                            "Инфрапоинты спорта",
                            "Инфрапоинты торговли"
                        ]
                    },
                    {
                        "name": "навмеш 3d-тур по двору",
                        "description": "Навигационный меш для 3D-тура",
                        "checklist_items": [
                            "Корректное построение навмеша",
                            "Отсутствие провалов",
                            "Плавность перемещения"
                        ]
                    },
                    {
                        "name": "Видеотур",
                        "description": "Базовые проверки видеотура",
                        "checklist_items": [
                            "Запуск видео",
                            "Остановка видео",
                            "Перемотка"
                        ]
                    },
                    {
                        "name": "Подложка жк и лого в инфраструктуре",
                        "description": "Проверка отображения подложки и лого",
                        "checklist_items": [
                            "Подложка ЖК отображается корректно",
                            "Логотип ЖК отображается",
                            "Корректное позиционирование"
                        ]
                    },
                    {
                        "name": "Подпись улиц",
                        "description": "Проверка подписей улиц на карте",
                        "checklist_items": [
                            "Подписи всех улиц",
                            "Корректное отображение",
                            "Читаемость шрифтов"
                        ]
                    },
                    {
                        "name": "Положение солнца",
                        "description": "Проверка освещения",
                        "checklist_items": [
                            "Корректное положение солнца",
                            "Тени от объектов",
                            "Смена освещения по времени"
                        ]
                    },
                    {
                        "name": "Иконка приложения",
                        "description": "Проверка иконки",
                        "checklist_items": [
                            "Иконка отображается",
                            "Корректный размер",
                            "Качество изображения"
                        ]
                    },
                    {
                        "name": "Интерфейс",
                        "description": "Проверка основных разделов интерфейса",
                        "checklist_items": [
                            "Главное меню - доступность всех пунктов",
                            "Инфраструктура - открытие раздела",
                            "О проекте - отображение информации",
                            "Начало-конец сеанса - проверка цикла",
                            "О разработчике - информация",
                            "Смена времени - работа ползунка",
                            "Видеотур - доступность",
                            "Поиск и Избранное - функциональность"
                        ]
                    }
                ]
            },
            "Этап 2 (Детальный).json": {
                "name": "Этап 2 (Детальный)",
                "description": "Детальная проверка всех систем",
                "items": [
                    {
                        "name": "Квартиры",
                        "description": "Детальная проверка квартир",
                        "checklist_items": [
                            "Отображение всех квартир на плане",
                            "Корректные цены",
                            "Правильные площади",
                            "Статусы продаж"
                        ]
                    },
                    {
                        "name": "3D-туры",
                        "description": "Проверка всех 3D-туров",
                        "checklist_items": [
                            "3D-тур по квартире",
                            "3D-тур по этажу",
                            "3D-тур по двору",
                            "Плавность перехода"
                        ]
                    },
                    {
                        "name": "Фильтры",
                        "description": "Проверка всех фильтров",
                        "checklist_items": [
                            "Фильтр по цене",
                            "Фильтр по площади",
                            "Фильтр по этажу",
                            "Фильтр по отделке"
                        ]
                    }
                ]
            }
        }

        for filename, content in default_milestones.items():
            filepath = get_milestone_path(filename)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(content, f, ensure_ascii=False, indent=2)

    def load_milestones(self):
        """Загружает доступные этапы из JSON файлов"""
        self.available_milestones = {}
        for filename in os.listdir(self.milestones_dir):
            if filename.endswith('.json'):
                filepath = get_milestone_path(filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        milestone = json.load(f)
                    self.available_milestones[filename] = milestone
                except Exception as e:
                    print(f"Ошибка загрузки этапа {filename}: {e}")

    def get_milestone_names(self):
        """Возвращает список названий этапов"""
        return [data["name"] for data in self.available_milestones.values()]

    def get_milestone_data(self, milestone_name):
        """Возвращает данные этапа по названию"""
        for filename, data in self.available_milestones.items():
            if data["name"] == milestone_name:
                return data
        return None

    def import_milestone(self, filepath):
        """Импортирует этап из JSON файла"""
        try:
            dest_filename = os.path.basename(filepath)
            dest_path = get_milestone_path(dest_filename)

            with open(filepath, 'r', encoding='utf-8') as f:
                milestone_data = json.load(f)

            # Проверяем структуру
            if not all(k in milestone_data for k in ["name", "description", "items"]):
                return False, "Неверный формат файла этапа"

            # Копируем файл
            import shutil
            shutil.copy2(filepath, dest_path)

            self.load_milestones()
            return True, dest_filename
        except Exception as e:
            return False, str(e)

    def save_milestone(self, name, description, items):
        """Сохраняет новый этап"""
        filename = f"{name}.json"
        filepath = get_milestone_path(filename)

        milestone_data = {
            "name": name,
            "description": description,
            "items": items
        }

        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(milestone_data, f, ensure_ascii=False, indent=2)
            self.load_milestones()
            return True, filename
        except Exception as e:
            return False, str(e)

    def get_milestone_content(self, milestone_name):
        """Возвращает содержимое этапа"""
        for filename, data in self.available_milestones.items():
            if data["name"] == milestone_name:
                filepath = get_milestone_path(filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        return True, f.read()
                except Exception as e:
                    return False, str(e)
        return False, "Этап не найден"