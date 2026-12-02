from datetime import datetime, timedelta
from random import choice, randint
from typing import Any

import discord
from discord import app_commands
from discord.ext import commands

from leyla.services.database import Document
from leyla.tools.exceptions import CustomError
from leyla.tools.interactions import send


def _int_field(doc: Document | None, key: str) -> int:
    """Числовое поле документа (значения экономики пишет сам бот — там всегда int)."""
    value = doc.get(key) if doc is not None else None
    return value if isinstance(value, int) else 0


def _datetime_field(doc: Document | None, key: str) -> datetime | None:
    """Поле-время документа, хранящееся BSON-датой."""
    value = doc.get(key) if doc is not None else None
    return value if isinstance(value, datetime) else None


class Economy(
    commands.Cog,
    name="экономика",
    description="Типа экономист, типа богатые. Все дела там, да)0 (Этот модуль в глубокой разработке)",
):
    COG_EMOJI = "💰"
    hidden = True

    def __init__(self, bot: Any) -> None:
        self.bot = bot
        self.emoji = "💸"

    @app_commands.command(name="work", description="Работа застанет вас даже здесь!")
    async def economy_work(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return

        db = self.bot.config.db.economy.economic
        works = {
            "Грузчик": 1500,
            "Учитель": 500,
            "Разработчик": 2000,
            "Художник": 1750,
            "Дворник": 200,
            "Врач": 1800,
            "Строитель": 2100,
            "Мед. сестра": 500,
            "Лесник": 2000,
        }
        work = choice(list(works))
        embed = await self.bot.embeds.simple(
            title="Работы (Экономика)",
            fields=[
                {"name": "Профессия", "value": work},
                {"name": "Сколько заработали", "value": str(works[work]) + self.emoji},
            ],
        )
        query = {"guild": inter.guild.id, "member": inter.user.id}
        if await db.count_documents(query) == 0:
            await db.insert_one(
                {
                    "guild": inter.guild.id,
                    "member": inter.user.id,
                    "money": works[work],
                    "bank": 0,
                    "work_timeout": datetime.now(),
                }
            )
        else:
            data = await db.find_one(query)
            time_data = await db.find_one(
                {
                    "guild": inter.guild.id,
                    "member": inter.user.id,
                    "work_timeout": {"$gte": datetime.now() - timedelta(hours=10)},
                }
            )

            if not time_data:
                await db.update_one(
                    query,
                    {
                        "$set": {
                            "money": _int_field(data, "money") + works[work],
                            "work_timeout": datetime.now(),
                        }
                    },
                )
            else:
                work_timeout = _datetime_field(data, "work_timeout") or (
                    datetime.now() - timedelta(hours=10)
                )
                raise CustomError(
                    f"Ээ... Время ещё не пришло! Приходите чуть позже, пожалуйста. Вам нужно ждать до <t:{round((work_timeout + timedelta(hours=10)).timestamp())}:D>"
                )

        await send(inter, view=embed)

    @app_commands.command(name="daily", description="Просто так получить 1500 💸!")
    async def economy_daily(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return

        db = self.bot.config.db.economy.economic
        embed = await self.bot.embeds.simple(
            title="Работы (Экономика)", description="Ваши **1500** монет были выданы!"
        )

        query = {"guild": inter.guild.id, "member": inter.user.id}
        if await db.count_documents(query) == 0:
            await db.insert_one(
                {
                    "guild": inter.guild.id,
                    "member": inter.user.id,
                    "money": 1500,
                    "bank": 0,
                    "daily": datetime.now(),
                }
            )
        else:
            data = await db.find_one(query)
            time_data = await db.find_one(
                {
                    "guild": inter.guild.id,
                    "member": inter.user.id,
                    "daily": {"$gte": datetime.now() - timedelta(hours=24)},
                }
            )

            if not time_data:
                await db.update_one(
                    query,
                    {
                        "$set": {
                            "money": _int_field(data, "money") + 1500,
                            "daily": datetime.now(),
                        }
                    },
                )
            else:
                daily = _datetime_field(data, "daily") or (datetime.now() - timedelta(hours=24))
                raise CustomError(
                    f"Ээ... Время ещё не пришло! Приходите чуть позже, пожалуйста. Вам нужно ждать до <t:{round((daily + timedelta(hours=24)).timestamp())}:D>"
                )

        await send(inter, view=embed)

    @app_commands.command(name="balance", description="Вывод баланса пользователя")
    async def economy_balance(
        self, inter: discord.Interaction[Any], user: discord.User | discord.Member | None = None
    ) -> None:
        if inter.guild is None:
            return

        user = user if user else inter.user
        db = self.bot.config.db.economy.economic
        query = {"guild": inter.guild.id, "member": user.id}
        if await db.count_documents(query) == 0:
            raise CustomError("У него(-её) совсем пустой кошелёк(")
        else:
            data = await db.find_one(query)

        money, bank = _int_field(data, "money"), _int_field(data, "bank")
        embed = await self.bot.embeds.simple(
            title=f"Баланс {user.name}",
            description=f"В кошельке: **{money}** {self.emoji}\nВ банке: **{bank}** {self.emoji}\nСуммарно: **{money + bank}** {self.emoji}",
        )
        await send(inter, view=embed)

    @app_commands.command(name="deposit", description="Положить все деньги в банк")
    async def economy_deposit(
        self, inter: discord.Interaction[Any], number: int | None = None
    ) -> None:
        if inter.guild is None:
            return

        db = self.bot.config.db.economy.economic
        query = {"guild": inter.guild.id, "member": inter.user.id}

        if await db.count_documents(query) == 0:
            raise CustomError("У вас и так нет денег, что вы хотите положить в банк?)")
        else:
            data = await db.find_one(query)
            money, bank = _int_field(data, "money"), _int_field(data, "bank")

            if money <= 0:
                raise CustomError("У тебя нет денег!")

            number = number if number else money

            if money < number:
                raise CustomError("У тебя нет столько денег, милый.")
            else:
                await db.update_one(
                    query,
                    {
                        "$set": {
                            "money": money - number,
                            "bank": bank + money,
                        }
                    },
                )
                await send(
                    inter,
                    "Ваши деньги были положены в банк! Теперь они в целости и сохранности! uwu",
                )

    @app_commands.command(name="withdraw", description="Положить все деньги в банк")
    async def economy_withdraw(
        self, inter: discord.Interaction[Any], number: int | None = None
    ) -> None:
        if inter.guild is None:
            return

        db = self.bot.config.db.economy.economic
        query = {"guild": inter.guild.id, "member": inter.user.id}

        if await db.count_documents(query) == 0:
            raise CustomError("У вас и так нет денег, что вы хотите положить в банк?)")
        else:
            data = await db.find_one(query)
            money, bank = _int_field(data, "money"), _int_field(data, "bank")

            if bank <= 0:
                raise CustomError("У вас нулевой банковский счёт!")

            number = number if number else bank

            if bank < number:
                raise CustomError("У тебя нет столько денег в банке, милый.")
            else:
                await db.update_one(
                    query,
                    {
                        "$set": {
                            "money": money + number,
                            "bank": bank - number,
                        }
                    },
                )
                await send(inter, "Деньги были положены на Ваш личный счёт!")

    @app_commands.command(
        name="rob",
        description="Ограбить другого участника. Ай-ай-ай, нельзя так! Напишу в полицию! Наверное.",
    )
    async def economy_rob(self, inter: discord.Interaction[Any], member: discord.Member) -> None:
        if inter.guild is None:
            return

        db = self.bot.config.db.economy.economic
        query = {"guild": inter.guild.id, "member": inter.user.id}

        if (
            await db.count_documents({"guild": inter.guild.id, "member": member.id})
            == 0
        ):
            raise CustomError("Да эта бедняжка и так на мели(")
        elif await db.count_documents(query) == 0:
            await db.insert_one(
                {
                    "guild": inter.guild.id,
                    "member": inter.user.id,
                    "money": 0,
                    "bank": 0,
                }
            )
        else:
            data = await db.find_one({"guild": inter.guild.id, "member": member.id})
            robber = await db.find_one(query)
            money = _int_field(data, "money")

            if money < 0:
                raise CustomError(
                    "У него(её) нет денег на личном счету, возможно всё в банке или пропил(а) всё"
                )
            else:
                robbed = randint(1, money)
                time_data = await db.find_one(
                    {
                        "guild": inter.guild.id,
                        "member": inter.user.id,
                        "rob_time": {"$gte": datetime.now() - timedelta(hours=5)},
                    }
                )

                if not time_data:
                    if robbed > 999:
                        raise CustomError(
                            "Более чем 999 украсть нельзя. Возвращайтесь в следующий раз u-u."
                        )
                    elif robbed > money:
                        raise CustomError(
                            "Вы попытались выкрасть слишком много, так что, возвращайтесь в следующий раз)"
                        )
                    else:
                        await db.update_one(
                            {"guild": inter.guild.id, "member": member.id},
                            {"$set": {"money": money - robbed}},
                        )
                        await db.update_one(
                            query,
                            {
                                "$set": {
                                    "money": robbed + _int_field(robber, "money"),
                                    "rob_time": datetime.now(),
                                }
                            },
                        )
                        await send(
                            inter,
                            f"Вы ограбили **{member.name}** на **{robbed}** 💰. Зачем?",
                        )
                else:
                    rob_time = _datetime_field(robber, "rob_time") or (
                        datetime.now() - timedelta(hours=5)
                    )
                    raise CustomError(
                        f"Ээ... Время ещё не пришло! Приходите чуть позже, пожалуйста. Вам нужно ждать до <t:{round((rob_time + timedelta(hours=5)).timestamp())}:D>"
                    )

    """@commands.command(name='shop', description='Магазин. Просто магазин')
    async def economy_shop(self, ctx):
        db = self.bot.config.db.economy.economic
        if await db.count_documents({"shop_guild": ctx.guild.id}) == 0:
            raise CustomError("Магазин пустой.")
        else:
            data = [i async for i in db.find({"shop_guild": ctx.guild.id})]
            description = ''
            for i, j in enumerate(data):
                # description += f'{i} - {j}'
                description += f'{i+1} | {ctx.guild.get_role(j["product"]["name"]).mention} - {j["product"]["price"]}'
            await ctx.reply(view=await self.bot.embeds.simple(title=f'Магазинчик {ctx.guild.name}', description=description))

    @commands.command(name='add-product', description='Добавление товара в магазинчик', usage="add-product <Название товара> <Цена>")
    @commands.has_permissions(manage_guild=True)
    async def economy_add_product(self, ctx, product: discord.Role, price: int):
        db = self.bot.config.db.economy.economic
        if await db.count_documents({"shop_guild": ctx.guild.id, "product": {'name:': product.id, 'price': price}}) == 0:
            await db.insert_one({"shop_guild": ctx.guild.id, "product": {'name': product.id, 'price': price, "num": }})
            await ctx.reply("Товар успешно добавлен в магазин!")
        else:
            raise CustomError("Такой товар уже есть в магазине")

    commands.command(name="buy", description="Купить какой-то предмет, да", usage="buy <Название товара>")
    async def economy_buy(self, ctx, product: Union[str, discord.Role]):
        db = self.bot.config.db.economy.economic"""


async def setup(bot: Any) -> None:
    await bot.add_cog(Economy(bot))
