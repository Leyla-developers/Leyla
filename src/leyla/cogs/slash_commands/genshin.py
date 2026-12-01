from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import discord
import genshin
from discord import app_commands
from discord.ext import commands

from leyla.tools.exceptions import CustomError
from leyla.tools.interactions import send

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Genshin(commands.Cog, name="гейщит", description="Команды, для того, чтобы получить информацию о каком-либо игроке."):

    COG_EMOJI = "<:WAAAAAAAAA:918940472674758706>"

    genshin_impact = app_commands.Group(name="genshin", description="Информация про что-либо из игры Genshin Impact!")

    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    async def get_cookie(self) -> dict[str, Any] | None:
        # до этого было по-другому, но потом мне стало лень всё менять, поэтому оставил, как есть
        return await self.bot.config.db.games.genshin_cookie.find_one({"_id": 598387707311554570})

    async def genshin_client(self, uid: int) -> Any:
        my_cookie = await self.get_cookie()
        cookie: dict[str, Any] = {
            "ltuid": my_cookie.get("ltuid") if my_cookie is not None else None,
            "ltoken": my_cookie.get("ltoken") if my_cookie is not None else None,
        }
        client = genshin.Client(cookie)
        return await client.get_genshin_user(uid)

    @genshin_impact.command(name='player', description="Информация о игроке")
    async def genshin_player(self, inter: discord.Interaction[Any], uid: int) -> None:
        try:
            user = await self.genshin_client(uid)
            fields = [
                {"name": "Достижения", "value": user.stats.achievements},
                {"name": "Дней активности", "value": user.stats.days_active},
                {"name": "Персонажей", "value": user.stats.characters},
                {"name": "Витая бездна", "value": user.stats.spiral_abyss},
                {"name": "Окулусы", "value": f'Анемокулов: **{user.stats.anemoculi}** | Геокулы: **{user.stats.geoculi}** | Электрокулы: **{user.stats.electroculi}**'},
                {"name": "Сундуки", "value": f'Обычных сундуков: **{user.stats.common_chests}**\nДорогих сундуков: **{user.stats.exquisite_chests}**\nДрагоценных сундуков: **{user.stats.precious_chests}**\nРоскошных сундуков: **{user.stats.luxurious_chests}**'},
                {"name": "Точки", "value": f'Разблокировано точек телепортации: **{user.stats.unlocked_waypoints}**\nРазблокировани подземелий: **{user.stats.unlocked_domains}**'}
            ]

            view = await cast("Leyla", inter.client).embeds.simple(
                title=f"Информация об игроке {uid}",
                description=' | '.join([f'{i.name} - **{str(i.raw_explored).removesuffix(str(i.raw_explored)[-1])}%**' for i in user.explorations]),
                fields=fields
            )

            await send(inter, view=view)

        except genshin.errors.AccountNotFound as err:
            raise CustomError("Аккаунт не найден") from err
        except genshin.errors.DataNotPublic as err:
            raise CustomError("Информация игрока не опубликована на hoyolab") from err
        except genshin.errors.InvalidCookies as err:
            raise CustomError("Произошла ошибка при поиске. Попробуйте снова.") from err

    @genshin_impact.command(name="teapot", description="Получение информации о чайнике безмятежности игрока")
    async def genshin_player_teapot(self, inter: discord.Interaction[Any], uid: int) -> None:
        try:
            user = await self.genshin_client(uid)

            if user.teapot is not None:
                fields = [
                    {'name': 'Уровень чайника', 'value': user.teapot.level},
                    {'name': 'Высший уровень комфорта', 'value': f'{user.teapot.comfort_name} — **{user.teapot.comfort}**'},
                    {'name': 'Предметов декора', 'value': user.teapot.items}
                ]

                view = await cast("Leyla", inter.client).embeds.simple(
                    title=f'Информация о чайнике безмятежности {uid}',
                    description=', '.join(list(map(lambda x: x.name, user.teapot.realms))),
                    fields=fields
                )

                await send(inter, view=view)
            else:
                raise CustomError("Чайника, пока что, нет.")

        except genshin.errors.AccountNotFound as err:
            raise CustomError("Аккаунт не найден") from err
        except genshin.errors.DataNotPublic as err:
            raise CustomError("Информация игрока не опубликована на hoyolab") from err
        except genshin.errors.InvalidCookies as err:
            raise CustomError("Произошла ошибка при поиске. Попробуйте снова.") from err


async def setup(bot: Leyla) -> None:
    await bot.add_cog(Genshin(bot))
