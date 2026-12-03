import sqlite3
from pathlib import Path
from contextlib import closing

DB_PATH = Path(__file__).resolve().parent.parent / "database.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

def init_db():
    with closing(get_connection()) as conn:
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS tracked_players (
                player_id TEXT PRIMARY KEY,
                gamer_tag TEXT NOT NULL,
                profile_slug TEXT NOT NULL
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
        
    print(f"Database initialized at {DB_PATH}")

# Functions that manage the DB 
def add_player(player_id, gamer_tag, profile_slug):
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO tracked_players (player_id, gamer_tag, profile_slug)
            VALUES (?, ?, ?)
            ON CONFLICT(player_id) DO UPDATE SET
                gamer_tag = excluded.gamer_tag,
                profile_slug = excluded.profile_slug
        """, (str(player_id), gamer_tag, profile_slug))
        
        conn.commit()


def get_tracked_players():
    with closing(get_connection()) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT player_id, gamer_tag, profile_slug
            FROM tracked_players
            ORDER BY gamer_tag
        """)

        return [dict(row) for row in cursor.fetchall()]

def is_player_tracked(player_id):
    """
    Checks if a player is already tracked in the database.
    Returns True if the player is tracked, False otherwise.
    """
    
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 1
            FROM tracked_players
            WHERE player_id = ?
        """, (str(player_id),))

        return cursor.fetchone() is not None

def remove_player(player_id):
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            DELETE FROM tracked_players
            WHERE player_id = ?
        """, (str(player_id),))
        
        conn.commit()

        return cursor.rowcount > 0
    
# Functions that manage tracked sets


def get_tracked_set(set_id):
    """
    Retrieves a track set using it's set_id from the database.
    Returns a dictionary with the set's information, or None if the set is not found.
    The set's information includes:
        set_id: The unique identifier of the set
        last_state: The last known state of the set (1=not started, 2=in progress, 3=completed)
        started_announced: An integer indicating whether the start of the set has been announced (0=not announced, 1=announced)
        completed_announced: An integer indicating whether the completion of the set has been announced (0=not announced, 1=announced)
    """
    
    with closing(get_connection()) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                set_id,
                last_state,
                started_announced,
                completed_announced
            FROM tracked_sets
            WHERE set_id = ?
        """, (str(set_id),))

        row = cursor.fetchone()

        return dict(row) if row else None


def save_set_state(set_id, state):
    """
    Saves the state of a tracked set in the database. If the set does not exist, it will be created.
    The state parameter should be an integer representing the state of the set:
        1 = not started
        2 = in progress
        3 = completed
        
    This state data is retrived from the startgg API
    """
    
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO tracked_sets (set_id, last_state)
            VALUES (?, ?)
            ON CONFLICT(set_id) DO UPDATE SET
                last_state = excluded.last_state
        """, (str(set_id), state))
        
        conn.commit()


def mark_started_announced(set_id):
    """
    Marks a tracked set as having its start announced in the database.
    This is used to prevent duplicate announcements for the same set.
    
    0 = not announced
    1 = announced
    """
    
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE tracked_sets
            SET started_announced = 1
            WHERE set_id = ?
        """, (str(set_id),))
        
        conn.commit()


def mark_completed_announced(set_id):
    """
        Marks a tracked set as having its completion announced in the database.
        This is used to prevent duplicate announcements for the same set.
        
        0 = not completed announced
        1 = completed announced
        """
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE tracked_sets
            SET completed_announced = 1
            WHERE set_id = ?
        """, (str(set_id),))
        
        conn.commit()
        
def baseline_set(set_id, state):
    completed_announced = 1 if state == 3 else 0

    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO tracked_sets (
                set_id,
                last_state,
                started_announced,
                completed_announced
            )
            VALUES (?, ?, 0, ?)
            ON CONFLICT(set_id) DO NOTHING
        """, (
            str(set_id),
            state,
            completed_announced
        ))
        
        conn.commit()
        

    
if __name__ == "__main__":
    init_db()
    
    add_player("cb314594bd21ec5a4591cdfc0e92c8bd", "Woozy", "473b2fb8")
    
    players = get_tracked_players()
    print(players)
    
    save_set_state("110528576", 2)
    print(get_tracked_set("110528576"))
    
    mark_started_announced("110528576")
    print(get_tracked_set("110528576"))

    mark_completed_announced("110528576")
    print(get_tracked_set("110528576"))