import os
import re
import math
import asyncio
from datetime import timedelta
from contextlib import suppress

import discord
import lavalink
import humanize
from discord import SelectOption, app_commands
from discord.ext import commands

from Tools.exceptions import CustomError
from Tools.interactions import send

url_rx = re.compile(r'https?://(?:www\.)?.+')

class LavalinkVoiceClient(discord.VoiceProtocol):
    def __init__(self, client: discord.Client, channel: discord.abc.Connectable):
        self.client = client
        self.channel = channel

        if hasattr(self.client, 'lavalink'):
            self.lavalink = self.client.lavalink
        else:
            self.client.lavalink = lavalink.Client(client.user.id)
            self.client.lavalink.add_node(
                os.environ.get('LAVA_HOST'),
                os.environ.get('LAVA_PORT'),
                os.environ.get('LAVA_PASS'),
                'us',
                'default-node'
            )

            self.lavalink = self.client.lavalink

    async def on_voice_server_update(self, data):
        lavalink_data = {
            't': 'VOICE_SERVER_UPDATE',
            'd': data
        }
        await self.lavalink.voice_update_handler(lavalink_data)

    async def on_voice_state_update(self, data):
        lavalink_data = {
            't': 'VOICE_STATE_UPDATE',
            'd': data
        }
        await self.lavalink.voice_update_handler(lavalink_data)

    async def connect(
        self, *,
        timeout: float,
        reconnect: bool,
        self_deaf: bool = False,
        self_mute: bool = False
    ) -> None:
        self.lavalink.player_manager.create(self.channel.guild.id)
        await self.channel.guild.change_voice_state(channel=self.channel, self_mute=self_mute, self_deaf=self_deaf)

    async def disconnect(self, *, force: bool = False) -> None:
        player = self.lavalink.player_manager.get(self.channel.guild.id)

        if not force and not player.is_connected:
            return

        await self.channel.guild.change_voice_state(channel=None)

        player.channel_id = None
        self.cleanup()


class MusicButtons(discord.ui.View):

    def __init__(self, player, dj):
        super().__init__()
        self.player = player
        self.dj = dj

    @discord.ui.button(emoji="⏸️")
    async def music_pause(self, inter: discord.Interaction, button: discord.ui.Button):
        embed = await inter.client.embeds.simple(title='Плеер', fields=[{"name": "Действие", "value": "Пауза"}])
        if self.player.paused:
            embed.description = "Пауза была убрана. Приятного прослушивания!"
            await self.player.set_pause(False)
        else:
            embed.description = "Плеер поставлен на паузу. Я подожду("
            await self.player.set_pause(True)

        await send(inter, embed=embed, ephemeral=True)

    @discord.ui.button(emoji="⏹️")
    async def music_stop(self, inter: discord.Interaction, button: discord.ui.Button):
        embed = await inter.client.embeds.simple(title='Плеер', fields=[{"name": "Действие", "value": "Стоп"}])

        if self.player.is_playing:
            self.player.queue.clear()
            await self.player.stop()

            if inter.guild.voice_client:
                await inter.guild.voice_client.disconnect(force=True)
            embed.description = "Плеер остановлен!"
        else:
            embed.description = "Плеер и так не играет сейчас"

        await send(inter, embed=embed, ephemeral=True)

    @discord.ui.button(emoji="🔁")
    async def music_repeat(self, inter: discord.Interaction, button: discord.ui.Button):
        embed = await inter.client.embeds.simple(title='Плеер', fields=[{"name": "Действие", "value": "Повтор"}])

        if inter.user.id == self.dj.id:
            if not self.player.repeat:
                self.player.set_repeat(True)
                embed.description = "Плеер поставлен на повтор :3"
            else:
                self.player.set_pause(False)
                embed.description = "Плеер убран с повтора!"

            await send(inter, embed=embed, ephemeral=True)
        else:
            await send(inter, 'Не вы заказывали музыку!', ephemeral=True)

    @discord.ui.button(emoji='🔊')
    async def music_volume(self, inter: discord.Interaction, button: discord.ui.Button):
        embed = await inter.client.embeds.simple(title='Плеер', fields=[{"name": "Действие", "value": "Изменение звука"}])
        view = ForDropdownCallbackViews(inter.user, inter.client)
        embed.description = "Выберите то, какой уровень звука вы хотите указать :р."

        await send(inter, embed=embed, view=view, ephemeral=True)

    @discord.ui.button(emoji="🔀")
    async def music_shuffle(self, inter: discord.Interaction, button: discord.ui.Button):
        embed = await inter.client.embeds.simple(title='Плеер',
                                             fields=[{"name": "Действие", "value": "Перемешка плейлиста"}])
        if len(self.player.queue) <= 1:
            embed.description = "Слишком мало песен в плейлисте."
        else:
            if self.player.shuffle:
                embed.description = "Плейлист и так перемешан"
            else:
                self.player.set_shuffle(True)
                embed.description = "Плейлист перемешан!"

        await send(inter, embed=embed, ephemeral=True)

    @discord.ui.button(emoji="➡️")
    async def music_skip(self, inter: discord.Interaction, button: discord.ui.Button):
        embed = await inter.client.embeds.simple(
            title='Плеер',
            description="Трек пропущен!",
            fields=[{"name": "Действие", "value": "Пропуск трека"}]
        )
        await self.player.skip()
        await send(inter, embed=embed, ephemeral=True)

