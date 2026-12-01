import asyncio
import math
import os
import re
from contextlib import suppress
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast

import discord
import humanize
from discord import SelectOption, app_commands
from discord.ext import commands
from discord.types.voice import GuildVoiceState, VoiceServerUpdate

import lavalink
from leyla.tools.exceptions import CustomError
from leyla.tools.interactions import send
from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

url_rx = re.compile(r"https?://(?:www\.)?.+")


class LavalinkVoiceClient(discord.VoiceProtocol):
    def __init__(self, client: discord.Client, channel: discord.abc.Connectable) -> None:
        self.client = client
        self.channel = channel

        # lavalink не типизирован — работаем через Any-границу
        client_any: Any = client
        if hasattr(client_any, "lavalink"):
            self.lavalink: Any = client_any.lavalink
        else:
            user = client.user
            # user всегда определён к моменту подключения голоса; 0 — недостижимая ветка
            lavalink_client: Any = lavalink.Client(user.id if user is not None else 0)
            client_any.lavalink = lavalink_client
            lavalink_client.add_node(
                os.environ.get("LAVA_HOST"),
                os.environ.get("LAVA_PORT"),
                os.environ.get("LAVA_PASS"),
                "us",
                "default-node",
            )

            self.lavalink = client_any.lavalink

    async def on_voice_server_update(self, data: VoiceServerUpdate, /) -> None:
        lavalink_data = {"t": "VOICE_SERVER_UPDATE", "d": data}
        await self.lavalink.voice_update_handler(lavalink_data)

    async def on_voice_state_update(self, data: GuildVoiceState, /) -> None:
        lavalink_data = {"t": "VOICE_STATE_UPDATE", "d": data}
        await self.lavalink.voice_update_handler(lavalink_data)

    async def connect(
        self,
        *,
        timeout: float,
        reconnect: bool,
        self_deaf: bool = False,
        self_mute: bool = False,
    ) -> None:
        channel = cast("discord.VoiceChannel | discord.StageChannel", self.channel)
        self.lavalink.player_manager.create(channel.guild.id)
        await channel.guild.change_voice_state(
            channel=channel, self_mute=self_mute, self_deaf=self_deaf
        )

    async def disconnect(self, *, force: bool = False) -> None:
        guild = cast("discord.VoiceChannel | discord.StageChannel", self.channel).guild
        player: Any = self.lavalink.player_manager.get(guild.id)

        if not force and not player.is_connected:
            return

        await guild.change_voice_state(channel=None)

        player.channel_id = None
        self.cleanup()


