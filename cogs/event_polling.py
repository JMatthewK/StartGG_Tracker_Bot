import asyncio
import time

from discord.ext import commands, tasks

from services.event_discovery import (
    discover_active_events,
    tournament_needs_registration_refresh,
    tournament_should_be_polled
)

from services.polling import poll_active_events


class EventPolling(commands.Cog):

    def __init__(self, bot):
        self.bot = bot

        # Cached discovery results.
        self.monitored_events = {}

        # Events already initialized for polling.
        self.initialized_events = set()

        # Prevent concurrent discovery operations.
        self.discovery_lock = asyncio.Lock()

        # Prevent overlapping set polling cycles.
        self.polling_lock = asyncio.Lock()

        self.full_discovery_loop.start()
        self.registration_refresh_loop.start()
        self.event_polling_loop.start()

    def cog_unload(self):
        self.full_discovery_loop.cancel()
        self.registration_refresh_loop.cancel()
        self.event_polling_loop.cancel()

    async def refresh_discovery(self):
        """
        Refresh tournament and event registrations.

        Discovery builds a new mapping before replacing
        the currently cached mapping.
        """

        async with self.discovery_lock:

            print("[DISCOVERY] Starting refresh")

            try:
                discovered = await discover_active_events()

                self.monitored_events = discovered

                print(
                    f"[DISCOVERY] Found "
                    f"{len(discovered)} monitored events"
                )

            except Exception as error:
                print(
                    f"[DISCOVERY ERROR] "
                    f"{type(error).__name__}: {error}"
                )

    @tasks.loop(hours=2)
    async def full_discovery_loop(self):
        """
        Discover upcoming tournaments every two hours.
        """

        await self.refresh_discovery()

    @full_discovery_loop.before_loop
    async def before_full_discovery(self):
        await self.bot.wait_until_ready()

    @tasks.loop(minutes=10)
    async def registration_refresh_loop(self):
        """
        Refresh registrations when a discovered tournament
        is approaching or currently running.
        """

        now = int(time.time())

        needs_refresh = any(
            tournament_needs_registration_refresh(
                event_info,
                now,
            )
            for event_info in self.monitored_events.values()
        )

        if not needs_refresh:
            return

        print(
            "[REGISTRATION] Upcoming or active "
            "tournament detected"
        )

        await self.refresh_discovery()

    @registration_refresh_loop.before_loop
    async def before_registration_refresh(self):
        await self.bot.wait_until_ready()

    @tasks.loop(seconds=15)
    async def event_polling_loop(self):
        """
        Poll sets for tournaments that have started.
        """

        if self.polling_lock.locked():
            print(
                "[POLLING] Previous cycle still running"
            )
            return

        if not self.monitored_events:
            return

        async with self.polling_lock:

            try:
                # Snapshot the current discovery mapping.
                events = self.monitored_events

                # Initialize newly discovered events.
                new_events = {
                    event_id: info
                    for event_id, info in events.items()
                    if event_id not in self.initialized_events
                    and tournament_should_be_polled(info)
                }

                if new_events:
                    await poll_active_events(
                        self.bot,
                        new_events,
                        baseline=True,
                    )

                    self.initialized_events.update(
                        new_events.keys()
                    )

                    # Poll previously initialized events only when active.
                    active_events = {
                        event_id: info
                        for event_id, info in events.items()
                        if event_id in self.initialized_events
                        and event_id not in new_events
                        and tournament_should_be_polled(info)
                    }

                if active_events:
                    sent = await poll_active_events(
                        self.bot,
                        active_events,
                        baseline=False,
                    )

                    if sent:
                        print(
                            f"[POLLING] Sent "
                            f"{sent} announcements"
                        )

            except Exception as error:
                print(
                    f"[POLLING ERROR] "
                    f"{type(error).__name__}: {error}"
                )

    @event_polling_loop.before_loop
    async def before_event_polling(self):
        await self.bot.wait_until_ready()

        # Ensure initial discovery finishes before polling.
        async with self.discovery_lock:
            pass


async def setup(bot):
    await bot.add_cog(EventPolling(bot))