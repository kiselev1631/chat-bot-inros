import os
import logging
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ConversationHandler, MessageHandler, filters, ContextTypes
from database import init_db, get_user, save_report, get_today_reports, get_engineers, get_managers
import schedule
import time
import threading

# Настройка логирования
logging.basicConfig(filename='../logs/bot.log', level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Состояния для conversation
MEASUREMENTS, CONTRACTS, REVENUE, NO_DISCOUNT, WITH_DISCOUNT, DEALER_PRICE, DIRECTOR_PRICE, CONFIRM = range(8)

# Глобальные переменные для эскалации
reminders_sent = {}  # user_id: timestamp последнего напоминания
escalation_active = {}  # user_id: True если эскалация активна

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    user = get_user(user_id)
    if user:
        name, role = user
        await update.message.reply_text(f'Привет, {name}! Вы зарегистрированы как {role}.')
        if role == 'engineer':
            await send_reminder(update.effective_chat.id, context)
    else:
        await update.message.reply_text('Доступ запрещен. Ваш ID не в белом списке.')

async def fill_stats_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if get_user(user_id) and get_user(user_id)[1] == 'engineer':
        await query.edit_message_text('Сколько у тебя сегодня было замеров?')
        return MEASUREMENTS
    else:
        await query.edit_message_text('Доступ запрещен.')
        return ConversationHandler.END

async def measurements(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['measurements'] = int(update.message.text)
        await update.message.reply_text('Сколько заключено договоров?')
        return CONTRACTS
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите число.')
        return MEASUREMENTS

async def contracts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['contracts'] = int(update.message.text)
        await update.message.reply_text('Какая выручка? (в рублях, например 15000)')
        return REVENUE
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите число.')
        return CONTRACTS

async def revenue(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['revenue'] = int(update.message.text)
        await update.message.reply_text('Сколько договоров без скидки?')
        return NO_DISCOUNT
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите число.')
        return REVENUE

async def no_discount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['no_discount'] = int(update.message.text)
        await update.message.reply_text('Сколько договоров со скидкой?')
        return WITH_DISCOUNT
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите число.')
        return NO_DISCOUNT

async def with_discount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['with_discount'] = int(update.message.text)
        await update.message.reply_text('Сколько договоров по дилерской цене?')
        return DEALER_PRICE
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите число.')
        return WITH_DISCOUNT

async def dealer_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['dealer_price'] = int(update.message.text)
        await update.message.reply_text('Сколько договоров по директорской цене?')
        return DIRECTOR_PRICE
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите число.')
        return DEALER_PRICE

async def director_price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        context.user_data['director_price'] = int(update.message.text)
        summary = f"""
Замеры: {context.user_data['measurements']}
Договоры: {context.user_data['contracts']}
Выручка: {context.user_data['revenue']} руб.
Без скидки: {context.user_data['no_discount']}
Со скидкой: {context.user_data['with_discount']}
Дилерская: {context.user_data['dealer_price']}
Директорская: {context.user_data['director_price']}
Все верно? (Да/Нет)
        """
        keyboard = [[InlineKeyboardButton("Да", callback_data='confirm_yes'), InlineKeyboardButton("Нет", callback_data='confirm_no')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(summary, reply_markup=reply_markup)
        return CONFIRM
    except ValueError:
        await update.message.reply_text('Пожалуйста, введите число.')
        return DIRECTOR_PRICE

async def confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if query.data == 'confirm_yes':
        data = (
            context.user_data['measurements'],
            context.user_data['contracts'],
            context.user_data['revenue'],
            context.user_data['no_discount'],
            context.user_data['with_discount'],
            context.user_data['dealer_price'],
            context.user_data['director_price']
        )
        date = datetime.now().strftime('%Y-%m-%d')
        save_report(user_id, date, data)
        await query.edit_message_text('Спасибо! Статистика сохранена.')
        # Остановить эскалацию
        if user_id in escalation_active:
            escalation_active[user_id] = False
        logging.info(f'Статистика сохранена для {user_id}')
    else:
        await query.edit_message_text('Начнем заново. Сколько у тебя сегодня было замеров?')
        return MEASUREMENTS
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text('Заполнение отменено.')
    return ConversationHandler.END

async def send_reminder(chat_id, context):
    keyboard = [[InlineKeyboardButton("Заполнить статистику", callback_data='fill_stats')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await context.bot.send_message(chat_id=chat_id, text="Добрый вечер! Пожалуйста, заполните вашу статистику за сегодня.", reply_markup=reply_markup)

def send_daily_reminders(application):
    engineers = get_engineers()
    for user_id, name in engineers:
        reminders_sent[user_id] = datetime.now()
        escalation_active[user_id] = True
        # Отправить начальное напоминание
        threading.Thread(target=send_reminder_thread, args=(application, user_id)).start()

async def send_reminder_to_user(application, user_id):
    try:
        keyboard = [[InlineKeyboardButton("Заполнить статистику", callback_data='fill_stats')]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await application.bot.send_message(chat_id=user_id, text="Добрый вечер! Пожалуйста, заполните вашу статистику за сегодня.", reply_markup=reply_markup)
    except Exception as e:
        logging.error(f'Ошибка отправки напоминания {user_id}: {e}')

def send_daily_reminders(application):
    engineers = get_engineers()
    for user_id, name in engineers:
        reminders_sent[user_id] = datetime.now()
        escalation_active[user_id] = True
        # Отправить начальное напоминание
        import asyncio
        asyncio.run(send_reminder_to_user(application, user_id))

def escalation_reminders(application):
    while True:
        time.sleep(300)  # Каждые 5 мин
        now = datetime.now()
        for user_id in list(escalation_active.keys()):
            if escalation_active[user_id]:
                last_reminder = reminders_sent.get(user_id)
                if last_reminder and (now - last_reminder) >= timedelta(minutes=15):
                    # Отправить повторное напоминание
                    import asyncio
                    asyncio.run(send_escalation_to_user(application, user_id))

async def send_escalation_to_user(application, user_id):
    try:
        user = get_user(user_id)
        if user:
            name = user[0]
            await application.bot.send_message(chat_id=user_id, text=f"{name}, напоминаем о необходимости заполнить статистику!")
            reminders_sent[user_id] = datetime.now()
    except Exception as e:
        logging.error(f'Ошибка эскалации {user_id}: {e}')

def generate_report():
    date = datetime.now().strftime('%Y-%m-%d')
    reports = get_today_reports(date)
    if not reports:
        return "Статистика не предоставлена ни одним инженером."

    total_measurements = sum(r[1] for r in reports)
    total_contracts = sum(r[2] for r in reports)
    total_revenue = sum(r[3] for r in reports)
    total_no_discount = sum(r[4] for r in reports)
    total_with_discount = sum(r[5] for r in reports)
    total_dealer = sum(r[6] for r in reports)
    total_director = sum(r[7] for r in reports)

    report = f"*ОТЧЕТ ПО СТАТИСТИКЕ ЗА {date}*\n\n*Индивидуальные показатели:*\n"
    for name, meas, cont, rev, no_d, w_d, deal, dir_p in reports:
        report += f"• *{name}:* Замеры: {meas}, Договоры: {cont}, Выручка: {rev} руб.\n  (Без скидки: {no_d}, Со скидкой: {w_d}, Дилерская: {deal}, Директорская: {dir_p})\n"
    
    report += f"\n---\n*ИТОГО за день:*\n• Общее количество замеров: {total_measurements}\n• Общее количество договоров: {total_contracts}\n• Общая выручка: {total_revenue} руб.\n• Договоров без скидки: {total_no_discount}\n• Договоров со скидкой: {total_with_discount}\n• Договоров по дилерской цене: {total_dealer}\n• Договоров по директорской цене: {total_director}"
    return report

async def send_report_to_managers(application):
    managers = get_managers()
    report = generate_report()
    for manager_id in managers:
        try:
            await application.bot.send_message(chat_id=manager_id, text=report, parse_mode='Markdown')
            logging.info(f'Отчет отправлен менеджеру {manager_id}')
        except Exception as e:
            logging.error(f'Ошибка отправки отчета {manager_id}: {e}')

def schedule_tasks(application):
    # Ежедневные напоминания в 20:00 пн-сб
    schedule.every().monday.at("20:00").do(lambda: send_daily_reminders(application))
    schedule.every().tuesday.at("20:00").do(lambda: send_daily_reminders(application))
    schedule.every().wednesday.at("20:00").do(lambda: send_daily_reminders(application))
    schedule.every().thursday.at("20:00").do(lambda: send_daily_reminders(application))
    schedule.every().friday.at("20:00").do(lambda: send_daily_reminders(application))
    schedule.every().saturday.at("20:00").do(lambda: send_daily_reminders(application))
    
    # Отчеты: проверка после 20:00, если все сдали, или в 22:00
    schedule.every().day.at("20:00").do(lambda: check_and_send_report(application))
    schedule.every().day.at("22:00").do(lambda: send_report_to_managers(application))

def check_and_send_report(application):
    date = datetime.now().strftime('%Y-%m-%d')
    reports = get_today_reports(date)
    engineers = get_engineers()
    if len(reports) == len(engineers):  # Все сдали
        import asyncio
        asyncio.run(send_report_to_managers(application))

def main():
    init_db()
    TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
    if not TOKEN:
        logging.error('TELEGRAM_BOT_TOKEN не установлен')
        return

    application = Application.builder().token(TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(fill_stats_callback, pattern='^fill_stats$')],
        states={
            MEASUREMENTS: [MessageHandler(filters.TEXT & ~filters.COMMAND, measurements)],
            CONTRACTS: [MessageHandler(filters.TEXT & ~filters.COMMAND, contracts)],
            REVENUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, revenue)],
            NO_DISCOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, no_discount)],
            WITH_DISCOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, with_discount)],
            DEALER_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, dealer_price)],
            DIRECTOR_PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, director_price)],
            CONFIRM: [CallbackQueryHandler(confirm, pattern='^(confirm_yes|confirm_no)$')],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    application.add_handler(CommandHandler('start', start))
    application.add_handler(conv_handler)

    # Запуск планировщика в отдельном потоке
    def run_scheduler():
        while True:
            schedule.run_pending()
            time.sleep(1)
    threading.Thread(target=run_scheduler, daemon=True).start()
    schedule_tasks(application)

    # Запуск эскалации в отдельном потоке
    threading.Thread(target=escalation_reminders, args=(application,), daemon=True).start()

    application.run_polling()

if __name__ == '__main__':
    main()