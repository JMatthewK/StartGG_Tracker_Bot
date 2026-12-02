import sqlite3

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS tracked_players (
            player_id TEXT PRIMARY KEY,
            gamer_tag TEXT NOT NULL
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS announced_sets (
            set_id TEXT PRIMARY KEY
        )
    ''')
    
    conn.commit()
    conn.close()