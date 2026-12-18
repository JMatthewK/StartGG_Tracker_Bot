import asyncio

from database.db import (
    get_all_guild_settings,
    get_tracked_set,
    get_tracked_players,
    mark_completed_announced,
    mark_started_announced,
    save_set_state,
)

from services.announcements import send_announcement
from services.set_formatter import format_set_announcement
from services.startgg import get_recent_sets


# start.gg set states
SET_NOT_STARTED = 1
SET_IN_PROGRESS = 2
SET_COMPLETED = 3


async def process_set(
    bot,
    guild_id,
    tracked_player,
    set_data,
):
    """
    Process one set for a specific Discord server.

    Determines whether a start or completion announcement
    needs to be sent.

    Args:
        bot:
            The Discord bot instance.

        guild_id (int):
            The Discord server ID.

        tracked_player (dict):
            The tracked player's database information.

        set_data (dict):
            Set information returned by the start.gg API.

    Returns:
        int:
            Number of announcements successfully sent.
    """

    # Extract the set ID and its current state.
    set_id = str(set_data["id"])
    current_state = int(set_data["state"])

    # Check whether this guild has seen the set before.
    stored_set = get_tracked_set(
        guild_id,
        set_id,
    )

    # If the set has never been seen, create its database record.
    if stored_set is None:
        save_set_state(
            guild_id=guild_id,
            set_id=set_id,
            state=current_state,
        )

        stored_set = get_tracked_set(
            guild_id,
            set_id,
        )

    if stored_set is None:
        raise RuntimeError(
            f"Could not save set {set_id} "
            f"for guild {guild_id}."
        )

    announcements_sent = 0

    # Check whether a set has started.
    if (
        current_state == SET_IN_PROGRESS
        and stored_set["started_announced"] == 0
    ):
        message = format_set_announcement(
            set_data=set_data,
            tracked_player=tracked_player,
        )

        was_sent = await send_announcement(
            bot=bot,
            guild_id=guild_id,
            message=message,
        )

        if was_sent:
            mark_started_announced(
                guild_id,
                set_id,
            )

            announcements_sent += 1

    # Check whether a set has finished.
    if (
        current_state == SET_COMPLETED
        and stored_set["completed_announced"] == 0
    ):
        message = format_set_announcement(
            set_data=set_data,
            tracked_player=tracked_player,
        )

        was_sent = await send_announcement(
            bot=bot,
            guild_id=guild_id,
            message=message,
        )

        if was_sent:
            mark_completed_announced(
                guild_id,
                set_id,
            )

            announcements_sent += 1

    # Save the most recent state, even if no announcement was sent.
    save_set_state(
        guild_id=guild_id,
        set_id=set_id,
        state=current_state,
    )

    return announcements_sent


async def poll_players(bot):
    """
    Run one polling cycle for all configured Discord servers.

    For each server:
        1. Retrieve tracked players.
        2. Fetch recent sets for each player.
        3. Process each set.
        4. Send announcements when appropriate.

    Args:
        bot:
            The Discord bot instance.

    Returns:
        dict:
            A summary containing:
            - guilds_checked
            - players_checked
            - sets_checked
            - announcements_sent
            - errors
    """

    # Retrieve all servers that configured an announcement channel.
    guilds = get_all_guild_settings()

    summary = {
        "guilds_checked": len(guilds),
        "players_checked": 0,
        "sets_checked": 0,
        "announcements_sent": 0,
        "errors": 0,
    }

    # Process each Discord server independently.
    for guild in guilds:
        guild_id = int(guild["guild_id"])

        # Retrieve only players tracked by this server.
        players = get_tracked_players(guild_id)

        summary["players_checked"] += len(players)

        # Check each tracked player.
        for player in players:

            try:
                # Fetch recent sets from start.gg.
                # Run synchronous HTTP requests in a worker thread.
                recent_sets = await asyncio.to_thread(
                    get_recent_sets,
                    player["player_id"],
                )
                
                print(f"\nChecking player: {player['gamer_tag']}")
                print(f"Sets returned: {len(recent_sets)}")

                for s in recent_sets:
                    print(
                        f"Set ID: {s['id']} | "
                        f"State: {s['state']}"
                    )

            except Exception as error:
                summary["errors"] += 1

                print(
                    f"Error retrieving sets for "
                    f"{player['gamer_tag']} "
                    f"in guild {guild_id}: "
                    f"{type(error).__name__}: {error}"
                )

                # Continue checking other players.
                continue

            # Process every returned set.
            for set_data in recent_sets:
                summary["sets_checked"] += 1

                try:
                    announcements = await process_set(
                        bot=bot,
                        guild_id=guild_id,
                        tracked_player=player,
                        set_data=set_data,
                    )

                    summary["announcements_sent"] += announcements

                except Exception as error:
                    summary["errors"] += 1

                    print(
                        f"Error processing set "
                        f"{set_data.get('id')} "
                        f"for {player['gamer_tag']} "
                        f"in guild {guild_id}: "
                        f"{type(error).__name__}: {error}"
                    )

    return summary