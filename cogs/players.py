import asyncio

from discord.ext import commands

# Import database and service functions
from database.db import (
    add_player,
    get_tracked_players,
    is_player_tracked,
    remove_player,
)

from services.tracking import baseline_player_sets

from services.startgg import (
    extract_user_slug,
    get_user,
)

class PlayerCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
            
    # BELOW ARE ALL THE COMMANDS FOR THE BOT, WHICH ARE INVOKED BY USERS IN DISCORD

    # Command to add a player to the tracking list using services from startgg.py and database functions from db.py
    @commands.command(name="add")
    @commands.guild_only()
    async def add_command(self, ctx, *, profile_input: str):

        try:
            # Extract the slug from the input
            slug = extract_user_slug(profile_input)

            # requests is synchronous, so run it outside Discord's event loop.
            player = await asyncio.to_thread(
                get_user,
                slug
            )

            if is_player_tracked(
                ctx.guild.id,
                player["player_id"]
            ):
                await ctx.send(
                    f"**{player['gamer_tag']}** "
                    "is already being tracked."
                )
                return

            # Fetch and record existing sets before saving the player.
            # This prevents historical results from being announced.
            baseline_count = await asyncio.to_thread(
                baseline_player_sets,
                ctx.guild.id,
                player["player_id"]
            )

            add_player(
                player_id=player["player_id"],
                gamer_tag=player["gamer_tag"],
                profile_slug=player["slug"],
                guild_id=ctx.guild.id
            )
            
            await self.refresh_event_discovery()
            
            await ctx.send(
                f"Now tracking **{player['gamer_tag']}**.\n"
                f"Profile: https://www.start.gg/user/{player['slug']}\n"
                f"Baselined {baseline_count} existing sets."
            )

        except ValueError as error:
            await ctx.send(
                f"Could not add that player: {error}"
            )

        except Exception as error:
            print(
                f"Unexpected error in !add command: "
                f"{type(error).__name__}: {error}"
            )

            await ctx.send(
                "Something went wrong while contacting start.gg. "
                "Check the bot console for details."
            )


    @add_command.error
    async def add_command_error(self, ctx, error):
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(
                "You need to provide a start.gg profile link.\n"
                "Example: `!add https://www.start.gg/user/473b2fb8`"
            )
            return

        print(f"!add error: {type(error).__name__}: {error}")
        await ctx.send("Something went wrong while running `!add`.")
        
        
    # command to remove a player from the tracking list
    @commands.command(name="remove")
    @commands.guild_only()
    async def remove_command(self, ctx, *, profile_input: str):
        try:
            slug = extract_user_slug(profile_input)

            player = await asyncio.to_thread(
                get_user,
                slug
            )

            was_removed = remove_player(
                guild_id=ctx.guild.id,
                player_id=player["player_id"]
            )

            if was_removed:
                await self.refresh_event_discovery()
                
                await ctx.send(
                    f"Stopped tracking **{player['gamer_tag']}**."
                )
            else:
                await ctx.send(
                    f"**{player['gamer_tag']}** is not currently tracked."
                )

        except ValueError as error:
            await ctx.send(
                f"Could not remove that player: {error}"
            )

        except Exception as error:
            print(
                f"Unexpected error in !remove: "
                f"{type(error).__name__}: {error}"
            )

            await ctx.send(
                "Something went wrong while removing that player."
            )
            
    @remove_command.error
    async def remove_command_error(self, ctx, error):
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(
                "You need to provide a start.gg profile link.\n"
                "Example: "
                "`!remove https://www.start.gg/user/473b2fb8`"
            )
            return

        print(
            f"!remove error: "
            f"{type(error).__name__}: {error}"
        )

        await ctx.send(
            "Something went wrong while running `!remove`."
        )
        

    # Command to list all tracked players
    @commands.command(name="list")
    @commands.guild_only()
    async def list_command(self, ctx):
        players = get_tracked_players(ctx.guild.id)

        if not players:
            await ctx.send("No players are currently being tracked.")
            return

        lines = [
            (
                f"• **{player['gamer_tag']}** — "
                f"https://www.start.gg/user/"
                f"{player['profile_slug']}"
            )
            for player in players
        ]

        await ctx.send(
            "**Tracked players:**\n" + "\n".join(lines)
        )
        
    async def refresh_event_discovery(self):
        """
        Refresh monitored events after a player is
        added or removed.
        """

        event_polling = self.bot.get_cog("EventPolling")

        if event_polling is None:
            print(
                "[DISCOVERY] EventPolling Cog not loaded"
            )
            return

        await event_polling.refresh_discovery()
        
async def setup(bot):
    await bot.add_cog(PlayerCommands(bot))