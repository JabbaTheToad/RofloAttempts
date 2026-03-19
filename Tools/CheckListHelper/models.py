import json
import os
from datetime import datetime
from config import get_data_path


class ProjectModel:
    """Модель для работы с проектами"""

    def __init__(self):
        self.projects = {}
        self.current_project = None
        self.current_object = None
        self.data_file = get_data_path()

    def load_data(self):
        """Загружает данные из файла"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.projects = json.load(f)
            except Exception:
                self.projects = {}
        return self.projects

    def save_data(self):
        """Сохраняет данные в файл"""
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(self.projects, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"Ошибка сохранения: {e}")
            return False

    def add_project(self, name, version, template, current_milestone=None, yougile_config=None):
        """Добавляет новый проект с указанием текущего этапа и настроек Yougile"""
        if name not in self.projects:
            self.projects[name] = {
                "version": version,
                "template": template,
                "current_milestone": current_milestone,
                "yougile": yougile_config or {},  # Настройки Yougile
                "milestones": {},
                "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "objects": {},
                "checklists": {}
            }
            return True
        return False

    def update_yougile_config(self, project_name, yougile_config):
        """Обновляет настройки Yougile для проекта"""
        if project_name in self.projects:
            self.projects[project_name]["yougile"] = yougile_config
            return True
        return False

    def get_yougile_config(self, project_name):
        """Возвращает настройки Yougile для проекта"""
        return self.projects.get(project_name, {}).get("yougile", {})

    def add_object(self, project_name, object_name, yougile_config=None):
        """Добавляет объект к проекту с возможностью указания настроек Yougile"""
        if project_name in self.projects and object_name not in self.projects[project_name]["objects"]:
            self.projects[project_name]["objects"][object_name] = {
                "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "yougile": yougile_config or {},  # Настройки Yougile для объекта
                "milestones": {},
                "checklists": {}
            }
            return True
        return False

    def update_object_yougile_config(self, project_name, object_name, yougile_config):
        """Обновляет настройки Yougile для объекта"""
        if project_name in self.projects and object_name in self.projects[project_name]["objects"]:
            self.projects[project_name]["objects"][object_name]["yougile"] = yougile_config
            return True
        return False

    def get_object_yougile_config(self, project_name, object_name):
        """Возвращает настройки Yougile для объекта"""
        try:
            return self.projects[project_name]["objects"][object_name].get("yougile", {})
        except:
            return {}

    def delete_project(self, project_name):
        """Удаляет проект"""
        if project_name in self.projects:
            del self.projects[project_name]
            return True
        return False

    def delete_object(self, project_name, object_name):
        """Удаляет объект"""
        if project_name in self.projects and object_name in self.projects[project_name]["objects"]:
            del self.projects[project_name]["objects"][object_name]
            return True
        return False

    def rename_project(self, old_name, new_name):
        """Переименовывает проект"""
        if old_name in self.projects and new_name not in self.projects:
            self.projects[new_name] = self.projects.pop(old_name)
            return True
        return False

    def rename_object(self, project_name, old_name, new_name):
        """Переименовывает объект"""
        if (project_name in self.projects and
                old_name in self.projects[project_name]["objects"] and
                new_name not in self.projects[project_name]["objects"]):
            self.projects[project_name]["objects"][new_name] = \
                self.projects[project_name]["objects"].pop(old_name)
            return True
        return False

    def get_project_template(self, project_name):
        """Возвращает шаблон проекта"""
        return self.projects.get(project_name, {}).get("template", "Основной_чеклист.txt")

    def get_project_version(self, project_name):
        """Возвращает версию проекта"""
        return self.projects.get(project_name, {}).get("version", "—")

    def get_project_current_milestone(self, project_name):
        """Возвращает текущий этап проекта"""
        return self.projects.get(project_name, {}).get("current_milestone")

    def set_project_current_milestone(self, project_name, milestone_name):
        """Устанавливает текущий этап проекта"""
        if project_name in self.projects:
            self.projects[project_name]["current_milestone"] = milestone_name
            return True
        return False

    def get_object_current_milestone(self, project_name, object_name):
        """Возвращает текущий этап объекта"""
        if project_name in self.projects and object_name in self.projects[project_name]["objects"]:
            return self.projects[project_name]["objects"][object_name].get("current_milestone")
        return None

    def set_object_current_milestone(self, project_name, object_name, milestone_name):
        """Устанавливает текущий этап объекта"""
        if project_name in self.projects and object_name in self.projects[project_name]["objects"]:
            self.projects[project_name]["objects"][object_name]["current_milestone"] = milestone_name
            return True
        return False

    def update_milestone_progress(self, project_name, object_name, milestone_name, progress_data):
        """Обновляет прогресс по этапу для проекта или объекта"""
        if object_name:
            # Для объекта
            if project_name in self.projects and object_name in self.projects[project_name]["objects"]:
                if "milestones" not in self.projects[project_name]["objects"][object_name]:
                    self.projects[project_name]["objects"][object_name]["milestones"] = {}
                self.projects[project_name]["objects"][object_name]["milestones"][milestone_name] = progress_data
        else:
            # Для проекта
            if project_name in self.projects:
                if "milestones" not in self.projects[project_name]:
                    self.projects[project_name]["milestones"] = {}
                self.projects[project_name]["milestones"][milestone_name] = progress_data

    def get_milestone_progress(self, project_name, object_name, milestone_name):
        """Возвращает прогресс по этапу"""
        try:
            if object_name:
                return self.projects[project_name]["objects"][object_name]["milestones"].get(milestone_name, {})
            else:
                return self.projects[project_name]["milestones"].get(milestone_name, {})
        except:
            return {}

    def update_project_template(self, project_name, template_name):
        """Обновляет шаблон проекта"""
        if project_name in self.projects:
            self.projects[project_name]["template"] = template_name
            return True
        return False

    def init_project_checklists(self, project_name, template_data):
        """Инициализирует чек-листы проекта"""
        if project_name in self.projects:
            self.projects[project_name]["checklists"] = {}
            for tab_name, items in template_data.items():
                if tab_name != "Генплан":
                    self.projects[project_name]["checklists"][tab_name] = {}
                    for item in items:
                        item_name = item["name"] if isinstance(item, dict) else item
                        self.projects[project_name]["checklists"][tab_name][item_name] = {
                            "status": 0,
                            "comment": None
                        }
            return True
        return False

    def init_object_checklists(self, project_name, object_name, template_data):
        """Инициализирует чек-листы объекта"""
        if (project_name in self.projects and
                object_name in self.projects[project_name]["objects"] and
                "Генплан" in template_data):
            self.projects[project_name]["objects"][object_name]["checklists"] = {}
            for item in template_data["Генплан"]:
                item_name = item["name"] if isinstance(item, dict) else item
                self.projects[project_name]["objects"][object_name]["checklists"][item_name] = {
                    "status": 0,
                    "comment": None
                }
            return True
        return False

    def save_project_item_status(self, project_name, tab_name, item, status, comment):
        """Сохраняет статус пункта проекта"""
        if project_name in self.projects:
            if tab_name not in self.projects[project_name]["checklists"]:
                self.projects[project_name]["checklists"][tab_name] = {}
            if item not in self.projects[project_name]["checklists"][tab_name]:
                self.projects[project_name]["checklists"][tab_name][item] = {}
            self.projects[project_name]["checklists"][tab_name][item] = {
                "status": status,
                "comment": comment
            }
            return True
        return False

    def save_object_item_status(self, project_name, object_name, item, status, comment):
        """Сохраняет статус пункта объекта"""
        if (project_name in self.projects and
                object_name in self.projects[project_name]["objects"]):
            if item not in self.projects[project_name]["objects"][object_name]["checklists"]:
                self.projects[project_name]["objects"][object_name]["checklists"][item] = {}
            self.projects[project_name]["objects"][object_name]["checklists"][item] = {
                "status": status,
                "comment": comment
            }
            return True
        return False

    def get_project_item_status(self, project_name, tab_name, item):
        """Возвращает статус пункта проекта"""
        try:
            return (self.projects[project_name]["checklists"][tab_name][item]["status"],
                    self.projects[project_name]["checklists"][tab_name][item]["comment"])
        except:
            return (0, None)

    def get_object_item_status(self, project_name, object_name, item):
        """Возвращает статус пункта объекта"""
        try:
            return (self.projects[project_name]["objects"][object_name]["checklists"][item]["status"],
                    self.projects[project_name]["objects"][object_name]["checklists"][item]["comment"])
        except:
            return (0, None)