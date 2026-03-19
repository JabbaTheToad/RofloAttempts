import logging
from ui import ChecklistApp
import tkinter as tk

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('checklist_helper.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger('main')


def main():
    logger.info("=" * 60)
    logger.info("ЗАПУСК ПРИЛОЖЕНИЯ")
    logger.info("=" * 60)

    root = tk.Tk()
    app = ChecklistApp(root)

    logger.info("Главное окно создано, запуск mainloop")
    root.mainloop()

    logger.info("Приложение завершено")


if __name__ == "__main__":
    main()