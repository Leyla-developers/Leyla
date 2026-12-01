from os import environ

import discord
import wavelink
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from leyla.tools.interactions import send

load_dotenv()

class MusicSelectDropdown(discord.ui.Select):
    def __init__(
        self,
        options: list[discord.SelectOption],
        song_author: str,
        song_name: str,
        player: wavelink.Player,
        dj: discord.Member
    ) -> None:
        super().__init__(
            placeholder="Выберите песню",
            options=options,
            custom_id="music_select_drop"
        )
        self.song_author = song_author
        self.song_name = song_name
        self.dj = dj
        self.player = player

    async def callback(self, interaction: discord.Interaction):
        if self.dj.id == interaction.user.id:
            self.player.play()

class TestMusic(commands.Cog, name="тест музыки", description="Тест новой музыки"):
    COG_EMOJI = "<:leyla_middle_finger:975200963612803174>"

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        # bot.loop в discord.py 2 недоступен до запуска — создаём задачу при загрузке кога
        self.bot.loop.create_task(self.initialize_and_connect_nodes(bot=self.bot))

    async def initialize_and_connect_nodes(self, bot: commands.Bot):
        await bot.wait_until_ready()
        await wavelink.NodePool.create_node(
            bot=bot,
            host=environ.get("LAVA_HOST"),
            port=environ.get("LAVA_PORT"),
            password=environ.get("LAVA_PASS")
        )

    async def play_command_callback(
        self,
        context: discord.Interaction, *,
        track: wavelink.YouTubeMusicTrack | wavelink.YouTubePlaylist | wavelink.YouTubeTrack
    ):
        if not context.guild.voice_client:
            voice_client: wavelink.Player = await context.user.voice.channel.connect(cls=wavelink.Player)
        else:
            voice_client = context.guild.voice_client

        match track:
            case wavelink.YouTubeTrack:
                _options = [discord.SelectOption(label=f"{i.title} - {i.author}") for i in wavelink.YouTubeTrack.search(track)]
            case wavelink.YouTubePlaylist:
                await voice_client.play(track)
            case wavelink.YouTubeMusicTrack:
                _options = [discord.SelectOption(label=f"{i.title} - {i.author}") for i in wavelink.YouTubeMusicTrack.search(track)]

        await send(context, view=...)  # TODO: прототип, view ещё не готов

    @app_commands.command(name="t-play", description="Послушать песенку, там, да..")
    @app_commands.describe(search="Трек")
    @app_commands.guild_only()
    async def music_play_command(self, inter: discord.Interaction, search: str):
        await self.play_command_callback(context=inter, track=search)


async def setup(bot: commands.Bot):
    await bot.add_cog(TestMusic(bot))
