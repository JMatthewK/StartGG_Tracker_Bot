import asyncio

from services.event_discovery import discover_active_events
from services.polling import (
    get_set_player_ids,
)

from services.startgg import get_event_sets


async def main():

    monitored_events = await discover_active_events()

    print("\nDISCOVERED EVENTS:")
    print(monitored_events)

    for event_id, guilds in monitored_events.items():

        print(f"\nChecking event {event_id}")

        result = await asyncio.to_thread(
            get_event_sets,
            event_id,
            1,
            30,
        )

        for set_data in result.get("nodes") or []:

            player_ids = get_set_player_ids(set_data)

            for guild_id, tracked_players in guilds.items():

                matching_ids = (
                    player_ids
                    & set(tracked_players.keys())
                )

                if not matching_ids:
                    continue

                print(
                    f"\nMATCHING SET: {set_data['id']}"
                )

                print(
                    f"State: {set_data['state']}"
                )

                print(
                    f"Tracked players: {matching_ids}"
                )


if __name__ == "__main__":
    asyncio.run(main())