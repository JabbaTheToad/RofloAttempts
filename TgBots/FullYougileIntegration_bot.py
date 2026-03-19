import logging
import os
import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import re
import traceback

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
    ContextTypes
)
import requests

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.DEBUG  # Изменил на DEBUG для более подробного логирования
)
logger = logging.getLogger(__name__)

# Создаем отдельный логгер для отслеживания диалога
dialog_logger = logging.getLogger('dialog')
dialog_logger.setLevel(logging.DEBUG)

# Конфигурация
TOKEN = 'YourTgBotToken'  # Замените на токен вашего бота
YOUGILE_API_URL = 'https://ru.yougile.com/api-v2'

# Состояния для ConversationHandler
(
    AUTH_START,
    AUTH_ENTER_COMPANY,
    AUTH_ENTER_LOGIN,
    AUTH_ENTER_PASSWORD,
    SELECTING_PROJECT,
    SELECTING_BOARD,
    SELECTING_COLUMN,
    EDITING_TITLE,
    EDITING_DESCRIPTION,
    ADDING_ATTACHMENT,
    CONFIRMING_TASK,
    SEARCHING_BOARD
) = range(12)


class Database:
    """Класс для работы с базой данных SQLite"""

    def __init__(self, db_path='yougile_bot.db'):
        self.db_path = db_path
        self.init_db()
        logger.info(f"База данных инициализирована: {db_path}")

    def init_db(self):
        """Инициализация таблиц"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    company_id TEXT,
                    login TEXT,
                    api_key TEXT,
                    created_at TIMESTAMP,
                    last_used TIMESTAMP
                )
            ''')

            # Таблица для кэширования проектов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS projects_cache (
                    user_id INTEGER,
                    project_id TEXT,
                    project_name TEXT,
                    cached_at TIMESTAMP,
                    PRIMARY KEY (user_id, project_id)
                )
            ''')

            # Таблица для кэширования досок
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS boards_cache (
                    user_id INTEGER,
                    board_id TEXT,
                    board_name TEXT,
                    project_id TEXT,
                    cached_at TIMESTAMP,
                    PRIMARY KEY (user_id, board_id)
                )
            ''')

            conn.commit()
            logger.debug("Таблицы базы данных созданы/проверены")

    def save_user(self, user_id: int, company_id: str, login: str, api_key: str):
        """Сохранение данных пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            now = datetime.now()
            cursor.execute('''
                INSERT OR REPLACE INTO users (user_id, company_id, login, api_key, created_at, last_used)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, company_id, login, api_key, now, now))
            conn.commit()
            logger.info(f"Пользователь {user_id} сохранен в БД")

    def get_user(self, user_id: int) -> Optional[Dict]:
        """Получение данных пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT user_id, company_id, login, api_key, created_at, last_used
                FROM users WHERE user_id = ?
            ''', (user_id,))
            row = cursor.fetchone()

            if row:
                logger.debug(f"Пользователь {user_id} найден в БД")
                return {
                    'user_id': row[0],
                    'company_id': row[1],
                    'login': row[2],
                    'api_key': row[3],
                    'created_at': row[4],
                    'last_used': row[5]
                }
            logger.debug(f"Пользователь {user_id} не найден в БД")
            return None

    def update_last_used(self, user_id: int):
        """Обновление времени последнего использования"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE users SET last_used = ? WHERE user_id = ?
            ''', (datetime.now(), user_id))
            conn.commit()
            logger.debug(f"Обновлено время последнего использования для пользователя {user_id}")

    def cache_projects(self, user_id: int, projects: List[Dict]):
        """Кэширование проектов пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            now = datetime.now()

            # Очищаем старый кэш
            cursor.execute('DELETE FROM projects_cache WHERE user_id = ?', (user_id,))
            logger.debug(f"Очищен старый кэш проектов для пользователя {user_id}")

            # Сохраняем новые проекты
            for project in projects:
                cursor.execute('''
                    INSERT INTO projects_cache (user_id, project_id, project_name, cached_at)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, project['id'], project.get('title', 'Без названия'), now))

            conn.commit()
            logger.info(f"Сохранено {len(projects)} проектов в кэш для пользователя {user_id}")

    def get_cached_projects(self, user_id: int) -> List[Dict]:
        """Получение кэшированных проектов"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT project_id, project_name, cached_at
                FROM projects_cache WHERE user_id = ?
                ORDER BY project_name
            ''', (user_id,))

            rows = cursor.fetchall()
            projects = [{'id': row[0], 'title': row[1]} for row in rows]
            logger.debug(f"Получено {len(projects)} проектов из кэша для пользователя {user_id}")
            return projects

    def get_cached_boards(self, user_id: int) -> List[Dict]:
        """Получение кэшированных досок"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT board_id, board_name, project_id, cached_at
                FROM boards_cache WHERE user_id = ?
                ORDER BY board_name
            ''', (user_id,))

            rows = cursor.fetchall()
            boards = [{'id': row[0], 'title': row[1], 'projectId': row[2]} for row in rows]
            logger.debug(f"Получено {len(boards)} досок из кэша для пользователя {user_id}")
            return boards

    def cache_boards(self, user_id: int, boards: List[Dict]):
        """Кэширование досок пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            now = datetime.now()

            # Очищаем старый кэш
            cursor.execute('DELETE FROM boards_cache WHERE user_id = ?', (user_id,))
            logger.debug(f"Очищен старый кэш досок для пользователя {user_id}")

            # Сохраняем новые доски
            for board in boards:
                cursor.execute('''
                    INSERT INTO boards_cache (user_id, board_id, board_name, project_id, cached_at)
                    VALUES (?, ?, ?, ?, ?)
                ''', (user_id, board['id'], board.get('title', 'Без названия'),
                      board.get('projectId', ''), now))

            conn.commit()
            logger.info(f"Сохранено {len(boards)} досок в кэш для пользователя {user_id}")

    def search_boards(self, user_id: int, query: str) -> List[Dict]:
        """Поиск досок по названию"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT board_id, board_name, project_id
                FROM boards_cache 
                WHERE user_id = ? AND LOWER(board_name) LIKE ?
                ORDER BY board_name
                LIMIT 20
            ''', (user_id, f'%{query.lower()}%'))

            rows = cursor.fetchall()
            boards = [{'id': row[0], 'title': row[1], 'projectId': row[2]} for row in rows]
            logger.info(f"Поиск досок по запросу '{query}': найдено {len(boards)} результатов")
            return boards


# Инициализация базы данных
db = Database()


def get_headers(api_key: str) -> Dict[str, str]:
    """Возвращает заголовки для запросов к Yougile API"""
    return {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработчик команды /start"""
    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} вызвал команду /start")

    # Проверяем, авторизован ли пользователь
    user_data = db.get_user(user_id)

    if user_data:
        db.update_last_used(user_id)
        await update.message.reply_text(
            f"👋 С возвращением! Вы авторизованы как {user_data['login']}.\n\n"
            f"Просто перешли мне любое сообщение для создания задачи\n"
            f"или используй команду /new для создания пустой задачи."
        )
    else:
        await update.message.reply_text(
            "👋 Привет! Я помогу создать задачи в Yougile.\n\n"
            "Для начала работы необходимо авторизоваться в Yougile.\n"
            "Используй команду /login для входа."
        )
    return ConversationHandler.END


