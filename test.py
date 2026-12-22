import argparse
import asyncio
import time
from datetime import datetime, timezone

from services.event_discovery import discover_active_events
from services.startgg import get_event_sets


PAGE_SIZE = 30
MAX_PAGES_PER_EVENT = 10
GRACE_SECONDS = 3600


def timestamp_text(value):
    if value is None:
        return "unknown"

    return (
        datetime.fromtimestamp(
            int(value),
            tz=timezone.utc
        )
        .astimezone()
        .strftime("%Y-%m-%d %H:%M %Z")
    )


def get_set_player_ids(set_data):
    """
    Extract permanent player IDs from a set.
    """

    player_ids = set()

    for slot in set_data.get("slots") or []:
        if not slot:
            continue

        entrant = slot.get("entrant") or {}

        for participant in entrant.get("participants") or []:
            player = (participant or {}).get("player") or {}

            if player.get("id") is not None:
                player_ids.add(str(player["id"]))

    return player_ids


def normalize_event(event_id, info):
    """
    Support both the original discovery mapping
    and the updated mapping containing tournament times.
    """

    if "guilds" in info:
        return info

    return {
        "event_name": str(event_id),
        "tournament_name": "unknown",
        "start_at": None,
        "end_at": None,
        "guilds": info,
    }


def is_active(event_info, now):
    """
    Determine whether the tournament is within
    its scheduled polling window.
    """

    start_at = event_info.get("start_at")
    end_at = event_info.get("end_at")

    if start_at is None or end_at is None:
        return False

    return (
        int(start_at) <= now
        <= int(end_at) + GRACE_SECONDS
    )


async def discover():
    """
    Run event discovery and display the results.
    """

    raw = await discover_active_events()

    events = {
        str(event_id): normalize_event(event_id, info)
        for event_id, info in raw.items()
    }

    print(f"\n[DISCOVERY] Found {len(events)} events")

    for event_id, info in events.items():

        print(f"\nEvent ID: {event_id}")
        print(f"Tournament: {info.get('tournament_name')}")
        print(f"Event: {info.get('event_name')}")

        print(
            f"Start: {timestamp_text(info.get('start_at'))}"
        )

        print(
            f"End: {timestamp_text(info.get('end_at'))}"
        )

        print(
            f"Active polling window: "
            f"{is_active(info, int(time.time()))}"
        )

        for guild_id, players in info["guilds"].items():

            print(f"\nGuild: {guild_id}")

            for player_id, player in players.items():

                print(
                    f"  - {player.get('gamer_tag', player_id)} "
                    f"({player_id})"
                )

    return events


async def inspect_sets(events, force=False, only_event=None):
    """
    Retrieve event sets and identify sets involving
    tracked players.

    This function does not send announcements.
    """

    now = int(time.time())

    for event_id, info in events.items():

        if only_event and event_id != only_event:
            continue

        if not force and not is_active(info, now):

            print(
                f"[SKIP] Event {event_id} "
                f"is outside its polling window"
            )

            continue

        print(f"\n[SETS] Checking event {event_id}")

        try:
            first_page = await asyncio.to_thread(
                get_event_sets,
                event_id,
                1,
                PAGE_SIZE,
            )

            page_info = first_page.get("pageInfo") or {}

            total_pages = max(
                1,
                int(page_info.get("totalPages") or 1)
            )

            if total_pages > MAX_PAGES_PER_EVENT:

                print(
                    f"[LIMIT] Event has {total_pages} pages. "
                    f"Checking first {MAX_PAGES_PER_EVENT}."
                )

            pages_to_check = min(
                total_pages,
                MAX_PAGES_PER_EVENT
            )

            for page in range(1, pages_to_check + 1):

                if page == 1:
                    result = first_page

                else:
                    result = await asyncio.to_thread(
                        get_event_sets,
                        event_id,
                        page,
                        PAGE_SIZE,
                    )

                for set_data in result.get("nodes") or []:

                    if not set_data:
                        continue

                    set_id = set_data.get("id")

                    if set_id is None:
                        continue

                    state = set_data.get("state")

                    player_ids = get_set_player_ids(
                        set_data
                    )

                    for guild_id, tracked_players in (
                        info["guilds"].items()
                    ):

                        tracked_ids = {
                            str(player_id)
                            for player_id in tracked_players
                        }

                        matching_ids = (
                            player_ids & tracked_ids
                        )

                        if not matching_ids:
                            continue

                        print(
                            f"\n[MATCHING SET] {set_id}"
                        )

                        print(f"State: {state}")
                        print(f"Guild: {guild_id}")

                        for player_id in sorted(matching_ids):

                            player = tracked_players[player_id]

                            print(
                                f"Tracked player: "
                                f"{player.get('gamer_tag', player_id)}"
                            )

        except Exception as error:

            print(
                f"[ERROR] Event {event_id}: "
                f"{type(error).__name__}: {error}"
            )


