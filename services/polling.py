import asyncio

from discord.ext import commands, tasks
from services.polling import poll_players

from database.db import (
    get_guild_settings,
    get_tracked_set,
    get_tracked_players,
    mark_completed_announced,
    mark_started_announced,
    save_set_state,
)

from services.announcements import send_announcement

from services.set_formatter import (
    format_set_announcement
)

from services.startgg import get_recent_sets

SET_NOT_STARTED = 1
SET_IN_PROGRESS = 2
SET_COMPLETED = 3

async def sent_to_all_guilds(
    bot,
    message,
):
    settings_rows = get_guild_settings()
    sent_anywhere = False
    
    for settings in settings_rows:
        guild_id = settings["guild_id"]
        
        try:
            was_sent = await send_announcement(
                bot=bot,
                guild_id=guild_id,
                message=message,
            )
            
            if was_sent:
                sent_anywhere = True
                
        except Exception as error:
            print(
                f"Unexpected error in sent_to_all_guilds: "
                f"{type(error).__name__}: {error}"
            )
        
    return sent_anywhere

async def process_set(
    bot,
    tracked_player,
    set_data,
):
    set_id = str(set_data["id"])
    current_state = int(set_data["state"])
    
    stored_set = get_tracked_set(set_id)
    
    if stored_set is None:
        save_set_state(
            set_id=set_id,
            state=current_state
        )
        
        stored_set = get_tracked_set(set_id)
        
    announcements_sent = 0
    
    if (
        current_state == SET_IN_PROGRESS
        and stored_set["last_state"] != SET_IN_PROGRESS
    ):
        message = format_set_announcement(
            set_date=set_data,
            tracked_player=tracked_player,
        )
        
        was_sent = await sent_to_all_guilds(
            bot=bot,
            message=message,
        )
        
        if was_sent:
            mark_started_announced(set_id)
            announcements_sent += 1

    if (
        current_state == SET_COMPLETED
        and stored_set["last_state"] != SET_COMPLETED
    ):
        message = format_set_announcement(
            set_data=set_data,
            tracked_player=tracked_player,
        )
        
        was_sent = await sent_to_all_guilds(
            bot=bot,
            message=message,
        )
        
        if was_sent:
            mark_completed_announced(set_id)
            announcements_sent += 1

    save_set_state(
        set_id=set_id,
        state=current_state
    )
    
    return announcements_sent

async def poll_players(bot):
    players = get_tracked_players()
    
    summary = {
        "players_checked": len(players),
        "announcements_sent": 0,
        "sets_checked": 0,
        "errors": 0,
    }
    
    for player in players:
        try:
            recent_sets = await asyncio.to_thread(
                get_recent_sets,
                player["player_id"],
            )
            
            for set_data in recent_sets:
                summary["sets_checked"] += 1
                
                announcements_sent = await process_set(
                    bot=bot,
                    tracked_player=player,
                    set_data=set_data,
                )
                
                summary["announcements_sent"] += announcements_sent
                
        except Exception as error:
            print(
                f"Unexpected error while polling player "
                f"{player['player_id']}: "
                f"{type(error).__name__}: {error}"
            )
            
            summary["errors"] += 1
    
    return summary