async def login_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает процесс авторизации"""
    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} начал авторизацию")

    await update.message.reply_text(
        "🔐 **Авторизация в Yougile**\n\n"
        "Для создания API ключа мне понадобятся:\n"
        "1️⃣ **ID компании** - можно найти в настройках Yougile или нажать Ctrl+Alt+Q (Windows/Linux) / Cmd+Option+Q (Mac)\n"
        "2️⃣ **Email/логин** от аккаунта Yougile\n"
        "3️⃣ **Пароль** от аккаунта Yougile\n\n"
        "Введите ID компании:",
        parse_mode='Markdown'
    )
    return AUTH_ENTER_COMPANY


async def auth_enter_company(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает ввод ID компании"""
    user_id = update.effective_user.id
    company_id = update.message.text.strip()

    logger.info(f"Пользователь {user_id} ввел ID компании: {company_id}")
    context.user_data['auth_company'] = company_id

    await update.message.reply_text(
        "📧 Введите ваш email/логин в Yougile:"
    )
    return AUTH_ENTER_LOGIN


async def auth_enter_login(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает ввод логина"""
    user_id = update.effective_user.id
    login = update.message.text.strip()

    logger.info(f"Пользователь {user_id} ввел логин: {login}")
    context.user_data['auth_login'] = login

    await update.message.reply_text(
        "🔑 Введите ваш пароль:"
    )
    return AUTH_ENTER_PASSWORD


async def auth_enter_password(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает ввод пароля и создает API ключ"""
    user_id = update.effective_user.id
    password = update.message.text.strip()

    logger.info(f"Пользователь {user_id} ввел пароль (скрыт)")

    company_id = context.user_data.get('auth_company')
    login = context.user_data.get('auth_login')

    logger.info(f"Отправка запроса на создание API ключа для пользователя {login}")

    # Отправляем запрос на создание API ключа
    try:
        response = requests.post(
            f'{YOUGILE_API_URL}/auth/keys',
            json={
                'login': login,
                'password': password,
                'companyId': company_id
            }
        )

        logger.info(f"Ответ от API Yougile: статус {response.status_code}")

        if response.status_code == 201:
            data = response.json()
            api_key = data.get('key')

            logger.info(f"API ключ успешно получен для пользователя {user_id}")

            # Сохраняем пользователя в базу данных
            db.save_user(user_id, company_id, login, api_key)

            # Очищаем временные данные
            context.user_data.clear()

            await update.message.reply_text(
                "✅ **Авторизация успешна!**\n\n"
                "Теперь вы можете создавать задачи в Yougile.\n"
                "Просто перешлите мне любое сообщение или используйте /new",
                parse_mode='Markdown'
            )

            return ConversationHandler.END
        else:
            error_data = response.json()
            error_msg = error_data.get('message', 'Неизвестная ошибка')

            logger.error(f"Ошибка авторизации для пользователя {user_id}: {error_msg}")

            await update.message.reply_text(
                f"❌ **Ошибка авторизации:**\n{error_msg}\n\n"
                f"Попробуйте снова с помощью /login",
                parse_mode='Markdown'
            )
            return ConversationHandler.END

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка соединения при авторизации пользователя {user_id}: {str(e)}")
        logger.error(traceback.format_exc())

        await update.message.reply_text(
            f"❌ **Ошибка соединения:**\n{str(e)[:200]}\n\n"
            f"Попробуйте позже или проверьте подключение к интернету."
        )
        return ConversationHandler.END


async def logout(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Выход из аккаунта"""
    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} вышел из аккаунта")

    # Удаляем пользователя из базы данных
    with sqlite3.connect(db.db_path) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM users WHERE user_id = ?', (user_id,))
        cursor.execute('DELETE FROM projects_cache WHERE user_id = ?', (user_id,))
        cursor.execute('DELETE FROM boards_cache WHERE user_id = ?', (user_id,))
        conn.commit()

    await update.message.reply_text(
        "👋 Вы вышли из аккаунта Yougile.\n"
        "Для повторного входа используйте /login"
    )
    return ConversationHandler.END


async def new_task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает создание новой задачи"""
    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} начал создание новой задачи через /new")

    # Проверяем авторизацию
    user_data = db.get_user(user_id)
    if not user_data:
        logger.warning(f"Пользователь {user_id} попытался создать задачу без авторизации")
        await update.message.reply_text(
            "❌ Сначала необходимо авторизоваться.\n"
            "Используйте команду /login"
        )
        return ConversationHandler.END

    db.update_last_used(user_id)
    context.user_data['api_key'] = user_data['api_key']
    context.user_data['task_data'] = {
        'title': '',
        'description': '',
        'attachments': [],
        'project_id': None,
        'project_name': '',
        'board_id': None,
        'board_name': '',
        'column_id': None,
        'column_name': ''
    }

    logger.info(f"Данные пользователя {user_id} инициализированы, переход к выбору проекта")

    return await show_projects(update, context)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает пересланное сообщение"""
    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} отправил сообщение для создания задачи")

    # Проверяем, не находится ли пользователь в процессе авторизации
    if context.user_data.get('auth_company') or context.user_data.get('auth_login'):
        logger.debug(f"Пользователь {user_id} в процессе авторизации, игнорируем сообщение")
        return ConversationHandler.END

    # Проверяем авторизацию
    user_data = db.get_user(user_id)
    if not user_data:
        logger.warning(f"Неавторизованный пользователь {user_id} попытался создать задачу")
        await update.message.reply_text(
            "❌ Сначала необходимо авторизоваться.\n"
            "Используйте команду /login"
        )
        return ConversationHandler.END

    db.update_last_used(user_id)
    context.user_data['api_key'] = user_data['api_key']

    # Инициализируем данные задачи
    if 'task_data' not in context.user_data:
        context.user_data['task_data'] = {
            'title': '',
            'description': '',
            'attachments': [],
            'project_id': None,
            'project_name': '',
            'board_id': None,
            'board_name': '',
            'column_id': None,
            'column_name': ''
        }

    # Извлекаем текст из сообщения
    if update.message.text:
        text = update.message.text
        logger.debug(f"Получен текст от пользователя {user_id}: {text[:50]}...")
    elif update.message.caption:
        text = update.message.caption
        logger.debug(f"Получена подпись от пользователя {user_id}: {text[:50]}...")
    else:
        text = ''
        logger.debug(f"Получено сообщение без текста от пользователя {user_id}")

    # Сохраняем текст
    context.user_data['task_data']['title'] = text[:100]
    context.user_data['task_data']['description'] = text

    # Если есть фото, сохраняем как вложение
    if update.message.photo:
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        context.user_data['task_data']['attachments'].append({
            'type': 'photo',
            'file_id': photo.file_id,
            'file_path': file.file_path
        })
        logger.info(f"Пользователь {user_id} добавил фото как вложение")

    await update.message.reply_text(
        f"✅ Я сохранил сообщение как основу для задачи.\n"
        f"📝 Заголовок: {context.user_data['task_data']['title']}\n"
        f"📄 Описание: {context.user_data['task_data']['description'][:50]}..."
    )

    logger.info(f"Переход к выбору проекта для пользователя {user_id}")

    return await show_projects(update, context)


async def show_projects(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает список доступных проектов"""
    user_id = update.effective_user.id
    api_key = context.user_data.get('api_key')

    logger.info(f"Запрос списка проектов для пользователя {user_id}")

    if not api_key:
        logger.error(f"API ключ не найден для пользователя {user_id}")
        await update.message.reply_text("❌ Ошибка: API ключ не найден. Попробуйте перелогиниться через /login")
        return ConversationHandler.END

    try:
        # Пытаемся получить проекты из API
        logger.debug(f"Отправка запроса к Yougile API для получения проектов")
        response = requests.get(
            f'{YOUGILE_API_URL}/projects',
            params={'includeDeleted': 'false', 'limit': 100},
            headers=get_headers(api_key)
        )

        logger.info(f"Ответ от Yougile API: статус {response.status_code}")

        if response.status_code == 401:
            logger.error(f"Неавторизованный доступ для пользователя {user_id}")
            await update.message.reply_text(
                "❌ Ошибка авторизации в Yougile. Ваш ключ мог истечь.\n"
                "Используйте /login для повторной авторизации."
            )
            return ConversationHandler.END

        response.raise_for_status()
        data = response.json()

        projects = data.get('content', [])
        logger.info(f"Получено {len(projects)} проектов из API")

        if projects:
            # Кэшируем проекты
            db.cache_projects(user_id, projects)
        else:
            # Если проектов нет, пробуем получить из кэша
            logger.info(f"API вернул пустой список, пробуем получить проекты из кэша")
            projects = db.get_cached_projects(user_id)

        if not projects:
            logger.warning(f"Нет доступных проектов для пользователя {user_id}")
            await update.message.reply_text(
                "❌ Нет доступных проектов в Yougile.\n"
                "Убедитесь, что у вас есть доступ к проектам."
            )
            return ConversationHandler.END

        # Создаем клавиатуру с проектами
        keyboard = []
        for project in projects:
            project_title = project.get('title', 'Без названия')
            logger.debug(f"Добавление проекта в меню: {project_title} (ID: {project['id']})")
            keyboard.append([InlineKeyboardButton(
                project_title,
                callback_data=f"project_{project['id']}"
            )])

        # Добавляем кнопку поиска
        keyboard.append([InlineKeyboardButton("🔍 Поиск по доскам", callback_data="search_boards")])

        reply_markup = InlineKeyboardMarkup(keyboard)

        # Определяем, откуда пришел запрос
        if update.message:
            logger.debug(f"Отправка списка проектов через message для пользователя {user_id}")
            await update.message.reply_text(
                "📁 Выберите проект:",
                reply_markup=reply_markup
            )
        else:
            logger.debug(f"Отправка списка проектов через callback_query для пользователя {user_id}")
            await update.callback_query.edit_message_text(
                "📁 Выберите проект:",
                reply_markup=reply_markup
            )

        logger.info(f"Пользователь {user_id} переведен в состояние SELECTING_PROJECT")
        return SELECTING_PROJECT

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при получении проектов для пользователя {user_id}: {str(e)}")
        logger.error(traceback.format_exc())

        # Пробуем получить проекты из кэша
        logger.info(f"Пробуем получить проекты из кэша для пользователя {user_id}")
        projects = db.get_cached_projects(user_id)

        if projects:
            logger.info(f"Найдено {len(projects)} проектов в кэше")
            keyboard = []
            for project in projects:
                keyboard.append([InlineKeyboardButton(
                    project['title'],
                    callback_data=f"project_{project['id']}"
                )])

            reply_markup = InlineKeyboardMarkup(keyboard)

            await update.message.reply_text(
                "📁 Использую кэшированные проекты (выберите):",
                reply_markup=reply_markup
            )
            return SELECTING_PROJECT
        else:
            logger.error(f"Нет проектов в кэше для пользователя {user_id}")
            await update.message.reply_text("❌ Ошибка при получении списка проектов.")
            return ConversationHandler.END


async def project_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает выбор проекта"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    project_id = query.data.replace('project_', '')

    logger.info(f"Пользователь {user_id} выбрал проект с ID: {project_id}")

    # Получаем название проекта
    try:
        logger.debug(f"Запрос информации о проекте {project_id}")
        response = requests.get(
            f'{YOUGILE_API_URL}/projects/{project_id}',
            headers=get_headers(context.user_data.get('api_key'))
        )
        response.raise_for_status()
        project_data = response.json()
        project_name = project_data.get('title', 'Неизвестный проект')
        logger.info(f"Название проекта: {project_name}")
    except Exception as e:
        logger.error(f"Ошибка при получении названия проекта: {str(e)}")
        project_name = 'Неизвестный проект'

    context.user_data['task_data']['project_id'] = project_id
    context.user_data['task_data']['project_name'] = project_name

    logger.info(f"Переход к выбору досок для проекта {project_name}")

    return await show_boards(update, context, project_id)


async def show_boards(update: Update, context: ContextTypes.DEFAULT_TYPE, project_id: str = None) -> int:
    """Показывает список досок"""
    user_id = update.effective_user.id
    api_key = context.user_data.get('api_key')

    project_name = context.user_data['task_data'].get('project_name', 'Неизвестный проект')
    logger.info(f"Запрос списка досок для пользователя {user_id}, проект: {project_name} (ID: {project_id})")

    try:
        # Получаем доски
        params = {'limit': 100}
        if project_id:
            params['projectId'] = project_id

        logger.debug(f"Отправка запроса к Yougile API для получения досок с параметрами: {params}")
        response = requests.get(
            f'{YOUGILE_API_URL}/boards',
            params=params,
            headers=get_headers(api_key)
        )

        logger.info(f"Ответ от Yougile API для досок: статус {response.status_code}")

        if response.status_code == 401:
            logger.error(f"Неавторизованный доступ для пользователя {user_id}")
            await update.callback_query.edit_message_text(
                "❌ Ошибка авторизации в Yougile. Ваш ключ мог истечь.\n"
                "Используйте /login для повторной авторизации."
            )
            return ConversationHandler.END

        response.raise_for_status()
        data = response.json()

        boards = data.get('content', [])
        logger.info(f"Получено {len(boards)} досок из API")

        if boards:
            # Кэшируем доски
            db.cache_boards(user_id, boards)
        else:
            # Если досок нет, пробуем получить из кэша
            logger.info(f"API вернул пустой список, пробуем получить доски из кэша")
            boards = db.get_cached_boards(user_id)

        if not boards:
            logger.warning(f"Нет досок в проекте {project_name} для пользователя {user_id}")
            await update.callback_query.edit_message_text(
                f"❌ На проекте '{project_name}' нет досок."
            )
            return ConversationHandler.END

        # Создаем клавиатуру с досками
        keyboard = []
        for board in boards:
            board_title = board.get('title', 'Без названия')
            logger.debug(f"Добавление доски в меню: {board_title} (ID: {board['id']})")
            keyboard.append([InlineKeyboardButton(
                board_title,
                callback_data=f"board_{board['id']}"
            )])

        # Добавляем кнопки навигации
        keyboard.append([
            InlineKeyboardButton("◀️ Назад к проектам", callback_data="back_to_projects"),
            InlineKeyboardButton("🔍 Поиск", callback_data="search_boards")
        ])

        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.callback_query.edit_message_text(
            f"📋 Выберите доску в проекте '{project_name}':",
            reply_markup=reply_markup
        )

        logger.info(f"Пользователь {user_id} переведен в состояние SELECTING_BOARD")
        return SELECTING_BOARD

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при получении досок для пользователя {user_id}: {str(e)}")
        logger.error(traceback.format_exc())
        await update.callback_query.edit_message_text("❌ Ошибка при получении списка досок.")
        return ConversationHandler.END


async def board_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает выбор доски"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    board_id = query.data.replace('board_', '')

    logger.info(f"Пользователь {user_id} выбрал доску с ID: {board_id}")

    # Получаем название доски
    try:
        logger.debug(f"Запрос информации о доске {board_id}")
        response = requests.get(
            f'{YOUGILE_API_URL}/boards/{board_id}',
            headers=get_headers(context.user_data.get('api_key'))
        )
        response.raise_for_status()
        board_data = response.json()
        board_name = board_data.get('title', 'Неизвестная доска')
        logger.info(f"Название доски: {board_name}")
    except Exception as e:
        logger.error(f"Ошибка при получении названия доски: {str(e)}")
        board_name = 'Неизвестная доска'

    context.user_data['task_data']['board_id'] = board_id
    context.user_data['task_data']['board_name'] = board_name

    logger.info(f"Переход к выбору колонок для доски {board_name}")

    return await show_columns(update, context, board_id)


async def show_columns(update: Update, context: ContextTypes.DEFAULT_TYPE, board_id: str) -> int:
    """Показывает список колонок на выбранной доске"""
    user_id = update.effective_user.id
    api_key = context.user_data.get('api_key')
    board_name = context.user_data['task_data'].get('board_name', 'Неизвестная доска')

    logger.info(f"Запрос списка колонок для доски {board_name} (ID: {board_id})")

    try:
        response = requests.get(
            f'{YOUGILE_API_URL}/columns',
            params={'boardId': board_id, 'limit': 100},
            headers=get_headers(api_key)
        )

        logger.info(f"Ответ от Yougile API для колонок: статус {response.status_code}")

        if response.status_code == 401:
            logger.error(f"Неавторизованный доступ для пользователя {user_id}")
            await update.callback_query.edit_message_text(
                "❌ Ошибка авторизации в Yougile. Ваш ключ мог истечь.\n"
                "Используйте /login для повторной авторизации."
            )
            return ConversationHandler.END

        response.raise_for_status()
        data = response.json()

        columns = data.get('content', [])
        logger.info(f"Получено {len(columns)} колонок из API")

        if not columns:
            logger.warning(f"Нет колонок на доске {board_name}")
            await update.callback_query.edit_message_text(
                f"❌ На доске '{board_name}' нет колонок."
            )
            return ConversationHandler.END

        keyboard = []
        for column in columns:
            column_title = column.get('title', 'Без названия')
            logger.debug(f"Добавление колонки в меню: {column_title} (ID: {column['id']})")
            keyboard.append([InlineKeyboardButton(
                column_title,
                callback_data=f"column_{column['id']}"
            )])

        keyboard.append([
            InlineKeyboardButton("◀️ Назад к доскам", callback_data="back_to_boards")
        ])

        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.callback_query.edit_message_text(
            f"📊 Выберите колонку на доске '{board_name}':",
            reply_markup=reply_markup
        )

        logger.info(f"Пользователь {user_id} переведен в состояние SELECTING_COLUMN")
        return SELECTING_COLUMN

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при получении колонок для пользователя {user_id}: {str(e)}")
        logger.error(traceback.format_exc())
        await update.callback_query.edit_message_text("❌ Ошибка при получении списка колонок.")
        return ConversationHandler.END


async def column_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает выбор колонки"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    column_id = query.data.replace('column_', '')

    logger.info(f"Пользователь {user_id} выбрал колонку с ID: {column_id}")

    # Получаем название колонки
    try:
        logger.debug(f"Запрос информации о колонке {column_id}")
        response = requests.get(
            f'{YOUGILE_API_URL}/columns/{column_id}',
            headers=get_headers(context.user_data.get('api_key'))
        )
        response.raise_for_status()
        column_data = response.json()
        column_name = column_data.get('title', 'Неизвестная колонка')
        logger.info(f"Название колонки: {column_name}")
    except Exception as e:
        logger.error(f"Ошибка при получении названия колонки: {str(e)}")
        column_name = 'Неизвестная колонка'

    context.user_data['task_data']['column_id'] = column_id
    context.user_data['task_data']['column_name'] = column_name

    # Предлагаем отредактировать задачу перед созданием
    task_info = (
        f"📋 **Информация о задаче:**\n\n"
        f"📁 **Проект:** {context.user_data['task_data']['project_name']}\n"
        f"📌 **Доска:** {context.user_data['task_data']['board_name']}\n"
        f"📊 **Колонка:** {column_name}\n"
        f"📝 **Заголовок:** {context.user_data['task_data']['title'] or '(пусто)'}\n"
        f"📄 **Описание:** {context.user_data['task_data']['description'][:100] + '...' if len(context.user_data['task_data']['description']) > 100 else context.user_data['task_data']['description'] or '(пусто)'}\n"
        f"📎 **Вложения:** {len(context.user_data['task_data']['attachments'])} файлов\n\n"
        f"Выберите действие:"
    )

    keyboard = [
        [InlineKeyboardButton("✅ Создать задачу", callback_data="create_task")],
        [InlineKeyboardButton("✏️ Изменить заголовок", callback_data="edit_title")],
        [InlineKeyboardButton("📝 Изменить описание", callback_data="edit_description")],
        [InlineKeyboardButton("📎 Добавить вложение", callback_data="add_attachment")],
        [InlineKeyboardButton("🔄 Изменить проект", callback_data="change_project")],
        [InlineKeyboardButton("📋 Изменить доску", callback_data="change_board")],
        [InlineKeyboardButton("📊 Изменить колонку", callback_data="change_column")],
        [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        task_info,
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

    logger.info(f"Пользователь {user_id} переведен в состояние CONFIRMING_TASK")
    return CONFIRMING_TASK


async def search_boards_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает поиск досок"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} начал поиск досок")

    await query.edit_message_text(
        "🔍 Введите название доски для поиска\n"
        "(или часть названия):"
    )

    return SEARCHING_BOARD


async def search_boards_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Выполняет поиск досок"""
    user_id = update.effective_user.id
    search_query = update.message.text.strip()

    logger.info(f"Пользователь {user_id} ищет доски по запросу: '{search_query}'")

    # Ищем в кэше
    boards = db.search_boards(user_id, search_query)

    if not boards:
        logger.info(f"По запросу '{search_query}' ничего не найдено")
        await update.message.reply_text(
            f"❌ Досок с названием '{search_query}' не найдено.\n"
            f"Попробуйте другой запрос или /cancel"
        )
        return SEARCHING_BOARD

    keyboard = []
    for board in boards:
        # Получаем название проекта (можно добавить в кэш)
        project_name = "Неизвестный проект"
        logger.debug(f"Найдена доска: {board['title']} (ID: {board['id']})")
        keyboard.append([InlineKeyboardButton(
            f"{board['title']} ({project_name})",
            callback_data=f"board_{board['id']}"
        )])

    keyboard.append([InlineKeyboardButton("◀️ Назад к проектам", callback_data="back_to_projects")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"🔍 Найденные доски по запросу '{search_query}':",
        reply_markup=reply_markup
    )

    return SELECTING_BOARD


async def edit_title_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает редактирование заголовка"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} начал редактирование заголовка")

    await query.edit_message_text(
        "📝 Введите новый заголовок задачи:"
    )

    return EDITING_TITLE


async def edit_title_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет новый заголовок"""
    user_id = update.effective_user.id
    new_title = update.message.text

    logger.info(f"Пользователь {user_id} установил новый заголовок: {new_title[:50]}...")

    context.user_data['task_data']['title'] = new_title

    await update.message.reply_text(f"✅ Заголовок обновлен: {new_title[:50]}...")

    # Возвращаемся к подтверждению
    return await show_confirmation(update, context)


async def edit_description_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает редактирование описания"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} начал редактирование описания")

    await query.edit_message_text(
        "📄 Введите новое описание задачи:"
    )

    return EDITING_DESCRIPTION


async def edit_description_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет новое описание"""
    user_id = update.effective_user.id

    if update.message.text:
        new_description = update.message.text
        logger.info(f"Пользователь {user_id} установил новое описание (текст)")
    elif update.message.caption:
        new_description = update.message.caption
        logger.info(f"Пользователь {user_id} установил новое описание (подпись к фото)")
    else:
        new_description = ''

    context.user_data['task_data']['description'] = new_description

    await update.message.reply_text("✅ Описание обновлено.")

    # Возвращаемся к подтверждению
    return await show_confirmation(update, context)


async def add_attachment_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает добавление вложения"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} начал добавление вложения")

    await query.edit_message_text(
        "📎 Отправьте фото (jpg/png) для добавления к задаче:"
    )

    return ADDING_ATTACHMENT


async def add_attachment_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет вложение"""
    user_id = update.effective_user.id

    if update.message.photo:
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)

        context.user_data['task_data']['attachments'].append({
            'type': 'photo',
            'file_id': photo.file_id,
            'file_path': file.file_path
        })

        logger.info(
            f"Пользователь {user_id} добавил фото. Всего вложений: {len(context.user_data['task_data']['attachments'])}")

        await update.message.reply_text(
            f"✅ Фото добавлено. Всего вложений: {len(context.user_data['task_data']['attachments'])}")
    else:
        logger.warning(f"Пользователь {user_id} отправил не-файл как вложение")
        await update.message.reply_text("❌ Пожалуйста, отправьте фото в формате JPG или PNG.")
        return ADDING_ATTACHMENT

    # Возвращаемся к подтверждению
    return await show_confirmation(update, context)


