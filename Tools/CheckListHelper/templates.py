import os
import shutil
import re
from config import Config, get_template_path


class TemplateManager:
    """Менеджер шаблонов чек-листов с поддержкой описаний"""

    def __init__(self):
        self.available_templates = {}
        self.templates_dir = Config.TEMPLATES_DIR
        self._ensure_templates_dir()
        self.load_templates()

    def _ensure_templates_dir(self):
        """Создает директорию для шаблонов если её нет"""
        if not os.path.exists(self.templates_dir):
            os.makedirs(self.templates_dir)
            self._create_default_templates()

    def _create_default_templates(self):
        """Создает шаблоны по умолчанию с описаниями"""
        default_templates = {
            "example1.txt": """Время
desc: Панель управления временем в нижней части приложения. Позволяет управлять отображением времени суток и погодными эффектами.
- Ползунок/полоска
desc: Позволяет плавно изменять время суток. Должен работать без рывков и задержек.
- Ускорить
desc: Кнопка ускорения времени. При нажатии время начинает течь быстрее для демонстрации смены дня и ночи.
- Времена года - Осадки
desc: Переключение между временами года и включение/отключение осадков. Должны меняться визуальные эффекты.
- Текущее время
desc: Устанавливает текущее системное время. Переход должен быть плавным.
- День/ночь
desc: Быстрое переключение между днем (12:00) и ночью (00:00). Должен быть плавный переход.
,

            "example2.txt": """Генплан
desc: Детальный план территории с полной информацией о каждом объекте.
- Корпуса - Отображение на карте
desc: Все корпуса должны быть видны на карте с правильными контурами.
- Корпуса - Кликабельность
desc: При клике на корпус должна открываться информация о нем.
        }

        for filename, content in default_templates.items():
            filepath = get_template_path(filename)
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)

    def load_templates(self):
        """Загружает доступные шаблоны из txt файлов с поддержкой описаний"""
        self.available_templates = {}
        for filename in os.listdir(self.templates_dir):
            if filename.endswith('.txt'):
                filepath = get_template_path(filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    self.available_templates[filename] = self.parse_template(content)
                except Exception as e:
                    print(f"Ошибка загрузки шаблона {filename}: {e}")

    def parse_template(self, content):
        """Парсит содержимое шаблона в структуру чек-листов с описаниями"""
        checklists = {}
        current_tab = None
        current_tab_desc = None
        current_item = None

        lines = content.split('\n')
        i = 0

        while i < len(lines):
            line = lines[i].strip()

            if not line:
                i += 1
                continue

            if not line.startswith('-') and not line.startswith('desc:'):
                # Это название вкладки
                current_tab = line
                current_tab_desc = None
                checklists[current_tab] = {
                    "items": [],
                    "description": None
                }

                # Проверяем следующую строку на наличие описания вкладки
                if i + 1 < len(lines) and lines[i + 1].strip().startswith('desc:'):
                    desc_line = lines[i + 1].strip()
                    current_tab_desc = desc_line[5:].strip()  # Убираем "desc:"
                    checklists[current_tab]["description"] = current_tab_desc
                    i += 1  # Пропускаем строку с описанием

            elif line.startswith('-'):
                # Это пункт чек-листа
                if current_tab:
                    item_name = line[1:].strip()
                    item_desc = None

                    # Проверяем следующую строку на наличие описания пункта
                    if i + 1 < len(lines) and lines[i + 1].strip().startswith('desc:'):
                        desc_line = lines[i + 1].strip()
                        item_desc = desc_line[5:].strip()  # Убираем "desc:"
                        i += 1  # Пропускаем строку с описанием

                    checklists[current_tab]["items"].append({
                        "name": item_name,
                        "description": item_desc
                    })

            i += 1

        return checklists

    def get_template_names(self):
        """Возвращает список названий шаблонов"""
        return list(self.available_templates.keys())

    def get_template_data(self, template_name):
        """Возвращает данные шаблона по имени"""
        return self.available_templates.get(template_name, {})

    def import_template(self, filepath):
        """Импортирует шаблон из файла"""
        try:
            dest_filename = os.path.basename(filepath)
            dest_path = get_template_path(dest_filename)
            shutil.copy2(filepath, dest_path)
            self.load_templates()
            return True, dest_filename
        except Exception as e:
            return False, str(e)

    def save_template(self, filename, content):
        """Сохраняет новый шаблон"""
        if not filename.endswith('.txt'):
            filename += '.txt'

        filepath = get_template_path(filename)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            self.load_templates()
            return True, filename
        except Exception as e:
            return False, str(e)

    def get_template_content(self, template_name):
        """Возвращает содержимое шаблона"""
        filepath = get_template_path(template_name)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return True, f.read()
        except Exception as e:
            return False, str(e)