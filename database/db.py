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
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS tracked_sets (
            set_id TEXT PRIMARY KEY,
            last_state INTEGER NOT NULL,
            started_announced INTEGER NOT NULL DEFAULT 0,
            completed_announced INTEGER NOT NULL DEFAULT 0
        )
    ''')
    
    conn.commit()
    conn.close()