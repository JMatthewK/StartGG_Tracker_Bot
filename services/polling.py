import asyncio

from database.db import (
    get_all_guild_settings,
    get_tracked_set,
    get_tracked_players,
    mark_completed_announced,
    mark_started_announced,
    save_set_state,
    get_tracked_set,
    baseline_set
)

from services.announcements import send_announcement
from services.set_formatter import format_set_announcement
from services.startgg import get_recent_sets, get_event_sets


# start.gg set states
SET_NOT_STARTED = 1
SET_IN_PROGRESS = 2
SET_COMPLETED = 3

def get_set_player_ids(set_data):
    """
    Extract permanent player IDs from a start.gg set.

    Returns:
        set[str]: Player IDs participating in the set.
    """

    player_ids = set()

    for slot in set_data.get("slots") or []:

        if not slot:
            continue

        entrant = slot.get("entrant")

        if not entrant:
            continue

        for participant in entrant.get("participants") or []:

            player = participant.get("player")

            if not player:
                continue

            player_id = player.get("id")

            if player_id is not None:
                player_ids.add(str(player_id))

    return player_ids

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

async def poll_active_events(bot, monitored_events, baseline=False):
    """
    Poll tournament events for sets involving tracked players.

    Args:
        bot:
            Discord bot instance.

        monitored_events:
            Mapping returned by discover_active_events().

        baseline:
            If True, record previously completed sets without
            announcing them.

    Returns:
        int:
            Number of announcements successfully sent.
    """

    announcements_sent = 0

    for event_id, event_info in monitored_events.items():

        guilds = event_info["guilds"]

        print(
            f"Polling {event_info['tournament_name']} "
            f"- {event_info['event_name']}"
        )

        print(f"Polling event {event_id}")

        try:
            # Retrieve the first page of event sets.
            first_page = await asyncio.to_thread(
                get_event_sets,
                event_id,
                1,
                30,
            )

            total_pages = int(
                first_page["pageInfo"]["totalPages"]
            )

            # Retrieve every page.
            for page in range(1, total_pages + 1):

                if page == 1:
                    result = first_page

                else:
                    result = await asyncio.to_thread(
                        get_event_sets,
                        event_id,
                        page,
                        30,
                    )

                for set_data in result.get("nodes") or []:

                    if not set_data:
                        continue

                    set_id = set_data.get("id")
                    state = set_data.get("state")

                    if set_id is None or state is None:
                        continue

                    state = int(state)

                    # Ignore sets that have not started.
                    if state not in (2, 3):
                        continue

                    # Extract the permanent player IDs.
                    set_player_ids = get_set_player_ids(
                        set_data
                    )

                    if not set_player_ids:
                        continue

                    # Process this set separately for each guild.
                    for guild_id, tracked_players in guilds.items():

                        # Identify tracked players in this set.
                        matching_ids = (
                            set_player_ids
                            & set(tracked_players.keys())
                        )

                        if not matching_ids:
                            continue

                        # Only process the set once per guild,
                        # even if both players are tracked.
                        player_id = sorted(matching_ids)[0]

                        tracked_player = tracked_players[player_id]

                        # Avoid announcing historical results
                        # during the initial polling cycle.
                        if baseline and state == 3:

                            existing = get_tracked_set(
                                guild_id,
                                set_id,
                            )

                            if existing is None:
                                baseline_set(
                                    guild_id,
                                    set_id,
                                    state,
                                )

                            continue
                        
                        set_data = {
                            **set_data,
                            "tournament_name": event_info["tournament_name"],
                            "event_name": event_info["event_name"],
                            "event_url": event_info.get("event_url"),
                        }

                        # Reuse existing announcement logic.
                        sent = await process_set(
                            bot,
                            guild_id,
                            tracked_player,
                            set_data,
                        )

                        announcements_sent += sent

        except Exception as error:
            print(
                f"Error polling event {event_id}: "
                f"{type(error).__name__}: {error}"
            )

    return announcements_sent