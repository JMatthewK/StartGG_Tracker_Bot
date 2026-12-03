import asyncio
import os

import discord

from discord.ext import commands
from dotenv import load_dotenv

# Import database and service functions
from database.db import (
    add_player,
    get_tracked_players,
    init_db,
    is_player_tracked,
    remove_player
)

from services.startgg import (
    extract_user_slug,
    get_user
)

from services.tracking import baseline_player_sets

# Load environment variables from .env file
load_dotenv()

# Get the Discord bot token from environment variables
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")

if not DISCORD_TOKEN:
    raise RuntimeError(
        "DISCORD_TOKEN was not found in the environment."
    )

# Enables intents for discord bot to use default intents and message content intent
intents = discord.Intents.default()
intents.message_content = True

# configures the bot to use the command prefix "!" and the specified intents
bot = commands.Bot(
    command_prefix="!",
    intents=intents
)

# Event handler for when the bot is ready and connected to Discord
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

# Command to add a player to the tracking list using services from startgg.py and database functions from db.py
@bot.command(name="add")
async def add_command(ctx, *, profile_input: str):

    try:
        # Extract the slug from the input
        slug = extract_user_slug(profile_input)

        # requests is synchronous, so run it outside Discord's event loop.
        player = await asyncio.to_thread(
            get_user,
            slug
        )

        if is_player_tracked(player["player_id"]):
            await ctx.send(
                f"**{player['gamer_tag']}** "
                "is already being tracked."
            )
            return

        # Fetch and record existing sets before saving the player.
        # This prevents historical results from being announced.
        baseline_count = await asyncio.to_thread(
            baseline_player_sets,
            player["player_id"]
        )

        add_player(
            player_id=player["player_id"],
            gamer_tag=player["gamer_tag"],
            profile_slug=player["slug"]
        )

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
async def add_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            "You need to provide a start.gg profile link.\n"
            "Example: `!add https://www.start.gg/user/473b2fb8`"
        )
        return

    print(f"!add error: {type(error).__name__}: {error}")
    await ctx.send("Something went wrong while running `!add`.")
    
# command to remove a player from the tracking list
@bot.command(name="remove")
async def remove_command(ctx, *, profile_input: str):
    try:
        slug = extract_user_slug(profile_input)

        player = await asyncio.to_thread(
            get_user,
            slug
        )

        was_removed = remove_player(
            player["player_id"]
        )

        if was_removed:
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
async def remove_command_error(ctx, error):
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
@bot.command(name="list")
async def list_command(ctx):
    players = get_tracked_players()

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
    
if __name__ == "__main__":
    # Initialize the database before starting the bot
    init_db()

    bot.run(DISCORD_TOKEN)