async def show_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает подтверждение перед созданием задачи"""
    user_id = update.effective_user.id
    task_data = context.user_data['task_data']

    logger.info(f"Показ подтверждения для пользователя {user_id}")

    task_info = (
        f"📋 **Информация о задаче:**\n\n"
        f"📁 **Проект:** {task_data['project_name']}\n"
        f"📌 **Доска:** {task_data['board_name']}\n"
        f"📊 **Колонка:** {task_data['column_name']}\n"
        f"📝 **Заголовок:** {task_data['title'] or '(пусто)'}\n"
        f"📄 **Описание:** {task_data['description'][:100] + '...' if len(task_data['description']) > 100 else task_data['description'] or '(пусто)'}\n"
        f"📎 **Вложения:** {len(task_data['attachments'])} файлов\n\n"
        f"Выберите действие:"
    )

    keyboard = [
        [InlineKeyboardButton("✅ Создать задачу", callback_data="create_task")],
        [InlineKeyboardButton("✏️ Изменить заголовок", callback_data="edit_title")],
        [InlineKeyboardButton("📝 Изменить описание", callback_data="edit_description")],
        [InlineKeyboardButton("📎 Добавить вложение", callback_data="add_attachment")],
        [InlineKeyboardButton("🔄 Изменить проект", callback_data="change_project")],
        [InlineKeyboardButton("📋 Изменить доску", callback_data="change_board")],
        [InlineKeyboardButton("📊 Изменить колонку", callback_data="change_column")],
        [InlineKeyboardButton("❌ Отмена", callback_data="cancel")]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    # Определяем, откуда пришел запрос
    if update.message:
        await update.message.reply_text(
            task_info,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    else:
        await update.callback_query.edit_message_text(
            task_info,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )

    return CONFIRMING_TASK


async def create_task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Создает задачу в Yougile"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    task_data = context.user_data.get('task_data', {})
    api_key = context.user_data.get('api_key')

    logger.info(f"Пользователь {user_id} создает задачу")

    # Формируем данные для создания задачи
    task_payload = {
        "title": task_data.get('title', 'Новая задача'),
        "columnId": task_data.get('column_id'),
        "description": task_data.get('description', ''),
        "archived": False,
        "completed": False,
        "subtasks": [],
        "assigned": [],
        "checklists": [],
        "stickers": {}
    }

    logger.debug(f"Отправка запроса на создание задачи: {task_payload}")

    try:
        response = requests.post(
            f'{YOUGILE_API_URL}/tasks',
            headers=get_headers(api_key),
            json=task_payload
        )

        logger.info(f"Ответ от Yougile API при создании задачи: статус {response.status_code}")

        if response.status_code == 401:
            logger.error(f"Неавторизованный доступ при создании задачи для пользователя {user_id}")
            await query.edit_message_text(
                "❌ Ошибка авторизации в Yougile. Ваш ключ мог истечь.\n"
                "Используйте /login для повторной авторизации."
            )
            return CONFIRMING_TASK

        response.raise_for_status()
        result = response.json()

        task_id = result.get('id')
        logger.info(f"Задача успешно создана с ID: {task_id}")

        # Здесь можно добавить загрузку вложений, если API Yougile поддерживает

        await query.edit_message_text(
            f"✅ **Задача успешно создана!**\n\n"
            f"📁 **Проект:** {task_data.get('project_name')}\n"
            f"📌 **Доска:** {task_data.get('board_name')}\n"
            f"📊 **Колонка:** {task_data.get('column_name')}\n"
            f"📝 **Заголовок:** {task_data.get('title')}\n"
            f"🆔 **ID задачи:** {task_id}\n\n"
            f"Вы можете найти её в Yougile.",
            parse_mode='Markdown'
        )

        # Очищаем данные задачи
        context.user_data.pop('task_data', None)

        return ConversationHandler.END

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при создании задачи для пользователя {user_id}: {str(e)}")
        logger.error(traceback.format_exc())
        await query.edit_message_text(
            f"❌ **Ошибка при создании задачи:**\n{str(e)[:200]}"
        )
        return CONFIRMING_TASK


async def back_to_projects(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Возвращает к выбору проекта"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} вернулся к выбору проекта")

    return await show_projects(update, context)


async def back_to_boards(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Возвращает к выбору досок"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} вернулся к выбору досок")

    project_id = context.user_data['task_data'].get('project_id')
    return await show_boards(update, context, project_id)


async def change_project(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Меняет проект"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} меняет проект")

    return await show_projects(update, context)


async def change_board(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Меняет доску"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} меняет доску")

    project_id = context.user_data['task_data'].get('project_id')
    if project_id:
        return await show_boards(update, context, project_id)
    else:
        return await show_projects(update, context)


async def change_column(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Меняет колонку"""
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} меняет колонку")

    board_id = context.user_data['task_data'].get('board_id')
    if board_id:
        return await show_columns(update, context, board_id)
    else:
        return await show_boards(update, context)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отменяет создание задачи"""
    user_id = update.effective_user.id
    logger.info(f"Пользователь {user_id} отменил операцию")

    if update.callback_query:
        await update.callback_query.edit_message_text("❌ Создание задачи отменено.")
    else:
        await update.message.reply_text("❌ Создание задачи отменено.")

    # Очищаем данные задачи
    context.user_data.pop('task_data', None)

    return ConversationHandler.END


def main() -> None:
    """Запуск бота"""
    logger.info("=" * 50)
    logger.info("ЗАПУСК БОТА")
    logger.info("=" * 50)

    # Создаем приложение
    application = Application.builder().token(TOKEN).build()

    # Создаем обработчик диалога для авторизации
    auth_conv_handler = ConversationHandler(
        entry_points=[CommandHandler('login', login_start)],
        states={
            AUTH_ENTER_COMPANY: [MessageHandler(filters.TEXT & ~filters.COMMAND, auth_enter_company)],
            AUTH_ENTER_LOGIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, auth_enter_login)],
            AUTH_ENTER_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, auth_enter_password)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        name="auth_conversation",
        persistent=False,
        allow_reentry=True
    )

    # Создаем обработчик диалога для создания задач
    task_conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('new', new_task),
            MessageHandler(filters.FORWARDED & ~filters.COMMAND, handle_message),
            MessageHandler(filters.PHOTO & ~filters.COMMAND, handle_message),
            MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message)
        ],
        states={
            SELECTING_PROJECT: [
                CallbackQueryHandler(project_selected, pattern='^project_'),
                CallbackQueryHandler(search_boards_start, pattern='^search_boards$')
            ],

            SELECTING_BOARD: [
                CallbackQueryHandler(board_selected, pattern='^board_'),
                CallbackQueryHandler(back_to_projects, pattern='^back_to_projects$'),
                CallbackQueryHandler(search_boards_start, pattern='^search_boards$')
            ],

            SEARCHING_BOARD: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, search_boards_done)
            ],

            SELECTING_COLUMN: [
                CallbackQueryHandler(column_selected, pattern='^column_'),
                CallbackQueryHandler(back_to_boards, pattern='^back_to_boards$')
            ],

            CONFIRMING_TASK: [
                CallbackQueryHandler(create_task, pattern='^create_task$'),
                CallbackQueryHandler(edit_title_start, pattern='^edit_title$'),
                CallbackQueryHandler(edit_description_start, pattern='^edit_description$'),
                CallbackQueryHandler(add_attachment_start, pattern='^add_attachment$'),
                CallbackQueryHandler(change_project, pattern='^change_project$'),
                CallbackQueryHandler(change_board, pattern='^change_board$'),
                CallbackQueryHandler(change_column, pattern='^change_column$'),
                CallbackQueryHandler(cancel, pattern='^cancel$')
            ],

            EDITING_TITLE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, edit_title_done)
            ],

            EDITING_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, edit_description_done),
                MessageHandler(filters.PHOTO, edit_description_done)
            ],

            ADDING_ATTACHMENT: [
                MessageHandler(filters.PHOTO, add_attachment_done)
            ],
        },
        fallbacks=[
            CommandHandler('cancel', cancel),
            CommandHandler('start', start),
            CommandHandler('login', login_start)
        ],
        name="task_conversation",
        persistent=False,
        allow_reentry=True
    )

    # Добавляем обработчики в правильном порядке
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('logout', logout))
    application.add_handler(auth_conv_handler)
    application.add_handler(task_conv_handler)

    # Запускаем бота
    logger.info("🚀 Бот запущен и готов к работе")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()