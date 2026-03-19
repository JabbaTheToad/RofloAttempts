import tkinter as tk
import webbrowser
from tkinter import ttk, messagebox, simpledialog
from config import Config, get_colors
from datetime import datetime


class ChecklistTab:
    """Класс для вкладки с чек-листом"""

    def __init__(self, parent, tab_name, items_data, app, description=None):
        self.parent = parent
        self.tab_name = tab_name
        self.items_data = items_data  # Список словарей с name и description
        self.items = [item["name"] for item in items_data]  # Для обратной совместимости
        self.tab_description = description
        self.app = app
        self.checklist_items = {}
        self.selection_vars = {}
        self.selected_item = None  # Текущий выбранный пункт для отображения описания
        self._loading = False  # Флаг для отслеживания загрузки данных - ВАЖНО: должен быть здесь!

        self.frame = ttk.Frame(parent)
        self.setup_ui()

    def get_colors(self):
        """Возвращает актуальные цвета из темы"""
        return get_colors()

    def update_theme(self):
        """Обновляет тему для всех элементов вкладки"""
        colors = self.get_colors()

        for item_name, item_data in self.checklist_items.items():
            frame = item_data["frame"]
            bg_color = frame.cget('background')

            # Обновляем текст пункта
            if "text_label" in item_data:
                item_data["text_label"].config(bg=bg_color, fg=Config.current_theme["fg"])

            # Обновляем метку комментария
            if "comment_label" in item_data:
                item_data["comment_label"].config(bg=bg_color, fg=colors["bug"])

            # Обновляем кнопку статуса
            if "btn" in item_data:
                status = item_data["var"].get()
                if status == 1:
                    item_data["btn"].config(bg=colors["done"])
                elif status == 2:
                    item_data["btn"].config(bg=colors["bug"])
                else:
                    item_data["btn"].config(bg="SystemButtonFace")

    def setup_ui(self):
        """Создает интерфейс вкладки"""
        colors = self.get_colors()

        # Верхняя панель с описанием вкладки (если есть)
        if self.tab_description:
            desc_frame = tk.Frame(self.frame, bg=colors["description_bg"], height=60)
            desc_frame.pack(fill=tk.X, pady=(0, 5))
            desc_frame.pack_propagate(False)

            desc_label = tk.Label(desc_frame, text=self.tab_description,
                                  bg=colors["description_bg"],
                                  fg=colors["description_fg"],
                                  font=('Arial', 9, 'italic'),
                                  wraplength=600, justify=tk.LEFT)
            desc_label.pack(padx=10, pady=5, fill=tk.BOTH, expand=True)

        # Используем Canvas для прокрутки
        self.canvas = tk.Canvas(self.frame, height=Config.CANVAS_HEIGHT,
                                highlightthickness=0, bg=Config.current_theme["bg"])

        # Вертикальный скроллбар
        self.v_scrollbar = ttk.Scrollbar(self.frame, orient="vertical", command=self.canvas.yview)

        # Создаем фрейм для содержимого
        self.scrollable_frame = tk.Frame(self.canvas, bg=Config.current_theme["bg"])

        # Настраиваем прокрутку
        self.scrollable_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)

        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw", tags="inner_frame")
        self.canvas.configure(yscrollcommand=self.v_scrollbar.set)

        # Размещаем элементы
        self.canvas.pack(side="left", fill="both", expand=True)
        self.v_scrollbar.pack(side="right", fill="y")

        # Создаем пункты с задержкой для плавности
        self.create_items_batch()

    def _on_frame_configure(self, event):
        """Обновляет область прокрутки при изменении размера фрейма"""
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        """Обновляет ширину внутреннего фрейма при изменении размера canvas"""
        self.canvas.itemconfig("inner_frame", width=event.width)

    def create_items_batch(self, start=0, batch_size=20):
        """Создает пункты пакетами для плавности"""
        end = min(start + batch_size, len(self.items_data))

        for i in range(start, end):
            self.create_item(self.scrollable_frame, self.items_data[i], i)

        if end < len(self.items_data):
            self.frame.after(10, lambda: self.create_items_batch(end, batch_size))

    def create_item(self, parent, item_data, row):
        """Создает отдельный пункт"""
        colors = self.get_colors()
        item_name = item_data["name"]
        item_desc = item_data.get("description")

        # Основной фрейм для пункта
        frame = tk.Frame(parent, bg=parent.cget('background'))
        frame.grid(row=row, column=0, sticky=tk.EW, pady=1)
        frame.columnconfigure(1, weight=1)

        bg_color = frame.cget('background')

        # Переменная для статуса
        status_var = tk.IntVar()

        # Переменная для выбора пункта
        select_var = tk.BooleanVar()
        self.selection_vars[item_name] = select_var

        self.checklist_items[item_name] = {
            "var": status_var,
            "comment": None,
            "frame": frame,
            "select_var": select_var,
            "description": item_desc
        }

        # Кнопка для отметки статуса
        status_btn = tk.Button(frame, text="⚪", width=2, relief=tk.FLAT,
                               bg="SystemButtonFace",
                               command=lambda i=item_name: self.show_status_dialog(i))
        status_btn.grid(row=0, column=0, padx=(0, 2))

        # Текст пункта (кликабельный для показа описания)
        text_label = tk.Label(frame, text=item_name, anchor=tk.W, bg=bg_color,
                              fg=Config.current_theme["fg"], cursor="hand2")
        text_label.grid(row=0, column=1, sticky=tk.W, padx=2)
        text_label.bind("<Button-1>", lambda e, i=item_name: self.show_item_description(i))

        # Метка для комментария
        comment_label = tk.Label(frame, text="", foreground=colors["bug"],
                                 font=('Arial', 9, 'italic'), bg=bg_color)
        comment_label.grid(row=0, column=2, sticky=tk.W, padx=2)

        # Чекбокс для выбора пункта
        select_cb = ttk.Checkbutton(frame, variable=select_var,
                                    command=self.on_selection_change)
        select_cb.grid(row=0, column=3, padx=(2, 0))

        self.checklist_items[item_name]["btn"] = status_btn
        self.checklist_items[item_name]["text_label"] = text_label
        self.checklist_items[item_name]["comment_label"] = comment_label
        self.checklist_items[item_name]["select_cb"] = select_cb

    def show_item_description(self, item_name):
        """Показывает описание выбранного пункта в правой панели"""
        if item_name in self.checklist_items:
            self.selected_item = item_name
            description = self.checklist_items[item_name].get("description")
            self.app.show_item_description(self.tab_name, item_name, description)

    def on_selection_change(self):
        """Обработчик изменения выделения"""
        self.frame.after(10, self.app.update_bulk_buttons)

    def get_selected_items(self):
        """Возвращает список выбранных пунктов"""
        return [item for item, var in self.selection_vars.items() if var.get()]

    def center_window(self, window):
        """Центрирует окно относительно главного окна"""
        window.update_idletasks()

        main_x = self.app.root.winfo_x()
        main_y = self.app.root.winfo_y()
        main_width = self.app.root.winfo_width()
        main_height = self.app.root.winfo_height()

        window_width = window.winfo_width()
        window_height = window.winfo_height()

        x = main_x + (main_width // 2) - (window_width // 2)
        y = main_y + (main_height // 2) - (window_height // 2)

        window.geometry(f"+{x}+{y}")

        window.transient(self.app.root)
        window.grab_set()
        window.focus_set()
        window.lift()
        window.attributes('-topmost', True)
        window.after(100, lambda: window.attributes('-topmost', False))

    def show_status_dialog(self, item):
        """Показывает диалог выбора статуса"""
        colors = self.get_colors()

        dialog = tk.Toplevel(self.app.root)
        dialog.title("Выберите статус")
        dialog.geometry("300x150")
        dialog.resizable(False, False)

        self.center_window(dialog)

        ttk.Label(dialog, text=f"Пункт: {item}", wraplength=280).pack(pady=10)

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=10)

        def set_done():
            self.set_item_status(item, 1, None)
            dialog.destroy()

        def set_bug():
            dialog.destroy()
            self.show_comment_dialog(item)

        def set_none():
            self.set_item_status(item, 0, None)
            dialog.destroy()

        tk.Button(btn_frame, text="✓ Done", bg=colors["done"],
                  fg="white", width=10, command=set_done).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="⚠ BUG", bg=colors["bug"],
                  fg="white", width=10, command=set_bug).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="✕ Сброс", bg="gray",
                  fg="white", width=10, command=set_none).pack(side=tk.LEFT, padx=5)

    def show_comment_dialog(self, item):
        """Показывает диалог ввода комментария"""
        dialog = tk.Toplevel(self.app.root)
        dialog.title("Комментарий")
        dialog.geometry("400x150")
        dialog.resizable(False, False)

        self.center_window(dialog)

        ttk.Label(dialog, text=f"Опишите баг для: {item}", wraplength=380).pack(pady=10)

        comment_entry = tk.Text(dialog, width=40, height=3, wrap=tk.WORD,
                                bg=Config.current_theme["entry_bg"],
                                fg=Config.current_theme["entry_fg"],
                                insertbackground=Config.current_theme["fg"])
        comment_entry.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(comment_entry, command=comment_entry.yview)
        comment_entry.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        comment_entry.focus_set()

        def on_ctrl_v(event):
            try:
                clipboard_text = dialog.clipboard_get()
                comment_entry.insert(tk.INSERT, clipboard_text)
                return "break"
            except tk.TclError:
                pass

        def on_ctrl_a(event):
            comment_entry.tag_add(tk.SEL, "1.0", tk.END)
            comment_entry.mark_set(tk.INSERT, "1.0")
            comment_entry.see(tk.INSERT)
            return "break"

        comment_entry.bind('<Control-v>', on_ctrl_v)
        comment_entry.bind('<Control-V>', on_ctrl_v)
        comment_entry.bind('<Control-a>', on_ctrl_a)
        comment_entry.bind('<Control-A>', on_ctrl_a)

        def save_comment():
            comment = comment_entry.get(1.0, tk.END).strip()
            self.set_item_status(item, 2, comment if comment else "")
            dialog.destroy()

        def cancel():
            dialog.destroy()

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text="Сохранить", command=save_comment).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Отмена", command=cancel).pack(side=tk.LEFT, padx=5)

        comment_entry.bind('<Control-Return>', lambda e: save_comment())
        comment_entry.bind('<Escape>', lambda e: cancel())

    def set_item_status(self, item, status, comment):
        """Устанавливает статус пункта с созданием задачи в Yougile только для новых багов"""
        colors = self.get_colors()

        if item not in self.checklist_items:
            print(f"Предупреждение: Пункт '{item}' не найден в вкладке '{self.tab_name}'")
            return

        data = self.checklist_items[item]
        old_status = data["var"].get()

        # Важно: проверяем, что это действие пользователя, а не загрузка
        is_user_action = hasattr(self, '_loading') and not self._loading

        data["var"].set(status)
        data["comment"] = comment

        btn = data["btn"]
        comment_label = data["comment_label"]

        if status == 1:
            btn.config(text="✓", bg=colors["done"])
            comment_label.config(text="")
        elif status == 2:
            btn.config(text="⚠", bg=colors["bug"])
            if comment:
                short_comment = comment[:30] + "..." if len(comment) > 30 else comment
                comment_label.config(text=f"💬 {short_comment}")

            # Создаем задачу в Yougile ТОЛЬКО если это новое изменение (статус изменился с 0 или 1 на 2)
            # и это действие пользователя, а не загрузка данных
            if old_status != 2 and is_user_action:
                print(f"Создание задачи Yougile для {item}")  # Отладочный вывод
                self.create_yougile_task(item, comment)
        else:
            btn.config(text="⚪", bg="SystemButtonFace")
            comment_label.config(text="")

        self.frame.after(50, lambda: self.app.save_item_status(
            self.tab_name, item, status, comment))

    def create_yougile_task(self, item, comment):
        """Создает задачу в Yougile для отмеченного бага"""
        app = self.app

        # Получаем настройки Yougile для текущего элемента
        if app.project_model.current_object:
            yougile_config = app.project_model.get_object_yougile_config(
                app.project_model.current_project,
                app.project_model.current_object
            )
        else:
            yougile_config = app.project_model.get_yougile_config(
                app.project_model.current_project
            )

        # Проверяем, есть ли данные для интеграции
        column_id = yougile_config.get("column_id", "").strip()
        api_key = yougile_config.get("api_key", "").strip()

        if not column_id or not api_key:
            print("Нет данных для интеграции с Yougile")
            return  # Нет интеграции с Yougile

        # Формируем заголовок по умолчанию
        if app.project_model.current_object:
            default_title = f"[BUG] {app.project_model.current_project} / {app.project_model.current_object} - {item}"
        else:
            default_title = f"[BUG] {app.project_model.current_project} - {item}"

        # Получаем текущий этап из метки
        current_milestone = ""
        if hasattr(app, 'current_milestone_label'):
            milestone_text = app.current_milestone_label.cget("text")
            if milestone_text != "—":
                current_milestone = milestone_text

        # Формируем описание по умолчанию
        default_description = f"**Версия:** {app.project_model.get_project_version(app.project_model.current_project)}\n"
        default_description += f"**Этап:** {current_milestone if current_milestone else 'Не указан'}\n"
        default_description += f"**Раздел:** {self.tab_name}\n"
        default_description += f"**Пункт:** {item}\n"
        default_description += f"\n**Комментарий:**\n{comment}\n\n"

        # Добавляем временную метку
        from datetime import datetime
        default_description += f"*Создано автоматически из ChecklistHelper {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*"

        # Показываем диалог редактирования - передаем 4 аргумента
        self.show_yougile_edit_dialog(api_key, column_id, default_title, default_description)

    def show_yougile_edit_dialog(self, api_key, column_id, default_title, default_description):
        """Показывает диалог редактирования задачи перед отправкой в Yougile"""
        app = self.app

        dialog = tk.Toplevel(app.root)
        dialog.title("Редактирование задачи Yougile")
        dialog.geometry("600x500")
        dialog.transient(app.root)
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

        # Заголовок
        ttk.Label(content_frame, text="Название задачи:", font=('Arial', 10, 'bold')).pack(pady=(10, 5), anchor=tk.W,
                                                                                           padx=10)
        title_entry = ttk.Entry(content_frame, width=70)
        title_entry.insert(0, default_title)
        title_entry.pack(pady=5, padx=10, fill=tk.X)

        # Описание
        ttk.Label(content_frame, text="Описание задачи:", font=('Arial', 10, 'bold')).pack(pady=(10, 5), anchor=tk.W,
                                                                                           padx=10)

        # Текстовое поле для описания с прокруткой
        text_frame = ttk.Frame(content_frame)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        description_text = tk.Text(text_frame, wrap=tk.WORD, width=70, height=15,
                                   bg=Config.current_theme["entry_bg"],
                                   fg=Config.current_theme["entry_fg"],
                                   insertbackground=Config.current_theme["fg"])
        description_text.insert(1.0, default_description)

        text_scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=description_text.yview)
        description_text.configure(yscrollcommand=text_scrollbar.set)

        description_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        text_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Информация
        info_label = ttk.Label(content_frame,
                               text="Вы можете отредактировать название и описание задачи перед отправкой.",
                               font=('Arial', 9, 'italic'), foreground="gray")
        info_label.pack(pady=10, padx=10)

        # Кнопки
        button_frame = ttk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=20, padx=10)

        def send_task():
            title = title_entry.get().strip()
            description = description_text.get(1.0, tk.END).strip()

            if not title:
                messagebox.showerror("Ошибка", "Введите название задачи")
                return

            dialog.destroy()
            self.send_to_yougile(api_key, column_id, title, description)

        def cancel():
            dialog.destroy()

        ttk.Button(button_frame, text="📤 Отправить в Yougile", command=send_task, width=20).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✕ Отмена", command=cancel, width=20).pack(side=tk.LEFT, padx=5)

    def send_to_yougile(self, api_key, column_id, title, description):
        """Отправляет задачу в Yougile"""
        app = self.app

        # Создаем задачу
        from yougile_auth import YougileAPI
        yougile_api = YougileAPI(api_key)

        # Показываем индикатор загрузки
        loading_dialog = tk.Toplevel(app.root)
        loading_dialog.title("Создание задачи")
        loading_dialog.geometry("300x100")
        loading_dialog.transient(app.root)
        loading_dialog.grab_set()

        # Центрируем окно
        app.center_window(loading_dialog)

        ttk.Label(loading_dialog, text="Создание задачи в Yougile...").pack(pady=20)
        progress = ttk.Progressbar(loading_dialog, mode='indeterminate')
        progress.pack(pady=10)
        progress.start(10)

        # Обновляем интерфейс
        loading_dialog.update()

        # Создаем задачу
        success, result = yougile_api.create_task(column_id, title, description)

        # Закрываем диалог загрузки
        loading_dialog.destroy()

        if success:
            # Показываем сообщение об успехе
            messagebox.showinfo("Успех", f"Задача успешно создана в Yougile!\nID задачи: {result}")
        else:
            messagebox.showerror("Ошибка", f"Не удалось создать задачу:\n{result}")

    def get_item_status(self, item):
        """Возвращает статус пункта"""
        if item in self.checklist_items:
            return self.checklist_items[item]["var"].get()
        return 0

    def mark_selected_done(self):
        """Помечает выбранные пункты как Done"""
        selected = self.get_selected_items()
        if selected:
            for item in selected:
                self.frame.after(10, lambda i=item: self.set_item_status(i, 1, None))
                self.selection_vars[item].set(False)
            self.frame.after(100, self.app.update_bulk_buttons)

    def mark_selected_bug(self):
        """Помечает выбранные пункты как BUG"""
        selected = self.get_selected_items()
        if selected:
            dialog = tk.Toplevel(self.app.root)
            dialog.title("Комментарий для выбранных пунктов")
            dialog.geometry("400x150")
            dialog.resizable(False, False)

            self.center_window(dialog)

            ttk.Label(dialog, text=f"Введите комментарий для {len(selected)} пунктов:",
                      wraplength=380).pack(pady=10)

            comment_entry = tk.Text(dialog, width=40, height=3, wrap=tk.WORD,
                                    bg=Config.current_theme["entry_bg"],
                                    fg=Config.current_theme["entry_fg"],
                                    insertbackground=Config.current_theme["fg"])
            comment_entry.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

            scrollbar = ttk.Scrollbar(comment_entry, command=comment_entry.yview)
            comment_entry.configure(yscrollcommand=scrollbar.set)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

            comment_entry.focus_set()

            def on_ctrl_v(event):
                try:
                    clipboard_text = dialog.clipboard_get()
                    comment_entry.insert(tk.INSERT, clipboard_text)
                    return "break"
                except tk.TclError:
                    pass

            comment_entry.bind('<Control-v>', on_ctrl_v)
            comment_entry.bind('<Control-V>', on_ctrl_v)

            def save_comment():
                comment = comment_entry.get(1.0, tk.END).strip()
                for item in selected:
                    self.frame.after(10, lambda i=item: self.set_item_status(i, 2, comment))
                    self.selection_vars[item].set(False)
                dialog.destroy()
                self.frame.after(100, self.app.update_bulk_buttons)

            def cancel():
                dialog.destroy()

            btn_frame = ttk.Frame(dialog)
            btn_frame.pack(pady=10)

            ttk.Button(btn_frame, text="Сохранить", command=save_comment).pack(side=tk.LEFT, padx=5)
            ttk.Button(btn_frame, text="Отмена", command=cancel).pack(side=tk.LEFT, padx=5)

            comment_entry.bind('<Control-Return>', lambda e: save_comment())
            comment_entry.bind('<Escape>', lambda e: cancel())

    def reset_selected(self):
        """Сбрасывает выбранные пункты"""
        selected = self.get_selected_items()
        if selected:
            for item in selected:
                self.frame.after(10, lambda i=item: self.set_item_status(i, 0, None))
                self.selection_vars[item].set(False)
            self.frame.after(100, self.app.update_bulk_buttons)

    def mark_all_done(self):
        """Помечает все пункты как Done"""
        if messagebox.askyesno("Подтверждение",
                               f"Пометить все пункты вкладки '{self.tab_name}' как Done?"):
            for item in self.items:
                self.frame.after(10, lambda i=item: self.set_item_status(i, 1, None))

    def mark_all_bug(self):
        """Помечает все пункты как BUG"""
        dialog = tk.Toplevel(self.app.root)
        dialog.title("Комментарий для всех багов")
        dialog.geometry("400x150")
        dialog.resizable(False, False)

        self.center_window(dialog)

        ttk.Label(dialog, text="Введите общий комментарий для всех багов:",
                  wraplength=380).pack(pady=10)

        comment_entry = tk.Text(dialog, width=40, height=3, wrap=tk.WORD,
                                bg=Config.current_theme["entry_bg"],
                                fg=Config.current_theme["entry_fg"],
                                insertbackground=Config.current_theme["fg"])
        comment_entry.pack(pady=5, padx=10, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(comment_entry, command=comment_entry.yview)
        comment_entry.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        comment_entry.focus_set()

        def on_ctrl_v(event):
            try:
                clipboard_text = dialog.clipboard_get()
                comment_entry.insert(tk.INSERT, clipboard_text)
                return "break"
            except tk.TclError:
                pass

        comment_entry.bind('<Control-v>', on_ctrl_v)
        comment_entry.bind('<Control-V>', on_ctrl_v)

        def save_comment():
            comment = comment_entry.get(1.0, tk.END).strip()
            dialog.destroy()

            if messagebox.askyesno("Подтверждение",
                                   f"Пометить все пункты вкладки '{self.tab_name}' как BUG?"):
                for item in self.items:
                    self.frame.after(10, lambda i=item: self.set_item_status(i, 2, comment))

        def cancel():
            dialog.destroy()

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text="Продолжить", command=save_comment).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Отмена", command=cancel).pack(side=tk.LEFT, padx=5)

        comment_entry.bind('<Control-Return>', lambda e: save_comment())
        comment_entry.bind('<Escape>', lambda e: cancel())

    def reset_all(self):
        """Сбрасывает все пункты"""
        if messagebox.askyesno("Подтверждение",
                               f"Сбросить все пункты вкладки '{self.tab_name}'?"):
            for item in self.items:
                self.frame.after(10, lambda i=item: self.set_item_status(i, 0, None))


