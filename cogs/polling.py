import asyncio

from discord.ext import commands, tasks
from services.polling import poll_players

from database.db import (
    get_guild_settings,
    get_tracked_players,
)

from services.announcements import send_announcement

from services.set_formatter import (
    format_set_announcement
)

from services.startgg import get_recent_sets

class PollingCommands(commands.Cog):
    def __init__(self, bot):
            self.bot = bot
            # Enable polling after testing manual
            # self.polling_loop.start()
    
    
    def cog_unload(self):
        self.polling_loop.cancel()

    async def find_recent_set(self, set_id):
        """
        Search tracked players' recent sets for a specified set ID.

        Returns:
            (set_data, tracked_player)

        or:
            (None, None)
        """

        requested_set_id = str(set_id).strip()
        tracked_players = get_tracked_players()

        for player in tracked_players:
            recent_sets = await asyncio.to_thread(
                get_recent_sets,
                player["player_id"],
            )

            for set_data in recent_sets:
                if str(set_data["id"]) == requested_set_id:
                    return set_data, player

        return None, None

    @commands.command(name="announceset")
    @commands.guild_only()
    @commands.is_owner()
    async def announce_set_command(
        self,
        ctx,
        set_id: str,
    ):
        """
        Send an announcement for an existing recent set.

        Example:
        !announceset 110528576
        """

        settings = get_guild_settings(ctx.guild.id)

        if settings is None:
            await ctx.send(
                "Set an announcement channel first using "
                "`!setchannel #channel-name`."
            )
            return

        await ctx.send(
            f"Looking for set `{set_id}`..."
        )

        try:
            set_data, tracked_player = (
                await self.find_recent_set(set_id)
            )

            if set_data is None:
                await ctx.send(
                    f"I could not find set `{set_id}` in the "
                    "recent sets of any tracked player.\n"
                    "Your `get_recent_sets()` function may only "
                    "return the latest 10 sets."
                )
                return

            announcement = format_set_announcement(
                set_data=set_data,
                tracked_player=tracked_player,
            )

            was_sent = await send_announcement(
                bot=self.bot,
                guild_id=ctx.guild.id,
                message=announcement,
            )
            
            # IF the announcement was not sent, inform the user and return early
            if not was_sent:
                await ctx.send(
                    "The announcement could not be sent. "
                    "Check the configured channel and bot permissions."
                )
                return

            response = (
                f"Announcement sent for set `{set_id}`."
            )

            await ctx.send(response)

        except ValueError as error:
            await ctx.send(
                f"Could not format that set: {error}"
            )

        except Exception as error:
            print(
                f"Unexpected error in !announceset: "
                f"{type(error).__name__}: {error}"
            )

            await ctx.send(
                "Something went wrong while retrieving or "
                "announcing that set. Check the bot console."
            )

    @announce_set_command.error
    async def announce_set_command_error(
        self,
        ctx,
        error,
    ):
        if isinstance(
            error,
            commands.MissingRequiredArgument,
        ):
            await ctx.send(
                "Provide a start.gg set ID.\n"
                "Example: `!announceset 110528576`"
            )
            return

        if isinstance(error, commands.MissingPermissions):
            await ctx.send(
                "You need the **Manage Server** permission "
                "to send test set announcements."
            )
            return

        if isinstance(error, commands.NoPrivateMessage):
            await ctx.send(
                "This command can only be used inside a server."
            )
            return

        print(
            f"!announceset error: "
            f"{type(error).__name__}: {error}"
        )

        await ctx.send(
            "Something went wrong while running "
            "`!announceset`."
        )
            
    @commands.command(name="poll", hidden=True)
    @commands.guild_only()
    @commands.is_owner()
    async def poll_command(self, ctx):
        await ctx.send("Running one polling cycle...")

        try:
            summary = await poll_players(self.bot)

            await ctx.send(
                "**Polling Complete**\n"
                f"Guilds checked: {summary['guilds_checked']}\n"
                f"Players checked: {summary['players_checked']}\n"
                f"Sets checked: {summary['sets_checked']}\n"
                f"Announcements sent: "
                f"{summary['announcements_sent']}\n"
                f"Errors: {summary['errors']}"
            )

        except Exception as error:
            print(
                f"Polling failed: "
                f"{type(error).__name__}: {error}"
            )

            await ctx.send(
                "Polling failed. Check the bot console."
            )

    @tasks.loop(seconds=20)
    async def polling_loop(self):
        try:
            summary = await poll_players(self.bot)
            print("Auto Poll")

            if summary["announcements_sent"] > 0:
                print(
                    f"Sent {summary['announcements_sent']} "
                    "announcements."
                )

            if summary["errors"] > 0:
                print(
                    f"Polling encountered {summary['errors']} errors."
                )

        except Exception as error:
            print(
                f"Automatic polling failed: "
                f"{type(error).__name__}: {error}"
            )


    @polling_loop.before_loop
    async def before_polling_loop(self):
        await self.bot.wait_until_ready()
        
async def setup(bot):
    await bot.add_cog(PollingCommands(bot))