class Dropdown(discord.ui.Select):
    def __init__(self, query, bot, dj, select_options):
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

    async def callback(self, inter: discord.Interaction):
        await inter.response.defer()

        if inter.user.id == self.dj.id:
            player = self.bot.lavalink.player_manager.get(inter.guild.id)
            results = await player.node.get_tracks(self.query)
            track = [i for i in results['tracks'] if
                     self.values[0] == "{author} - {title}".format(author=i['info']['author'],
                                                                   title=i['info']['title'])][0]
            player.add(requester=inter.user.id, track=track)

            # green = ':green_square:'
            # black = ':black_large_square:'
            # percent = round(player.)

            embed = await self.bot.embeds.simple(
                title=f'Трек: {track["info"]["title"]}',
                url=track["info"]["uri"],
                description=f'Длительность: {humanize.naturaldelta(timedelta(milliseconds=track["info"]["length"]))}',
                fields=[{"name": "Автор", "value": track['info']['author']}],
                thumbnail=f'https://i.ytimg.com/vi/{track["info"]["identifier"]}/maxresdefault.jpg'
            )

            await inter.edit_original_response(embed=embed, view=MusicButtons(player, inter.user))

            if not player.is_playing:
                await player.play()
        else:
            await send(inter, 'Не вы заказывали музыку!', ephemeral=True)


class VolumeDropdown(discord.ui.Select):
    def __init__(self, dj, bot):
        self.bot = bot
        self.dj = dj
        options = [
            SelectOption(label="Низко", description="Установить громкость звука на 100"),
            SelectOption(label="Средне", description="Установить громкость звука на 300"),
            SelectOption(label="Высоко", description="Установить громкость звука на 600")
        ]

        super().__init__(
            placeholder="Выберите громкость",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="music_volume_dropdown"
        )

    async def callback(self, inter: discord.Interaction):
        await inter.response.defer()

        if inter.user.id == self.dj.id:
            player = self.bot.lavalink.player_manager.get(inter.guild.id)

            match self.values[0].lower():
                case 'низко':
                    await player.set_volume(100)
                case 'средне':
                    await player.set_volume(300)
                case 'высоко':
                    await player.set_volume(600)

            await send(inter, f'Громкость установлена на уровне **{self.values[0].title()}**', ephemeral=True)
        else:
            await send(inter, 'Не вы заказывали музыку!', ephemeral=True)


class Views(discord.ui.View):

    def __init__(self, query, bot, dj, options):
        super().__init__()
        self.add_item(Dropdown(query, bot, dj, options))
        self.add_item(discord.ui.Button(label='Я передумал(-а)', custom_id='off', style=discord.ButtonStyle.red))


class ForDropdownCallbackViews(discord.ui.View):

    def __init__(self, dj, bot):
        super().__init__()
        self.add_item(VolumeDropdown(dj, bot))


