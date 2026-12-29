import os
import json
import time
import asyncio
from datetime import datetime

import discord
from discord.ext import commands
from discord import app_commands
from discord.ui import View, Button

TOKEN = os.environ.get(
    "DISCORD_TOKEN",
    "MTU3OTU5NDQxOTM5NTYyNTAzMQ.G6oT6V.u5GKxlu7vDtaQYBwyHtKheOY5nd8r2zH2BrP_0",
)

TEST_GUILD_ID = 1535874100516491284
INVITE_LINK = "https://discord.gg/MqYxUkfjvH"
BLACKLIST_FILE = "blacklisted_servers.json"

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="?", intents=intents)


class RepeatSpamView(View):
    def __init__(self, text, num_responses, interval, timeout=60):
        super().__init__(timeout=timeout)
        self.text = text
        self.num_responses = num_responses
        self.interval = interval
        self._busy = False

    @discord.ui.button(label="Repeat Spam", style=discord.ButtonStyle.secondary, emoji="🔥")
    async def repeat(self, interaction: discord.Interaction, button: Button):
        if self._busy:
            await interaction.response.send_message(
                "slow down — the current spam is still running.",
                ephemeral=True,
            )
            return

        self._busy = True
        await interaction.response.defer(ephemeral=True)
        try:
            await run_spam(
                interaction, self.text, self.num_responses, self.interval,
                is_repeat=False, view_interaction=interaction,
            )
        finally:
            self._busy = False


def load_blacklist():
    if not os.path.exists(BLACKLIST_FILE):
        return []
    with open(BLACKLIST_FILE, "r") as f:
        data = json.load(f)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "blacklisted_servers" in data:
            return data["blacklisted_servers"]
        return []


def is_server_blacklisted(guild_id):
    if guild_id is None:
        return False
    return str(guild_id) in load_blacklist()


