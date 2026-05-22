import os
import asyncpg
import asyncio
import json
import csv
from io import StringIO
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.contrib.middlewares.logging import LoggingMiddleware
from aiogram.utils import executor

# ========== КОНФИГУРАЦИЯ (ЭТО ВЫ МЕНЯЕТЕ) ==========
BOT_TOKEN = "8276379189:AAGezHlGTNBS4gep29_7XiqQz3aNa7FqEnQ"  # 1. Вставьте токен сюда
SUPABASE_DB_URL = "postgresql://postgres:пароль@db.ваш_проект.supabase.co:5432/postgres"  # 2. Вставьте URL из Supabase
# ====================================================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot)
dp.middleware.setup(LoggingMiddleware())

# ========== РАБОТА С БАЗОЙ ДАННЫХ ==========
async def init_db():
    conn = await asyncpg.connect(SUPABASE_DB_URL)
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id SERIAL PRIMARY KEY,
            user_id BIGINT,
            text TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        )
    ''')
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS clients (
            id SERIAL PRIMARY KEY,
            user_id BIGINT,
            name TEXT,
            phone TEXT,
            wish TEXT,
            status TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        )
    ''')
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS objects (
            id SERIAL PRIMARY KEY,
            user_id BIGINT,
            address TEXT,
            price TEXT,
            area TEXT,
            floor TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        )
    ''')
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS documents (
            id SERIAL PRIMARY KEY,
            user_id BIGINT,
            title TEXT,
            file_id TEXT,
            link TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        )
    ''')
    await conn.execute('''
        CREATE TABLE IF NOT EXISTS reminders (
            id SERIAL PRIMARY KEY,
            user_id BIGINT,
            text TEXT,
            remind_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT NOW()
        )
    ''')
    await conn.close()
    print("✅ База данных готова")

# ========== ГЛАВНОЕ МЕНЮ ==========
def main_menu():
    keyboard = InlineKeyboardMarkup(row_width=2)
    buttons = [
        InlineKeyboardButton("📋 Заметки", callback_data="notes"),
        InlineKeyboardButton("👥 Клиенты", callback_data="clients"),
        InlineKeyboardButton("🏢 Объекты", callback_data="objects"),
        InlineKeyboardButton("📄 Документы", callback_data="docs"),
        InlineKeyboardButton("💰 Ипотека", callback_data="mortgage"),
        InlineKeyboardButton("✅ Чек-листы", callback_data="checklists"),
        InlineKeyboardButton("🔔 Напоминания", callback_data="reminders"),
        InlineKeyboardButton("📊 Статистика", callback_data="stats"),
        InlineKeyboardButton("💾 Экспорт данных", callback_data="export")
    ]
    keyboard.add(*buttons)
    return keyboard

# ========== ОБРАБОТЧИКИ КОМАНД ==========
@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    await message.answer("🏠 *Добро пожаловать в Ассистента Агента!*\n\nВыберите действие:", reply_markup=main_menu(), parse_mode="Markdown")

@dp.message_handler(commands=['export'])
async def export_data(message: types.Message):
    conn = await asyncpg.connect(SUPABASE_DB_URL)
    user_id = message.from_user.id
    
    # Собираем все данные
    notes = await conn.fetch("SELECT text, created_at FROM notes WHERE user_id=$1", user_id)
    clients = await conn.fetch("SELECT name, phone, wish, status, created_at FROM clients WHERE user_id=$1", user_id)
    objects = await conn.fetch("SELECT address, price, area, floor, created_at FROM objects WHERE user_id=$1", user_id)
    docs = await conn.fetch("SELECT title, created_at FROM documents WHERE user_id=$1", user_id)
    
    await conn.close()
    
    # Формируем CSV
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["=== ЗАМЕТКИ ==="])
    writer.writerow(["Текст", "Дата"])
    for row in notes:
        writer.writerow([row['text'], row['created_at']])
    
    writer.writerow([])
    writer.writerow(["=== КЛИЕНТЫ ==="])
    writer.writerow(["Имя", "Телефон", "Пожелание", "Статус", "Дата"])
    for row in clients:
        writer.writerow([row['name'], row['phone'], row['wish'], row['status'], row['created_at']])
    
    writer.writerow([])
    writer.writerow(["=== ОБЪЕКТЫ ==="])
    writer.writerow(["Адрес", "Цена", "Площадь", "Этаж", "Дата"])
    for row in objects:
        writer.writerow([row['address'], row['price'], row['area'], row['floor'], row['created_at']])
    
    writer.writerow([])
    writer.writerow(["=== ДОКУМЕНТЫ ==="])
    writer.writerow(["Название", "Дата"])
    for row in docs:
        writer.writerow([row['title'], row['created_at']])
    
    # Отправляем файл
    output.seek(0)
    await message.answer_document(types.InputFile(StringIO(output.getvalue()), filename="export.csv"))
    await message.answer("✅ Данные выгружены в CSV")