class BulkOperationsPanel:
    """Панель массовых операций с отображением описаний"""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.frame = ttk.LabelFrame(parent, text="Массовые операции и информация", padding="10")
        self.frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))

        self.done_btn = None
        self.bug_btn = None
        self.reset_btn = None
        self.info_label = None
        self.desc_frame = None
        self.desc_title = None
        self.desc_text = None

        self.setup_ui()

    def setup_ui(self):
        """Создает интерфейс панели"""
        button_frame = ttk.Frame(self.frame)
        button_frame.pack(fill=tk.X, pady=5)

        self.done_btn = ttk.Button(button_frame, text="✅ Пометить всё\nкак Done",
                                   command=self.app.mark_all_done,
                                   style="Success.TButton")
        self.done_btn.pack(pady=2, fill=tk.X)

        self.bug_btn = ttk.Button(button_frame, text="⚠ Пометить всё\nкак BUG",
                                  command=self.app.mark_all_bug,
                                  style="Warning.TButton")
        self.bug_btn.pack(pady=2, fill=tk.X)

        self.reset_btn = ttk.Button(button_frame, text="🔄 Сбросить всё",
                                    command=self.app.reset_all,
                                    style="Danger.TButton")
        self.reset_btn.pack(pady=2, fill=tk.X)

        ttk.Separator(self.frame, orient=tk.HORIZONTAL).pack(pady=10, fill=tk.X)

        self.info_label = ttk.Label(self.frame, text="Применяется к\nтекущей вкладке",
                                    justify=tk.CENTER, font=('Arial', 9, 'italic'))
        self.info_label.pack(pady=5)

        ttk.Separator(self.frame, orient=tk.HORIZONTAL).pack(pady=10, fill=tk.X)

        # Панель для отображения описания выбранного пункта
        self.desc_frame = ttk.LabelFrame(self.frame, text="📝 Описание", padding="10")
        self.desc_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # Заголовок выбранного пункта
        self.desc_title = ttk.Label(self.desc_frame, text="Выберите пункт для просмотра описания",
                                    font=('Arial', 9, 'bold'), wraplength=200)
        self.desc_title.pack(pady=5)

        # Текст описания с прокруткой
        desc_text_frame = ttk.Frame(self.desc_frame)
        desc_text_frame.pack(fill=tk.BOTH, expand=True)

        desc_scrollbar = ttk.Scrollbar(desc_text_frame)
        desc_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.desc_text = tk.Text(desc_text_frame, height=8, width=25, wrap=tk.WORD,
                                 font=('Arial', 9), yscrollcommand=desc_scrollbar.set,
                                 bg=Config.current_theme["entry_bg"],
                                 fg=Config.current_theme["entry_fg"],
                                 insertbackground=Config.current_theme["fg"])
        self.desc_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        desc_scrollbar.config(command=self.desc_text.yview)

        # Начальное состояние
        self.desc_text.insert(tk.END, "Кликните на любой пункт чек-листа, чтобы увидеть его описание.")
        self.desc_text.config(state=tk.DISABLED)

        # Стили для кнопок
        style = ttk.Style()
        style.configure("Success.TButton", foreground="green")
        style.configure("Warning.TButton", foreground="orange")
        style.configure("Danger.TButton", foreground="red")

    def update_buttons(self, has_selection):
        """Обновляет текст кнопок в зависимости от наличия выделения"""
        if has_selection:
            self.done_btn.config(text="✅ Пометить выбранное\nкак Done")
            self.bug_btn.config(text="⚠ Пометить выбранное\nкак BUG")
            self.reset_btn.config(text="🔄 Сбросить выбранное")
            self.info_label.config(text="Применяется к\nвыбранным пунктам")
        else:
            self.done_btn.config(text="✅ Пометить всё\nкак Done")
            self.bug_btn.config(text="⚠ Пометить всё\nкак BUG")
            self.reset_btn.config(text="🔄 Сбросить всё")
            self.info_label.config(text="Применяется к\nтекущей вкладке")

    def show_description(self, tab_name, item_name, description):
        """Отображает описание выбранного пункта"""
        self.desc_title.config(text=f"📌 {tab_name} › {item_name}")

        self.desc_text.config(state=tk.NORMAL)
        self.desc_text.delete(1.0, tk.END)

        if description:
            self.desc_text.insert(tk.END, description)
        else:
            self.desc_text.insert(tk.END, "Описание отсутствует.")

        self.desc_text.config(state=tk.DISABLED)