class Music(commands.Cog, name="музыка", description="Всякие команды по музыке и... И всё."):

    COG_EMOJI = '🎵'

    def __init__(self, bot):
        self.bot = bot

        if not hasattr(bot, 'lavalink'):
            self.bot.lavalink = lavalink.Client(self.bot.user.id)
            self.bot.lavalink.add_node(
                os.environ.get('LAVA_HOST'),
                os.environ.get('LAVA_PORT'),
                os.environ.get('LAVA_PASS'),
                'us',
                'default-node'
            )
            lavalink.add_event_hook(self.track_hook)

    async def cog_unload(self):
        self.bot.lavalink._event_hooks.clear()

    async def ensure_voice(self, inter: discord.Interaction):
        # Раньше вызывалось из cog_before_invoke; у слэш-команд такого хука нет,
        # поэтому каждая команда вызывает проверку сама
        player = self.bot.lavalink.player_manager.create(inter.guild.id)
        should_connect = inter.command.name in ('play',)

        if not inter.user.voice or not inter.user.voice.channel:
            raise CustomError('Сначала войди в ме... В голосовой канал!')

        if not player.is_connected:
            if not should_connect:
                raise CustomError('Не подключено ничего')

            permissions = inter.user.voice.channel.permissions_for(inter.guild.me)

            if not permissions.connect or not permissions.speak:
                raise app_commands.BotMissingPermissions(['connect'])

            player.store('channel', inter.channel.id)

            with suppress(Exception):
                await inter.user.voice.channel.connect(cls=LavalinkVoiceClient)

        else:
            if int(player.channel_id) != inter.user.voice.channel.id:
                raise CustomError('Вам нужно зайти в мой голосовой канал!')

    async def track_hook(self, event):
        if isinstance(event, lavalink.events.QueueEndEvent):
            guild_id = int(event.player.guild_id)
            guild = self.bot.get_guild(guild_id)
            await guild.voice_client.disconnect(force=True)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        state = self.bot.lavalink.player_manager.get(member.guild.id)

        if state:
            with suppress(Exception):
                channel = self.bot.get_channel(int(state.channel_id))
                if len(channel.members) == 1:
                    player = self.bot.lavalink.player_manager.get(member.guild.id)
                    vc = LavalinkVoiceClient(self.bot, channel)
                    player.queue.clear()
                    await player.stop()
                    await vc.disconnect(force=True)

    @app_commands.command(name='play', description="Спою... Точнее, включу песню, которую вы попросите :р")
    @app_commands.describe(query="Название песни или ссылка")
    @app_commands.guild_only()
    async def music_play(self, inter: discord.Interaction, query: str):
        # Поиск трека может занять больше 3 секунд — откладываем ответ
        await inter.response.defer()
        await self.ensure_voice(inter)
        player = self.bot.lavalink.player_manager.get(inter.guild.id)
        query = query.strip('<>')
        pattern = r'^((?:https?:)?\/\/)?((?:www|m)\.)?((?:youtube(-nocookie)?\.com|youtu.be))(\/(?:[\w\-]+\?v=|embed\/|v\/)?)([\w\-]+)(\S+)?$'

        if not url_rx.match(query):
            query = f'ytmsearch:{query}'

        results = await player.node.get_tracks(query)

        if not results or not results['tracks']:
            return await send(inter, 'Я ничего не нашла(')
        else:
            if results['loadType'] == 'PLAYLIST_LOADED':
                tracks = results['tracks']

                for track in tracks:
                    player.add(requester=inter.user.id, track=track)

                await send(inter, f'Плейлист **{results["playlistInfo"]["name"]}** добавлен в очередь\nКоличество песен: **{len(tracks)}**', view=MusicButtons(player, inter.user))

                if not player.is_playing:
                    await player.play()

            elif re.match(pattern, query):
                track = results['tracks'][0]
                player.add(requester=inter.user.id, track=track)

                await send(inter, f'Трек **{track["info"]["author"]} - {track["info"]["title"]}** добавлен в очередь', view=MusicButtons(player, inter.user))

                if not player.is_playing:
                    await player.play()
            else:
                data = []
                songs_list = [f"{i['info']['author']} - {i['info']['title']}" for i in results['tracks']]

                for i in list(dict.fromkeys(songs_list)):
                    data.append(SelectOption(label=f"{i[:50]}..." if len(i) > 50 else i))

                components = Views(query, self.bot, inter.user, data[:25])
                message = await inter.followup.send(view=components, wait=True)

                try:
                    # В discord.py нет события button_click — ждём нажатие кнопки через событие interaction
                    off_inter = await self.bot.wait_for(
                        'interaction',
                        check=lambda x: x.type is discord.InteractionType.component and (x.data or {}).get('custom_id') == 'off' and x.message is not None and x.message.id == message.id,
                        timeout=25
                    )

                    if not off_inter.response.is_done():
                        await off_inter.response.defer()

                    if not player.is_playing:
                        await inter.guild.voice_client.disconnect(force=True)
                    await message.edit(content=f'{inter.user.mention} отказался(-ась) включать трек', view=None)
                except asyncio.TimeoutError:
                    with suppress(AttributeError):
                        if not player.is_playing:
                            components.children[0].disabled = True
                            components.children[0].placeholder = 'Время вышло, трек не был выбран.'
                            components.children[-1].view.remove_item(components.children[-1])

                            await message.edit(view=components)


    @app_commands.command(name='queue', description="Вывод очереди песен")
    @app_commands.describe(page="Страница")
    @app_commands.guild_only()
    async def music_queue(self, inter: discord.Interaction, page: int = 1):
        await self.ensure_voice(inter)
        player = self.bot.lavalink.player_manager.get(inter.guild.id)
        items_per_page = 10
        pages = math.ceil(len(player.queue) / items_per_page)

        start = (page - 1) * items_per_page
        end = start + items_per_page

        queue_list = ''

        for i, j in enumerate(player.queue[start:end], start=start):
            queue_list += f'[{i + 1} | {j.author} - {j.title} | {humanize.naturaldelta(timedelta(milliseconds=j.duration))}]({j.uri})\n'

        embed = await self.bot.embeds.simple(
            title=f"Очередь песен — {len(player.queue)}",
            description=queue_list if player.queue else "В очереди нет песен, *буп*",
            footer={"text": f"Страница: {page}/{pages}", "icon_url": inter.user.display_avatar.url}
        )
        await send(inter, embed=embed)

    @app_commands.command(name='current', description="Показать, какая играет сейчас песня")
    @app_commands.guild_only()
    async def music_current(self, inter: discord.Interaction):
        await self.ensure_voice(inter)
        song = self.bot.lavalink.player_manager.get(inter.guild.id).current
        embed = await self.bot.embeds.simple(
            title=song.title,
            url=song.uri,
            description=f'Длительность: {humanize.naturaldelta(timedelta(milliseconds=song.duration))} | Автор: {song.author}'
        )
        await send(inter, embed=embed)


async def setup(bot):
    await bot.add_cog(Music(bot))
