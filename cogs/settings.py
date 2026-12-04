import discord

from discord.ext import commands

# Import database and service functions
from database.db import (
    clear_ping_role,
    get_guild_settings,
    set_announcement_channel,
    set_ping_role,
)

class SettingsCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
            

    @commands.command(name="setchannel")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def setchannel_command(
        self,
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
    async def setchannel_command_error(self, ctx, error):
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
        

    @commands.command(name="setrole")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def setrole_command(
        self,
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
    async def setrole_command_error(self, ctx, error):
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
        

    @commands.command(name="notify")
    @commands.guild_only()
    async def notify_command(self, ctx):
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
    async def notify_command_error(self, ctx, error):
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
        

    @commands.command(name="clearrole")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def clearrole_command(self, ctx):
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
        

    @commands.command(name="settings")
    @commands.guild_only()
    async def settings_command(self, ctx):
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
    
async def setup(bot):
    await bot.add_cog(SettingsCommands(bot))