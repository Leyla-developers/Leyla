from __future__ import annotations

import random
from collections.abc import Iterator
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Markov(commands.Cog):

    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    def generate(self, words: list[str]) -> Iterator[tuple[str, str]]:
        for i in range(len(words) - 1):
            yield (words[i], words[i + 1])

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.guild is None:
            return

        markov = self.bot.config.db.guilds.markov
        if await markov.count_documents({"_id": message.guild.id}) == 0:
            return
        else:
            if message.author.bot:
                return

            data = await markov.find_one({"_id": message.guild.id})
            channel_id = data.get("channel") if data is not None else None
            if not isinstance(channel_id, int) or channel_id != message.channel.id:
                return

            words: list[str] = [
                msg.content
                async for msg in random.choice(message.guild.text_channels).history()
                if not msg.author.bot and self.bot.uptime.timestamp() < message.created_at.timestamp()
            ]

            word_dict: dict[str, list[str]] = {}
            for word_1, word_2 in self.generate(words):
                if word_1 in word_dict:
                    word_dict[word_1].append(word_2)
                else:
                    word_dict[word_1] = [word_2]

            first_word = random.choice(words)
            n_words = 30
            chain = [first_word]

            for _ in range(n_words):
                if len(''.join(chain)) <= 200:
                    chain.append(random.choice(word_dict[chain[-1]]))

            channel = self.bot.get_channel(channel_id)
            if isinstance(channel, discord.abc.Messageable):
                await channel.send(view=ui_message(' '.join(chain)))


async def setup(bot: Leyla) -> None:
    await bot.add_cog(Markov(bot))