async def main():

    parser = argparse.ArgumentParser(
        description="Test start.gg event polling"
    )

    parser.add_argument(
        "--watch",
        action="store_true",
        help="Continuously monitor events"
    )

    parser.add_argument(
        "--refresh-seconds",
        type=int,
        default=600,
        help="Registration refresh interval"
    )

    parser.add_argument(
        "--poll-seconds",
        type=int,
        default=15,
        help="Set polling interval"
    )

    parser.add_argument(
        "--force-sets",
        action="store_true",
        help="Check sets before tournament start"
    )

    parser.add_argument(
        "--event-id",
        type=str,
        help="Only inspect this event"
    )

    args = parser.parse_args()

    if args.refresh_seconds < 30:
        parser.error(
            "Registration refresh must be at least 30 seconds"
        )

    if args.poll_seconds < 10:
        parser.error(
            "Set polling must be at least 10 seconds"
        )

    # Initial discovery
    events = await discover()

    # Initial set inspection
    await inspect_sets(
        events,
        force=args.force_sets,
        only_event=args.event_id,
    )

    if not args.watch:
        return

    print("\n[WATCH] Monitoring started")
    print("Press Ctrl+C to stop.\n")

    next_refresh = (
        time.monotonic() + args.refresh_seconds
    )

    while True:

        await asyncio.sleep(args.poll_seconds)

        # Refresh registrations when necessary.
        if time.monotonic() >= next_refresh:

            print("\n[REGISTRATION] Refreshing...")

            try:
                updated_events = await discover()

                old_registrations = {
                    (event_id, guild_id, player_id)
                    for event_id, info in events.items()
                    for guild_id, players in info["guilds"].items()
                    for player_id in players
                }

                new_registrations = {
                    (event_id, guild_id, player_id)
                    for event_id, info in updated_events.items()
                    for guild_id, players in info["guilds"].items()
                    for player_id in players
                }

                # Newly registered players
                for registration in sorted(
                    new_registrations - old_registrations
                ):

                    event_id, guild_id, player_id = registration

                    print(
                        f"[REGISTRATION ADDED] "
                        f"Event: {event_id}, "
                        f"Guild: {guild_id}, "
                        f"Player: {player_id}"
                    )

                # Players who unregistered
                for registration in sorted(
                    old_registrations - new_registrations
                ):

                    event_id, guild_id, player_id = registration

                    print(
                        f"[REGISTRATION REMOVED] "
                        f"Event: {event_id}, "
                        f"Guild: {guild_id}, "
                        f"Player: {player_id}"
                    )

                events = updated_events

            except Exception as error:

                print(
                    f"[DISCOVERY ERROR] "
                    f"{type(error).__name__}: {error}"
                )

                print(
                    "Keeping previous discovery results."
                )

            next_refresh = (
                time.monotonic() + args.refresh_seconds
            )

        # Poll active tournament sets.
        await inspect_sets(
            events,
            force=args.force_sets,
            only_event=args.event_id,
        )


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nMonitoring stopped.")