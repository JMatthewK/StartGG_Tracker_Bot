import sqlite3
import os
from pathlib import Path
from contextlib import closing
from dotenv import load_dotenv

# Collection of helper functions that communicate with the database.

load_dotenv()

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "database.db"

DB_PATH = Path(
    os.getenv("DATABASE_PATH", str(DEFAULT_DB_PATH))
)

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

print(f"[DATABASE] Path: {DB_PATH.resolve()}")
print(f"[DATABASE] Exists: {DB_PATH.exists()}")

def get_connection():
    """Connects to the database file for the bot to use 

    Returns:
        sqlite3.Connection: An open connection the the database from DB_PATH
    """
    return sqlite3.connect(DB_PATH)

def init_db():
    with closing(get_connection()) as conn:
        c = conn.cursor()
        
        # Create the db table for tracked players
        c.execute("""
            CREATE TABLE IF NOT EXISTS tracked_players (
                guild_id TEXT NOT NULL,
                player_id TEXT NOT NULL,
                gamer_tag TEXT NOT NULL,
                profile_slug TEXT NOT NULL,

                PRIMARY KEY (guild_id, player_id)
            )
        """)
        
        # Create the db table for tracked sets from users added
        c.execute('''
            CREATE TABLE IF NOT EXISTS tracked_sets (
                guild_id TEXT NOT NULL,
                set_id TEXT NOT NULL,
                last_state INTEGER NOT NULL,
                started_announced INTEGER NOT NULL DEFAULT 0,
                completed_announced INTEGER NOT NULL DEFAULT 0,

                PRIMARY KEY (guild_id, set_id)
            )
        ''')
        
        # Create the db table for which channel to send announcements to and which role to ping
        c.execute("""
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id TEXT PRIMARY KEY,
                announcement_channel_id TEXT NOT NULL,
                ping_role_id TEXT
            )
        """)
        
        conn.commit()
        
    print(f"Database initialized at {DB_PATH}")

# Functions that manage the DB 
def add_player(player_id, gamer_tag, profile_slug, guild_id):
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO tracked_players (
                player_id,
                gamer_tag,
                profile_slug,
                guild_id
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, player_id) DO NOTHING
        """, (
            str(player_id),
            gamer_tag,
            profile_slug,
            str(guild_id)
        ))

        was_added = cursor.rowcount > 0

        conn.commit()

        return was_added



def get_tracked_players(guild_id):
    with closing(get_connection()) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT player_id, gamer_tag, profile_slug
            FROM tracked_players
            WHERE guild_id = ?
            ORDER BY gamer_tag
        """, (str(guild_id),))

        return [dict(row) for row in cursor.fetchall()]

def is_player_tracked(guild_id, player_id):
    """
    Checks if a player is already tracked in the database.
    Returns True if the player is tracked, False otherwise.
    """
    
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 1
            FROM tracked_players
            WHERE guild_id = ?
            AND player_id = ?
        """, (str(guild_id), str(player_id),))

        return cursor.fetchone() is not None

def remove_player(guild_id, player_id):
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            DELETE FROM tracked_players
            WHERE guild_id = ?
            AND player_id = ?
        """, (str(guild_id), str(player_id),))
        
        conn.commit()

        return cursor.rowcount > 0
    
# Functions that manage tracked sets


def get_tracked_set(guild_id, set_id):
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
            SELECT *
            FROM tracked_sets
            WHERE guild_id = ?
            AND set_id = ?
        """, (str(guild_id), str(set_id),))

        row = cursor.fetchone()

        return dict(row) if row else None


def save_set_state(guild_id, set_id, state):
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
            INSERT INTO tracked_sets (guild_id, set_id, last_state)
            VALUES (?, ?, ?)
            ON CONFLICT(guild_id, set_id) DO UPDATE SET
                last_state = excluded.last_state
        """, (str(guild_id), str(set_id), int(state)))
        
        conn.commit()


def mark_started_announced(guild_id, set_id):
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
            WHERE guild_id =?
            AND set_id = ?
        """, (str(guild_id), str(set_id),))
        
        conn.commit()


def mark_completed_announced(guild_id, set_id):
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
            WHERE guild_id = ?
            AND set_id = ?
        """, (str(guild_id), str(set_id),))
        
        conn.commit()

def baseline_set(guild_id, set_id, state):
    state = int(state)

    started_announced = 1 if state >= 2 else 0
    completed_announced = 1 if state == 3 else 0

    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO tracked_sets (
                guild_id,
                set_id,
                last_state,
                started_announced,
                completed_announced
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, set_id) DO NOTHING
        """, (
            str(guild_id),
            str(set_id),
            state,
            started_announced,
            completed_announced
        ))

        conn.commit()
    
# Function to set the announcement channel for a guild, saved to the db
def set_announcement_channel(guild_id, channel_id):
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO guild_settings (
                guild_id,
                announcement_channel_id
            )
            VALUES (?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                announcement_channel_id =
                    excluded.announcement_channel_id
        """, (
            str(guild_id),
            str(channel_id)
        ))

        conn.commit()

# Function to set the role that gets pinged for announcements in a guild, saved to the db
def set_ping_role(guild_id, role_id):
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE guild_settings
            SET ping_role_id = ?
            WHERE guild_id = ?
        """, (
            str(role_id),
            str(guild_id)
        ))

        conn.commit()

        return cursor.rowcount > 0

# Function to clear the ping role for a guild, saved to the db
def clear_ping_role(guild_id):
    with closing(get_connection()) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE guild_settings
            SET ping_role_id = NULL
            WHERE guild_id = ?
        """, (str(guild_id),))

        conn.commit()

        return cursor.rowcount > 0

# Retrieves current guild settings from the database, including the announcement channel and ping role
def get_guild_settings(guild_id):
    with closing(get_connection()) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                guild_id,
                announcement_channel_id,
                ping_role_id
            FROM guild_settings
            WHERE guild_id = ?
        """, (str(guild_id),))

        row = cursor.fetchone()

        return dict(row) if row else None
    
    
def get_all_guild_settings():
    """
    Retrieve announcement settings for every configured Discord guild.
    Allows for polling to be done in the future for every discord guild this bot is in.

    Returns:
        list[dict]:
            A list of dictionaries. Each dictionary contains:
            - guild_id
            - announcement_channel_id
            - ping_role_id
    """

    with closing(get_connection()) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                guild_id,
                announcement_channel_id,
                ping_role_id
            FROM guild_settings
            ORDER BY guild_id
        """)

        rows = cursor.fetchall()

        return [dict(row) for row in rows]

    
if __name__ == "__main__":
    init_db()