# ========== КАЛЬКУЛЯТОР ИПОТЕКИ ==========
@dp.callback_query_handler(lambda c: c.data == "mortgage")
async def mortgage_calculator(callback: types.CallbackQuery):
    await callback.message.edit_text("💰 *Ипотечный калькулятор*\n\nОтправьте сумму, ставку и срок в формате:\n`5000000 20 10`\n(сумма, процент, лет)", parse_mode="Markdown")
    await callback.answer()

@dp.message_handler(lambda message: len(message.text.split()) == 3 and message.text.replace(" ", "").isdigit())
async def calculate_mortgage(message: types.Message):
    try:
        amount, rate, years = map(float, message.text.split())
        months = years * 12
        month_rate = rate / 100 / 12
        payment = amount * (month_rate * (1 + month_rate)**months) / ((1 + month_rate)**months - 1)
        await message.answer(f"🏠 *Ежемесячный платёж:* {payment:,.2f} ₽\n*Сумма:* {amount:,.0f} ₽\n*Ставка:* {rate}%\n*Срок:* {int(years)} лет", parse_mode="Markdown")
    except:
        await message.answer("❌ Ошибка. Отправьте три числа через пробел: сумму, процент, лет")

# ========== ЗАМЕТКИ (ПРИМЕР) ==========
@dp.callback_query_handler(lambda c: c.data == "notes")
async def notes_menu(callback: types.CallbackQuery):
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("➕ Добавить заметку", callback_data="add_note"))
    keyboard.add(InlineKeyboardButton("📋 Мои заметки", callback_data="list_notes"))
    keyboard.add(InlineKeyboardButton("🔙 Назад", callback_data="back"))
    await callback.message.edit_text("📋 *Заметки*", reply_markup=keyboard, parse_mode="Markdown")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "add_note")
async def add_note(callback: types.CallbackQuery):
    await callback.message.edit_text("✏️ Отправьте текст заметки")
    await callback.answer()

@dp.message_handler(lambda message: True)
async def save_note(message: types.Message):
    if message.text.startswith('/'):
        return
    conn = await asyncpg.connect(SUPABASE_DB_URL)
    await conn.execute("INSERT INTO notes (user_id, text) VALUES ($1, $2)", message.from_user.id, message.text)
    await conn.close()
    await message.answer("✅ Заметка сохранена!")

@dp.callback_query_handler(lambda c: c.data == "list_notes")
async def list_notes(callback: types.CallbackQuery):
    conn = await asyncpg.connect(SUPABASE_DB_URL)
    notes = await conn.fetch("SELECT id, text, created_at FROM notes WHERE user_id=$1 ORDER BY created_at DESC LIMIT 10", callback.from_user.id)
    await conn.close()
    if not notes:
        await callback.message.edit_text("📭 У вас пока нет заметок")
        return
    text = "📋 *Ваши заметки:*\n\n"
    for note in notes:
        text += f"📌 {note['text']}\n🕐 {note['created_at'].strftime('%d.%m.%Y %H:%M')}\n➖➖➖➖\n"
    keyboard = InlineKeyboardMarkup()
    keyboard.add(InlineKeyboardButton("🔙 Назад", callback_data="notes"))
    await callback.message.edit_text(text[:4000], reply_markup=keyboard, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data == "back")
async def back_to_menu(callback: types.CallbackQuery):
    await callback.message.edit_text("🏠 *Главное меню*", reply_markup=main_menu(), parse_mode="Markdown")
    await callback.answer()

# ========== ЗАПУСК БОТА ==========
async def on_startup(dp):
    await init_db()
    print("🤖 Бот запущен и готов к работе")

if __name__ == "__main__":
    executor.start_polling(dp, on_startup=on_startup, skip_updates=True)