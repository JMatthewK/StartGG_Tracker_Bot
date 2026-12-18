import discord

from database.db import get_guild_settings

async def send_announcement(bot, guild_id, message):
    """Function to send an announcement through the discord bot given guild_id and message

    Args:
        bot (_type_): The discord bot instance to use for sending this message.
        guild_id (_type_): The guild_id to send the message to. A guild being a discord server.
        message (_type_): The message passed into the function to be sent to the guild's announcement channel.

    Returns:
        _type_: A boolean indicating whether the announcement was sent successfully.
    """
    
    # Retrieve the settings on the server from the db. This is used to figure out what channel to send and which role to ping if any.
    settings = get_guild_settings(guild_id)
    
    # If there are no settings for the guild, the announcement cannot be sent.
    if settings is None:
        print("No settings found for guild_id:", guild_id)
        return False
    
    # Set a variable to be used as the announcement channel id.
    channel_id = int(settings["announcement_channel_id"])
    
    # Create an instance of the channel to send the message to using the discord bot instance and channel id.
    channel = bot.get_channel(channel_id)
    
    # If the channel does not exist, try to fetch it from the discord API. If it still cannot be found, return False.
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
        
    # Role_id retrieved from the guild settings to be used if the announcement needs to ping a role.
    role_id = settings["ping_role_id"]
    
    # If the role_id is not None, convert it to an integer and use it to send a message through the channel.
    if role_id is not None:
        role_id = int(role_id)
        
        await channel.send(f"<@&{role_id}>\n{message}",
            allowed_mentions=discord.AllowedMentions(
                everyone=False,
                users=False,
                roles=[discord.Object(id=role_id)]
            )                   
        )
    else:
        await channel.send(message, allowed_mentions=discord.AllowedMentions.none())
        
    # Return True to indicate that the announcement was sent successfully.
    return True