class MusicButtons(discord.ui.View):
    def __init__(self, player: Any, dj: discord.abc.User) -> None:
        super().__init__()
        self.player = player
        self.dj = dj

    @discord.ui.button(emoji="⏸️")
    async def music_pause(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        if self.player.paused:
            description = "Пауза была убрана. Приятного прослушивания!"
            await self.player.set_pause(False)
        else:
            description = "Плеер поставлен на паузу. Я подожду("
            await self.player.set_pause(True)

        bot = cast("Leyla", inter.client)
        embed = await bot.embeds.simple(
            title="Плеер",
            description=description,
            fields=[{"name": "Действие", "value": "Пауза"}],
        )
        await send(inter, view=embed, ephemeral=True)

    @discord.ui.button(emoji="⏹️")
    async def music_stop(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        if self.player.is_playing:
            self.player.queue.clear()
            await self.player.stop()

            if inter.guild is not None and inter.guild.voice_client is not None:
                await inter.guild.voice_client.disconnect(force=True)
            description = "Плеер остановлен!"
        else:
            description = "Плеер и так не играет сейчас"

        bot = cast("Leyla", inter.client)
        embed = await bot.embeds.simple(
            title="Плеер",
            description=description,
            fields=[{"name": "Действие", "value": "Стоп"}],
        )

        await send(inter, view=embed, ephemeral=True)

    @discord.ui.button(emoji="🔁")
    async def music_repeat(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        if inter.user.id == self.dj.id:
            if not self.player.repeat:
                self.player.set_repeat(True)
                description = "Плеер поставлен на повтор :3"
            else:
                self.player.set_pause(False)
                description = "Плеер убран с повтора!"

            bot = cast("Leyla", inter.client)
            embed = await bot.embeds.simple(
                title="Плеер",
                description=description,
                fields=[{"name": "Действие", "value": "Повтор"}],
            )

            await send(inter, view=embed, ephemeral=True)
        else:
            await send(inter, "Не вы заказывали музыку!", ephemeral=True)

    @discord.ui.button(emoji="🔊")
    async def music_volume(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        view = ForDropdownCallbackViews(inter.user, inter.client)

        bot = cast("Leyla", inter.client)
        embed = await bot.embeds.simple(
            title="Плеер",
            description="Выберите то, какой уровень звука вы хотите указать :р.",
            fields=[{"name": "Действие", "value": "Изменение звука"}],
        )

        for item in view.children:
            embed.add_item(item)

        await send(inter, view=embed, ephemeral=True)

    @discord.ui.button(emoji="🔀")
    async def music_shuffle(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        if len(self.player.queue) <= 1:
            description = "Слишком мало песен в плейлисте."
        else:
            if self.player.shuffle:
                description = "Плейлист и так перемешан"
            else:
                self.player.set_shuffle(True)
                description = "Плейлист перемешан!"

        bot = cast("Leyla", inter.client)
        embed = await bot.embeds.simple(
            title="Плеер",
            description=description,
            fields=[{"name": "Действие", "value": "Перемешка плейлиста"}],
        )

        await send(inter, view=embed, ephemeral=True)

    @discord.ui.button(emoji="➡️")
    async def music_skip(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        bot = cast("Leyla", inter.client)
        embed = await bot.embeds.simple(
            title="Плеер",
            description="Трек пропущен!",
            fields=[{"name": "Действие", "value": "Пропуск трека"}],
        )
        await self.player.skip()
        await send(inter, view=embed, ephemeral=True)


def _is_off_interaction(interaction: discord.Interaction[Any], message_id: int) -> bool:
    """Фильтр для wait_for: нажатие кнопки «Я передумал(-а)» на сообщении выбора."""
    data = interaction.data
    return (
        interaction.type is discord.InteractionType.component
        and (data.get("custom_id") if data is not None else None) == "off"
        and interaction.message is not None
        and interaction.message.id == message_id
    )


class Dropdown(discord.ui.Select[Any]):
    def __init__(
        self,
        query: str,
        bot: Any,
        dj: discord.abc.User,
        select_options: list[SelectOption],
    ) -> None:
        self.dj = dj
        self.bot = bot
        self.query = query
        options = select_options

        super().__init__(
            placeholder="Выберите трек",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="music_dropdown",
        )

    async def callback(self, interaction: discord.Interaction[Any]) -> None:
        await interaction.response.defer()

        if interaction.guild is None:
            return

        if interaction.user.id == self.dj.id:
            player: Any = self.bot.lavalink.player_manager.get(interaction.guild.id)
            results: Any = await player.node.get_tracks(self.query)
            track = next(
                i
                for i in results["tracks"]
                if self.values[0]
                == "{author} - {title}".format(
                    author=i["info"]["author"], title=i["info"]["title"]
                )
            )
            player.add(requester=interaction.user.id, track=track)

            # green = ':green_square:'
            # black = ':black_large_square:'
            # percent = round(player.)

            embed = await self.bot.embeds.simple(
                title=f"Трек: {track['info']['title']}",
                url=track["info"]["uri"],
                description=f"Длительность: {humanize.naturaldelta(timedelta(milliseconds=track['info']['length']))}",
                fields=[{"name": "Автор", "value": track["info"]["author"]}],
                thumbnail=f"https://i.ytimg.com/vi/{track['info']['identifier']}/maxresdefault.jpg",
            )

            for item in MusicButtons(player, interaction.user).children:
                embed.add_item(item)

            await interaction.edit_original_response(view=embed)

            if not player.is_playing:
                await player.play()
        else:
            await send(interaction, "Не вы заказывали музыку!", ephemeral=True)


class VolumeDropdown(discord.ui.Select[Any]):
    def __init__(self, dj: discord.abc.User, bot: Any) -> None:
        self.bot = bot
        self.dj = dj
        options = [
            SelectOption(
                label="Низко", description="Установить громкость звука на 100"
            ),
            SelectOption(
                label="Средне", description="Установить громкость звука на 300"
            ),
            SelectOption(
                label="Высоко", description="Установить громкость звука на 600"
            ),
        ]

        super().__init__(
            placeholder="Выберите громкость",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="music_volume_dropdown",
        )

    async def callback(self, interaction: discord.Interaction[Any]) -> None:
        await interaction.response.defer()

        if interaction.guild is None:
            return

        if interaction.user.id == self.dj.id:
            player: Any = self.bot.lavalink.player_manager.get(interaction.guild.id)

            match self.values[0].lower():
                case "низко":
                    await player.set_volume(100)
                case "средне":
                    await player.set_volume(300)
                case "высоко":
                    await player.set_volume(600)
                case _:
                    pass

            await send(
                interaction,
                f"Громкость установлена на уровне **{self.values[0].title()}**",
                ephemeral=True,
            )
        else:
            await send(interaction, "Не вы заказывали музыку!", ephemeral=True)


class Views(discord.ui.View):
    def __init__(
        self,
        query: str,
        bot: Any,
        dj: discord.abc.User,
        options: list[SelectOption],
    ) -> None:
        super().__init__()
        self.add_item(Dropdown(query, bot, dj, options))
        self.add_item(
            discord.ui.Button(
                label="Я передумал(-а)", custom_id="off", style=discord.ButtonStyle.red
            )
        )


class ForDropdownCallbackViews(discord.ui.View):
    def __init__(self, dj: discord.abc.User, bot: Any) -> None:
        super().__init__()
        self.add_item(VolumeDropdown(dj, bot))


class Music(
    commands.Cog, name="музыка", description="Всякие команды по музыке и... И всё."
):
    COG_EMOJI = "🎵"

    def __init__(self, bot: Any) -> None:
        self.bot = bot

        if not hasattr(bot, "lavalink"):
            lavalink_client: Any = lavalink.Client(self.bot.user.id)
            self.bot.lavalink = lavalink_client
            lavalink_client.add_node(
                os.environ.get("LAVA_HOST"),
                os.environ.get("LAVA_PORT"),
                os.environ.get("LAVA_PASS"),
                "us",
                "default-node",
            )
            cast("Any", lavalink.add_event_hook)(self.track_hook)

    async def cog_unload(self) -> None:
        self.bot.lavalink._event_hooks.clear()

    async def ensure_voice(self, inter: discord.Interaction[Any]) -> None:
        # Раньше вызывалось из cog_before_invoke; у слэш-команд такого хука нет,
        # поэтому каждая команда вызывает проверку сама
        if inter.guild is None:
            return

        player: Any = self.bot.lavalink.player_manager.create(inter.guild.id)
        should_connect = inter.command is not None and inter.command.name in ("play",)

        member = inter.user
        if not isinstance(member, discord.Member):
            raise CustomError("Сначала войди в ме... В голосовой канал!")

        voice = member.voice
        if voice is None or voice.channel is None:
            raise CustomError("Сначала войди в ме... В голосовой канал!")
        channel = voice.channel

        if not player.is_connected:
            if not should_connect:
                raise CustomError("Не подключено ничего")

            me = inter.guild.me
            if inter.channel is None:
                return

            permissions = channel.permissions_for(me)

            if not permissions.connect or not permissions.speak:
                raise app_commands.BotMissingPermissions(["connect"])

            player.store("channel", inter.channel.id)

            with suppress(Exception):
                await channel.connect(cls=LavalinkVoiceClient)

        else:
            if int(player.channel_id) != channel.id:
                raise CustomError("Вам нужно зайти в мой голосовой канал!")

    async def track_hook(self, event: Any) -> None:
        queue_end_event: Any = lavalink.events.QueueEndEvent
        if isinstance(event, queue_end_event):
            guild_id = int(event.player.guild_id)
            guild = self.bot.get_guild(guild_id)
            await guild.voice_client.disconnect(force=True)

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        state: Any = self.bot.lavalink.player_manager.get(member.guild.id)

        if state:
            with suppress(Exception):
                channel = self.bot.get_channel(int(state.channel_id))
                if len(channel.members) == 1:
                    player: Any = self.bot.lavalink.player_manager.get(member.guild.id)
                    vc = LavalinkVoiceClient(self.bot, channel)
                    player.queue.clear()
                    await player.stop()
                    await vc.disconnect(force=True)

    @app_commands.command(
        name="play", description="Спою... Точнее, включу песню, которую вы попросите :р"
    )
    @app_commands.describe(query="Название песни или ссылка")
    @app_commands.guild_only()
    async def music_play(self, inter: discord.Interaction[Any], query: str) -> None:
        # Поиск трека может занять больше 3 секунд — откладываем ответ
        await inter.response.defer()
        await self.ensure_voice(inter)

        if inter.guild is None:
            return

        player: Any = self.bot.lavalink.player_manager.get(inter.guild.id)
        query = query.strip("<>")
        pattern = r"^((?:https?:)?\/\/)?((?:www|m)\.)?((?:youtube(-nocookie)?\.com|youtu.be))(\/(?:[\w\-]+\?v=|embed\/|v\/)?)([\w\-]+)(\S+)?$"

        if not url_rx.match(query):
            query = f"ytmsearch:{query}"

        results: Any = await player.node.get_tracks(query)

        if not results or not results["tracks"]:
            await send(inter, "Я ничего не нашла(")
            return
        else:
            if results["loadType"] == "PLAYLIST_LOADED":
                tracks = results["tracks"]

                for track in tracks:
                    player.add(requester=inter.user.id, track=track)

                await send(
                    inter,
                    f"Плейлист **{results['playlistInfo']['name']}** добавлен в очередь\nКоличество песен: **{len(tracks)}**",
                    view=MusicButtons(player, inter.user),
                )

                if not player.is_playing:
                    await player.play()

            elif re.match(pattern, query):
                track = results["tracks"][0]
                player.add(requester=inter.user.id, track=track)

                await send(
                    inter,
                    f"Трек **{track['info']['author']} - {track['info']['title']}** добавлен в очередь",
                    view=MusicButtons(player, inter.user),
                )

                if not player.is_playing:
                    await player.play()
            else:
                data: list[SelectOption] = []
                songs_list = [
                    f"{i['info']['author']} - {i['info']['title']}"
                    for i in results["tracks"]
                ]

                for i in list(dict.fromkeys(songs_list)):
                    data.append(
                        SelectOption(label=f"{i[:50]}..." if len(i) > 50 else i)
                    )

                components = Views(query, self.bot, inter.user, data[:25])
                message = await inter.followup.send(
                    view=ui_message(view=components), wait=True
                )

                def check(interaction: discord.Interaction[Any]) -> bool:
                    return _is_off_interaction(interaction, message.id)

                try:
                    # В discord.py нет события button_click — ждём нажатие кнопки через событие interaction
                    off_inter: Any = await self.bot.wait_for(
                        "interaction",
                        check=check,
                        timeout=25,
                    )

                    if not off_inter.response.is_done():
                        await off_inter.response.defer()

                    if not player.is_playing and inter.guild.voice_client is not None:
                        await inter.guild.voice_client.disconnect(force=True)
                    await message.edit(
                        view=ui_message(f"{inter.user.mention} отказался(-ась) включать трек")
                    )
                except asyncio.TimeoutError:
                    with suppress(AttributeError):
                        select = components.children[0]
                        if not player.is_playing and isinstance(
                            select, discord.ui.Select
                        ):
                            select.disabled = True
                            select.placeholder = "Время вышло, трек не был выбран."
                            components.remove_item(components.children[-1])

                            await message.edit(view=ui_message(view=components))

    @app_commands.command(name="queue", description="Вывод очереди песен")
    @app_commands.describe(page="Страница")
    @app_commands.guild_only()
    async def music_queue(self, inter: discord.Interaction[Any], page: int = 1) -> None:
        await self.ensure_voice(inter)

        if inter.guild is None:
            return

        player: Any = self.bot.lavalink.player_manager.get(inter.guild.id)
        items_per_page = 10
        pages = math.ceil(len(player.queue) / items_per_page)

        start = (page - 1) * items_per_page
        end = start + items_per_page

        queue_list = ""

        for i, j in enumerate(player.queue[start:end], start=start):
            queue_list += f"[{i + 1} | {j.author} - {j.title} | {humanize.naturaldelta(timedelta(milliseconds=j.duration))}]({j.uri})\n"

        embed = await self.bot.embeds.simple(
            title=f"Очередь песен — {len(player.queue)}",
            description=queue_list if player.queue else "В очереди нет песен, *буп*",
            footer={
                "text": f"Страница: {page}/{pages}",
                "icon_url": inter.user.display_avatar.url,
            },
        )
        await send(inter, view=embed)

    @app_commands.command(
        name="current", description="Показать, какая играет сейчас песня"
    )
    @app_commands.guild_only()
    async def music_current(self, inter: discord.Interaction[Any]) -> None:
        await self.ensure_voice(inter)

        if inter.guild is None:
            return

        song: Any = self.bot.lavalink.player_manager.get(inter.guild.id).current
        embed = await self.bot.embeds.simple(
            title=song.title,
            url=song.uri,
            description=f"Длительность: {humanize.naturaldelta(timedelta(milliseconds=song.duration))} | Автор: {song.author}",
        )
        await send(inter, view=embed)


async def setup(bot: Any) -> None:
    await bot.add_cog(Music(bot))
