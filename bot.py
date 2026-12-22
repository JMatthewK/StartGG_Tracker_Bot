import os

import discord

from discord.ext import commands
from dotenv import load_dotenv

# Import database and service functions
from database.db import init_db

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

class StartGGBot(commands.Bot):
    async def setup_hook(self):
        print("Loading Cogs...")

        await self.load_extension("cogs.players")
        print("Loaded cogs.players")

        await self.load_extension("cogs.settings")
        print("Loaded cogs.settings")
        
        await self.load_extension("cogs.polling")
        print("Loaded cogs.polling")
        
        await bot.load_extension("cogs.event_polling")
        print("Loaded cogs.event_polling")
        
# configures the bot to use the command prefix "!" and the specified intents
bot = StartGGBot(
    command_prefix="!",
    intents=intents
)

# Event handler for when the bot is ready and connected to Discord
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    
    command_names = sorted(
        command.name
        for command in bot.commands
    )

    print(f"Registered commands: {command_names}")
    
if __name__ == "__main__":
    # Initialize the database before starting the bot
    init_db()

    bot.run(DISCORD_TOKEN)