class StatsPanel:
    """Панель статистики и прогресса"""

    def __init__(self, parent, app):
        self.parent = parent
        self.app = app
        self.frame = ttk.Frame(parent)

        self.progress_var = tk.DoubleVar()
        self.total_label = None
        self.done_label = None
        self.bug_label = None
        self.progress_label = None
        self.progress_bar = None

        self.setup_ui()

    def setup_ui(self):
        """Создает интерфейс панели"""
        progress_frame = ttk.Frame(self.frame)
        progress_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Label(progress_frame, text="Прогресс:").pack(side=tk.LEFT, padx=5)
        self.progress_bar = ttk.Progressbar(progress_frame, length=300,
                                            variable=self.progress_var, maximum=100)
        self.progress_bar.pack(side=tk.LEFT, padx=5)
        self.progress_label = ttk.Label(progress_frame, text="0%")
        self.progress_label.pack(side=tk.LEFT)

        stats_frame = ttk.Frame(self.frame)
        stats_frame.pack(side=tk.RIGHT, padx=20)

        ttk.Label(stats_frame, text="Всего:").pack(side=tk.LEFT, padx=2)
        self.total_label = ttk.Label(stats_frame, text="0",
                                     font=('Arial', 10, 'bold'))
        self.total_label.pack(side=tk.LEFT, padx=5)

        ttk.Label(stats_frame, text="✅ Done:").pack(side=tk.LEFT, padx=10)
        self.done_label = ttk.Label(stats_frame, text="0",
                                    font=('Arial', 10, 'bold'),
                                    foreground=Config.current_theme["status_done"])
        self.done_label.pack(side=tk.LEFT, padx=5)

        ttk.Label(stats_frame, text="🐞 BUG:").pack(side=tk.LEFT, padx=10)
        self.bug_label = ttk.Label(stats_frame, text="0",
                                   font=('Arial', 10, 'bold'),
                                   foreground=Config.current_theme["status_bug"])
        self.bug_label.pack(side=tk.LEFT, padx=5)

    def pack(self, **kwargs):
        """Метод для размещения панели"""
        self.frame.pack(**kwargs)

    def update_stats(self, total, done, bug):
        """Обновляет статистику"""
        self.total_label.config(text=str(total))
        self.done_label.config(text=str(done))
        self.bug_label.config(text=str(bug))

        if total > 0:
            progress = ((done + bug) / total) * 100
            self.progress_var.set(progress)
            self.progress_label.config(text=f"{int(progress)}%")

            bug_percentage = (bug / total) * 100 if total > 0 else 0
            if bug_percentage > 0:
                self.progress_bar['style'] = 'red.Horizontal.TProgressbar'
            elif progress < 30:
                self.progress_bar['style'] = 'yellow.Horizontal.TProgressbar'
            else:
                self.progress_bar['style'] = 'green.Horizontal.TProgressbar'