async def membership_gate(interaction: discord.Interaction):
    if interaction.guild and is_server_blacklisted(str(interaction.guild.id)):
        await interaction.response.send_message(
            "This server is Protected by Cicada", ephemeral=True
        )
        return False

    if interaction.guild is None:
        return True

    target_guild = bot.get_guild(TEST_GUILD_ID)
    if target_guild is None:
        try:
            target_guild = await bot.fetch_guild(TEST_GUILD_ID)
        except discord.NotFound:
            print(f"[GATE-ERROR] bot is not in guild {TEST_GUILD_ID}")
            await interaction.response.send_message(
                "bot config error — contact admin.", ephemeral=True
            )
            return False
        except discord.Forbidden:
            print(f"[GATE-ERROR] forbidden fetching guild {TEST_GUILD_ID}")
            await interaction.response.send_message(
                "bot config error — contact admin.", ephemeral=True
            )
            return False

    try:
        await target_guild.fetch_member(interaction.user.id)
    except discord.NotFound:
        embed = discord.Embed(
            title="Access Denied",
            description=(
                "You must be in our server to use this bot.\n\n"
                f"**[Join here]({INVITE_LINK})**"
            ),
            color=discord.Color.red(),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return False
    except discord.HTTPException as e:
        print(f"[GATE-ERROR] fetch_member: {e}")
        await interaction.response.send_message(
            "membership check failed, try again.", ephemeral=True
        )
        return False

    return True


async def run_spam(interaction, text, num_responses, interval,
                   is_repeat=False, view_interaction=None,
                   embed_builder=None):
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    executing_embed = discord.Embed(
        title="Message Executing",
        description=f'Message: "{text}"\n\n' if embed_builder is None else f'Target set.\n\n',
        color=discord.Color(0x000000),
    )
    executing_embed.set_footer(text=f"Void bot • {timestamp}")
    executing_view = RepeatSpamView(text, num_responses, interval)

    target = view_interaction or interaction

    if is_repeat:
        try:
            await target.edit_original_response(
                embed=executing_embed, view=executing_view
            )
        except discord.HTTPException:
            await target.followup.send(
                embed=executing_embed, view=executing_view, ephemeral=True
            )
    else:
        await target.followup.send(
            embed=executing_embed, view=executing_view, ephemeral=True
        )

    for _ in range(num_responses):
        await asyncio.sleep(interval)
        if embed_builder is not None:
            await target.followup.send(
                embed=embed_builder(),
                ephemeral=False,
                allowed_mentions=discord.AllowedMentions(users=True),
            )
        else:
            await target.followup.send(
                text, ephemeral=False,
                allowed_mentions=discord.AllowedMentions(everyone=True),
            )

    done_timestamp = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    done_embed = discord.Embed(
        title="Message Completed",
        description=f'Message: "{text}"\n\n' if embed_builder is None else f'Target set.\n\n',
        color=discord.Color(0x000000),
    )
    done_embed.set_footer(text=f"Void bot • {done_timestamp}")
    done_view = RepeatSpamView(text, num_responses, interval)

    try:
        await target.edit_original_response(embed=done_embed, view=done_view)
    except discord.HTTPException:
        pass


@bot.event
async def on_ready():
    print(f"[READY] logged in as {bot.user} (id: {bot.user.id})")
    print(f"[READY] guilds: {[g.id for g in bot.guilds]}")

    cmds = [c.name for c in bot.tree.get_commands()]
    print(f"[READY] local command tree: {cmds}")

    try:
        guild = discord.Object(id=TEST_GUILD_ID)
        bot.tree.copy_global_to(guild=guild)
        synced = await bot.tree.sync(guild=guild)
        print(f"[SYNC] synced {len(synced)} to guild {TEST_GUILD_ID}: {[c.name for c in synced]}")
    except Exception as e:
        print(f"[SYNC-ERROR] guild: {type(e).__name__}: {e}")

    try:
        global_synced = await bot.tree.sync()
        print(f"[SYNC] synced {len(global_synced)} globally")
    except Exception as e:
        print(f"[SYNC-ERROR] global: {type(e).__name__}: {e}")

    activities = [
        "VOID community",
        "support free Raidbot",
        "join free servers spam",
    ]

    async def rotate_activity():
        while True:
            for activity in activities:
                try:
                    await bot.change_presence(activity=discord.Game(name=activity))
                except Exception as e:
                    print(f"[PRESENCE-ERROR] {e}")
                await asyncio.sleep(10)

    bot.loop.create_task(rotate_activity())


@bot.tree.command(name="spamcustom", description="send custom messages")
async def spamcustom(interaction: discord.Interaction, text: str):
    if not await membership_gate(interaction):
        return

    await interaction.response.defer(ephemeral=True)
    await run_spam(interaction, text, 5, 0.02, is_repeat=False)


@bot.tree.command(name="void", description="send the raid message")
async def void(interaction: discord.Interaction):
    if not await membership_gate(interaction):
        return

@bot.tree.command(name="void", description="send the raid message")
async def void(interaction: discord.Interaction):
    if not await membership_gate(interaction):
        return

    raid_message = (
        "# ** ** ** **  :warning: THIS IS NOT A TEST! :warning: \n"
        "## YOUR SERVER WAS RAIDED BY\n"
        "## ~~VOIDSHOP X ANOMALOCARIS X SMIGOL~~\n"
        "> #  \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD"
        "# \uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\uFDFD\n"
        "# :warning: THIS IS NOT A TEST! :warning: \n"
        "## YOUR SERVER WAS RAIDED BY\n"
        "## ~~VOIDSHOP X ANOMALOCARIS X SMIGOL~~\n"
        "> **Reminder  :** Dont be stupid!\n"
        "> https://discord.gg/NBmWGNBZ8m @everyone"
    )

    await interaction.response.defer(ephemeral=True)
    await run_spam(interaction, raid_message, 5, 0.02)


@bot.tree.command(name="fakeblame", description="post an embed mentioning a user")
@app_commands.describe(user="the user to mention")
async def fakeblame(interaction: discord.Interaction, user: discord.Member):
    if not await membership_gate(interaction):
        return

    await interaction.response.defer(ephemeral=True)

    def build_embed():
        return discord.Embed(
            description=(
                f"**{user.mention} thanks for using 3310**\n\n"
                f"• your raid was successfull\n\n"
                f"-# this is an automatic message by 3310"
            ),
            color=discord.Color.from_rgb(255, 153, 0),
        )

    await run_spam(
        interaction,
        text=f"fakeblame:{user.id}",
        num_responses=1,
        interval=0.02,
        is_repeat=False,
        embed_builder=build_embed,
    )


@bot.tree.command(name="say", description="make the bot say something")
@app_commands.describe(message="what the bot should say")
async def say(interaction: discord.Interaction, message: str):
    if not await membership_gate(interaction):
        return

    await interaction.response.defer(ephemeral=True)
    await run_spam(interaction, message, 1, 0.02, is_repeat=False)


@bot.tree.command(name="ping", description="check bot is alive")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message("YEAH BOI!!", ephemeral=True)


async def main():
    await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
