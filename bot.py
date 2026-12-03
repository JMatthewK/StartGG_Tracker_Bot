import asyncio
import os

import discord

from discord.ext import commands
from dotenv import load_dotenv

# Import database and service functions
from database.db import (
    add_player,
    clear_ping_role,
    get_tracked_players,
    init_db,
    is_player_tracked,
    remove_player,
    set_announcement_channel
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
    
@bot.command(name="setchannel")
@commands.guild_only()
@commands.has_permissions(manage_guild=True)
async def setchannel_command(
    ctx,
    channel: discord.TextChannel = None
):
    channel = channel or ctx.channel

    bot_member = ctx.guild.me

    if bot_member is None:
        await ctx.send(
            "I could not determine my server permissions."
        )
        return

    permissions = channel.permissions_for(bot_member)

    if not permissions.view_channel:
        await ctx.send(
            f"I do not have permission to view {channel.mention}."
        )
        return

    if not permissions.send_messages:
        await ctx.send(
            f"I do not have permission to send messages "
            f"in {channel.mention}."
        )
        return

    set_announcement_channel(
        guild_id=ctx.guild.id,
        channel_id=channel.id
    )

    await ctx.send(
        f"Set {channel.mention} as the tournament "
        f"announcement channel."
    )
    
@setchannel_command.error
async def setchannel_command_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send(
            "You need the **Manage Server** permission "
            "to configure the announcement channel."
        )
        return

    if isinstance(error, commands.ChannelNotFound):
        await ctx.send(
            "I could not find that channel.\n"
            "Example: `!setchannel #tournament-updates`"
        )
        return

    if isinstance(error, commands.BadArgument):
        await ctx.send(
            "Please mention a valid text channel.\n"
            "Example: `!setchannel #tournament-updates`"
        )
        return

    if isinstance(error, commands.NoPrivateMessage):
        await ctx.send(
            "This command can only be used inside a server."
        )
        return

    print(
        f"!setchannel error: "
        f"{type(error).__name__}: {error}"
    )

    await ctx.send(
        "Something went wrong while setting the "
        "announcement channel."
    )

@bot.command(name="setrole")
@commands.guild_only()
@commands.has_permissions(manage_guild=True)
async def setrole_command(
    ctx,
    *,
    role: discord.Role
):
    settings = get_guild_settings(ctx.guild.id)

    if settings is None:
        await ctx.send(
            "Set an announcement channel first using "
            "`!setchannel #channel-name`."
        )
        return

    if role == ctx.guild.default_role:
        await ctx.send(
            "You cannot use `@everyone` as the notification role."
        )
        return

    if role.managed:
        await ctx.send(
            "That role is managed by another integration, "
            "so I cannot assign it to users."
        )
        return

    bot_member = ctx.guild.me

    if bot_member is None:
        await ctx.send(
            "I could not determine my server permissions."
        )
        return

    if not bot_member.guild_permissions.manage_roles:
        await ctx.send(
            "I need the **Manage Roles** permission before "
            "I can assign the notification role."
        )
        return

    if role >= bot_member.top_role:
        await ctx.send(
            f"I cannot assign {role.mention} because it is "
            "higher than or equal to my highest role.\n"
            "Move my bot role above the notification role "
            "in **Server Settings → Roles**."
        )
        return

    was_set = set_ping_role(
        guild_id=ctx.guild.id,
        role_id=role.id
    )

    if not was_set:
        await ctx.send(
            "No server settings were found. Run "
            "`!setchannel #channel-name` first."
        )
        return

    await ctx.send(
        f"Set {role.mention} as the tournament "
        f"notification role.\n"
        f"Users can now run `!notify` to toggle notifications."
    )
    
@setrole_command.error
async def setrole_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(
            "Mention the role that should receive notifications.\n"
            "Example: `!setrole @Tournament Updates`"
        )
        return

    if isinstance(error, commands.RoleNotFound):
        await ctx.send(
            "I could not find that role. Mention the role directly.\n"
            "Example: `!setrole @Tournament Updates`"
        )
        return

    if isinstance(error, commands.MissingPermissions):
        await ctx.send(
            "You need the **Manage Server** permission "
            "to configure the notification role."
        )
        return

    if isinstance(error, commands.NoPrivateMessage):
        await ctx.send(
            "This command can only be used inside a server."
        )
        return

    print(
        f"!setrole error: "
        f"{type(error).__name__}: {error}"
    )

    await ctx.send(
        "Something went wrong while setting the "
        "notification role."
    )
    
@bot.command(name="notify")
@commands.guild_only()
async def notify_command(ctx):
    settings = get_guild_settings(ctx.guild.id)

    if settings is None:
        await ctx.send(
            "This server has not configured tournament "
            "announcements yet."
        )
        return

    role_id = settings["ping_role_id"]

    if role_id is None:
        await ctx.send(
            "This server has not configured a notification role yet."
        )
        return

    role = ctx.guild.get_role(int(role_id))

    if role is None:
        await ctx.send(
            "The configured notification role no longer exists. "
            "An administrator must run `!setrole` again."
        )
        return

    bot_member = ctx.guild.me

    if bot_member is None:
        await ctx.send(
            "I could not determine my server permissions."
        )
        return

    if not bot_member.guild_permissions.manage_roles:
        await ctx.send(
            "I need the **Manage Roles** permission to "
            "assign notification roles."
        )
        return

    if role >= bot_member.top_role:
        await ctx.send(
            f"I cannot assign {role.mention} because my bot role "
            "is not high enough in the server's role list."
        )
        return

    member = ctx.author

    try:
        if role in member.roles:
            await member.remove_roles(
                role,
                reason="User disabled tournament notifications"
            )

            await ctx.send(
                f"{member.mention}, tournament notifications "
                "are now **off**."
            )
        else:
            await member.add_roles(
                role,
                reason="User enabled tournament notifications"
            )

            await ctx.send(
                f"{member.mention}, tournament notifications "
                "are now **on**."
            )

    except discord.Forbidden:
        await ctx.send(
            "I was not allowed to change that role. Make sure "
            "I have **Manage Roles** and my bot role is above "
            "the notification role."
        )

    except discord.HTTPException as error:
        print(
            f"Discord failed to update notification role: {error}"
        )

        await ctx.send(
            "Discord could not update your notification role. "
            "Please try again."
        )
        
@notify_command.error
async def notify_command_error(ctx, error):
    if isinstance(error, commands.NoPrivateMessage):
        await ctx.send(
            "Notification roles can only be toggled inside a server."
        )
        return

    print(
        f"!notify error: "
        f"{type(error).__name__}: {error}"
    )

    await ctx.send(
        "Something went wrong while changing your notifications."
    )
    
@bot.command(name="clearrole")
@commands.guild_only()
@commands.has_permissions(manage_guild=True)
async def clearrole_command(ctx):
    settings = get_guild_settings(ctx.guild.id)

    if settings is None:
        await ctx.send(
            "This server has not configured announcements yet."
        )
        return

    if settings["ping_role_id"] is None:
        await ctx.send(
            "There is no notification role configured."
        )
        return

    clear_ping_role(ctx.guild.id)

    await ctx.send(
        "The tournament notification role has been cleared. "
        "Announcements will no longer ping a role."
    )
    
@bot.command(name="settings")
@commands.guild_only()
async def settings_command(ctx):
    settings = get_guild_settings(ctx.guild.id)

    if settings is None:
        await ctx.send(
            "Tournament announcements have not been configured.\n"
            "Use `!setchannel #channel-name` first."
        )
        return

    channel = ctx.guild.get_channel(
        int(settings["announcement_channel_id"])
    )

    role_id = settings["ping_role_id"]

    role = (
        ctx.guild.get_role(int(role_id))
        if role_id is not None
        else None
    )

    channel_text = (
        channel.mention
        if channel is not None
        else "Missing or deleted channel"
    )

    role_text = (
        role.mention
        if role is not None
        else "No notification role"
    )

    await ctx.send(
        "**Tournament bot settings**\n"
        f"Announcement channel: {channel_text}\n"
        f"Notification role: {role_text}\n"
        "Toggle notifications with: `!notify`"
    )
    
if __name__ == "__main__":
    # Initialize the database before starting the bot
    init_db()

    bot.run(DISCORD_TOKEN)