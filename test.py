import asyncio
from pprint import pprint

from services.event_discovery import discover_active_events


async def main():
    events = await discover_active_events()

    print("\nDISCOVERED EVENTS:")
    pprint(events)

    print(f"\nTotal events: {len(events)}")


if __name__ == "__main__":
    asyncio.run(main())