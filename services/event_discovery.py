import asyncio
import time

from database.db import (
    get_all_guild_settings,
    get_tracked_players,
)

from services.startgg import (
    get_user_tournaments,
    get_event_entrants,
)


# Discover tournaments starting within the next 7 days.
DISCOVERY_WINDOW_SECONDS = 7 * 24 * 60 * 60

REGISTRATION_REFRESH_WINDOW_SECONDS = 2 * 60 * 60

POLLING_GRACE_SECONDS = 60 * 60

# Event states that may still contain upcoming matches.
MONITORABLE_STATES = {
    "CREATED",
    "READY",
    "ACTIVE",
    "CALLED",
    "QUEUED",
}


def tournament_needs_registration_refresh(tournament, now=None):
    """
    Refresh registrations for tournaments starting within
    two hours or currently running.
    """

    if now is None:
        now = int(time.time())

    start_at = int(tournament["start_at"])
    end_at = int(tournament["end_at"])

    return (
        start_at - REGISTRATION_REFRESH_WINDOW_SECONDS <= now
        <= end_at + POLLING_GRACE_SECONDS
    )


def tournament_should_be_polled(tournament, now=None):
    """
    Poll sets from the scheduled start until one hour
    after the scheduled end.
    """

    if now is None:
        now = int(time.time())

    start_at = int(tournament["start_at"])
    end_at = int(tournament["end_at"])

    return (
        start_at <= now
        <= end_at + POLLING_GRACE_SECONDS
    )

def tournament_is_relevant(tournament, now):
    """
    Determine whether a tournament should be monitored.

    A tournament is relevant if:
    - It has not ended.
    - It has already started or starts within 7 days.

    Args:
        tournament (dict):
            Tournament information from start.gg.

        now (int):
            Current Unix timestamp.

    Returns:
        bool:
            True if the tournament is relevant.
    """

    start_at = tournament.get("startAt")
    end_at = tournament.get("endAt")

    if start_at is None or end_at is None:
        return False

    start_at = int(start_at)
    end_at = int(end_at)

    return (
        end_at >= now
        and start_at <= now + DISCOVERY_WINDOW_SECONDS
    )


def get_player_ids_from_entrant(entrant):
    """
    Extract permanent player IDs from an event entrant.

    Supports singles and team entrants.

    Returns:
        set[str]:
            Player IDs belonging to this entrant.
    """

    player_ids = set()

    for participant in entrant.get("participants") or []:
        player = participant.get("player") or {}

        if player.get("id") is not None:
            player_ids.add(str(player["id"]))

    return player_ids


async def get_registered_player_ids(event_id, entrant_cache):
    """
    Retrieve all player IDs registered for an event.

    Uses a cache so multiple guilds tracking players in the
    same event do not cause duplicate API requests.

    Args:
        event_id (str):
            The event to inspect.

        entrant_cache (dict):
            Cache of event IDs to registered player IDs.

    Returns:
        set[str]:
            Permanent player IDs registered for the event.
    """

    event_id = str(event_id)

    if event_id in entrant_cache:
        return entrant_cache[event_id]

    first_page = await asyncio.to_thread(
        get_event_entrants,
        event_id,
        1,
        50,
    )

    total_pages = first_page["pageInfo"]["totalPages"]

    registered_ids = set()

    for page in range(1, total_pages + 1):
        if page == 1:
            result = first_page
        else:
            result = await asyncio.to_thread(
                get_event_entrants,
                event_id,
                page,
                50,
            )

        for entrant in result["nodes"]:
            registered_ids.update(
                get_player_ids_from_entrant(entrant)
            )

    entrant_cache[event_id] = registered_ids

    return registered_ids


async def discover_active_events():
    """
    Discover upcoming and active tournament events containing
    players tracked by configured Discord guilds.

    Process:
        1. Retrieve configured guilds.
        2. Retrieve tracked players for each guild.
        3. Query tournaments associated with each player.
        4. Filter relevant tournaments.
        5. Verify event registration.
        6. Build event-to-guild/player mapping.

    Returns:
        dict:
            Event IDs mapped to guilds and tracked players.
    """

    now = int(time.time())

    guilds = get_all_guild_settings()

    monitored_events = {}

    # Cache entrant lists during this discovery cycle.
    entrant_cache = {}

    # Cache tournament lookups for profiles tracked
    # by multiple Discord servers.
    tournament_cache = {}

    for guild in guilds:
        guild_id = str(guild["guild_id"])

        players = get_tracked_players(guild_id)

        print(
            f"Discovering events for guild {guild_id}: "
            f"{len(players)} tracked players"
        )

        for player in players:
            player_id = str(player["player_id"])
            profile_slug = player["profile_slug"]

            try:
                # Retrieve tournaments associated with the profile.
                if profile_slug not in tournament_cache:
                    tournaments_data = await asyncio.to_thread(
                        get_user_tournaments,
                        profile_slug,
                        1,
                        20,
                    )

                    tournament_cache[profile_slug] = (
                        tournaments_data["nodes"]
                    )

                tournaments = tournament_cache[profile_slug]

                for tournament in tournaments:
                    if not tournament_is_relevant(
                        tournament,
                        now,
                    ):
                        continue

                    tournament_name = tournament["name"]

                    print(
                        f"Checking tournament: "
                        f"{tournament_name}"
                    )

                    for event in tournament.get("events") or []:
                        event_state = event.get("state")

                        if event_state not in MONITORABLE_STATES:
                            continue

                        event_id = str(event["id"])

                        # Confirm the player is registered
                        # for this specific event.
                        registered_ids = (
                            await get_registered_player_ids(
                                event_id,
                                entrant_cache,
                            )
                        )

                        if player_id not in registered_ids:
                            continue

                        if event_id not in monitored_events:
                            
                            event_slug = event.get("slug")

                            event_url = (
                                f"https://www.start.gg/{event_slug.lstrip('/')}"
                                if event_slug
                                else None
                            )
    
                            monitored_events[event_id] = {
                                "event_name": event["name"],
                                "event_url": event_url,
                                "tournament_id": str(tournament["id"]),
                                "tournament_name": tournament["name"],
                                "start_at": int(tournament["startAt"]),
                                "end_at": int(tournament["endAt"]),
                                "guilds": {},
                            }

                        guilds = monitored_events[event_id]["guilds"]

                        if guild_id not in guilds:
                            guilds[guild_id] = {}

                        guilds[guild_id][player_id] = {
                            "player_id": player_id,
                            "gamer_tag": player["gamer_tag"],
                            "profile_slug": profile_slug,
                        }

                        print(
                            f"REGISTERED: {player['gamer_tag']} "
                            f"in {event['name']} "
                            f"at {tournament_name}"
                        )

            except Exception as error:
                print(
                    f"Could not discover events for "
                    f"{player['gamer_tag']} "
                    f"in guild {guild_id}: "
                    f"{type(error).__name__}: {error}"
                )

    return monitored_events