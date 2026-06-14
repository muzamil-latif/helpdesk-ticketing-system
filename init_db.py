import sqlite3

conn = sqlite3.connect('tickets.db')

cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL
)
''')

conn.commit()
conn.close()

print("Database initialized successfully!")