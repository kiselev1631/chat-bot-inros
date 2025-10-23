import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'database.db')

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Таблица пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('engineer', 'manager')),
            is_active INTEGER DEFAULT 1
        )
    ''')

    # Таблица отчетов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            measurements INTEGER NOT NULL,
            contracts INTEGER NOT NULL,
            revenue INTEGER NOT NULL,
            no_discount INTEGER NOT NULL,
            with_discount INTEGER NOT NULL,
            dealer_price INTEGER NOT NULL,
            director_price INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    ''')

    # Вставка начальных данных пользователей
    users_data = [
        (7079152358, 'Светлана реаниматолог', 'engineer'),
        (323563331, 'Максим инженер', 'engineer'),
        (5738463296, 'Влад инженер', 'engineer'),
        (7523294222, 'Антон инженер', 'engineer'),
        (7097909016, 'Евгений Иванович инженер', 'engineer'),
        (6261322725, 'Юлия Директор', 'manager'),
        (486898958, 'Сергей', 'manager')
    ]

    cursor.executemany('INSERT OR IGNORE INTO users (user_id, name, role) VALUES (?, ?, ?)', users_data)

    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT name, role FROM users WHERE user_id = ? AND is_active = 1', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result

def save_report(user_id, date, data):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO reports (user_id, date, measurements, contracts, revenue, no_discount, with_discount, dealer_price, director_price)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, date, *data))
    conn.commit()
    conn.close()

def get_today_reports(date):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT u.name, r.measurements, r.contracts, r.revenue, r.no_discount, r.with_discount, r.dealer_price, r.director_price
        FROM reports r
        JOIN users u ON r.user_id = u.user_id
        WHERE r.date = ? AND u.role = 'engineer'
    ''', (date,))
    results = cursor.fetchall()
    conn.close()
    return results

def get_engineers():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, name FROM users WHERE role = \'engineer\' AND is_active = 1')
    results = cursor.fetchall()
    conn.close()
    return results

def get_managers():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM users WHERE role = \'manager\' AND is_active = 1')
    results = cursor.fetchall()
    conn.close()
    return [row[0] for row in results]