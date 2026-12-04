import discord

from database.db import get_guild_settings

async def send_announcement(bot, guild_id, message):
    settings = get_guild_settings(guild_id)
    
    if settings is None:
        print("No settings found for guild_id:", guild_id)
        return False
    
    channel_id = int(settings["announcement_channel_id"])
    
    channel = bot.get_channel(channel_id)
    
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except (
            discord.NotFound,
            discord.Forbidden,
            discord.HTTPException,
        ):
            print("Could not fetch channel with ID:", channel_id)
            return False
        
    role_id = settings["ping_role_id"]
    
    if role_id is not None:
        role_id = int(role_id)
        
        await channel.send(f"<@&{role_id}> {message}",
            allowed_mentions=discord.AllowedMentions(
                everyone=False,
                users=False,
                roles=[discord.Object(id=role_id)]
            )                   
        )
    else:
        await channel.send(message, allowed_mentions=discord.AllowedMentions.none())
        
    return True