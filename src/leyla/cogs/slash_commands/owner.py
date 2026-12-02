from datetime import datetime
from typing import TYPE_CHECKING, Any, cast

import discord
from discord import app_commands
from discord.ext import commands

from leyla.tools.exceptions import CustomError
from leyla.tools.interactions import send

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

OWNER_ROLE_ID = 918557563241500674


class Owner(commands.Cog, description="Люблю ебаться в задницу"):

    COG_EMOJI = "👑"

    hidden = True

    owner = app_commands.Group(name='owner', description="Команды разработчиков", guild_ids=[864367089102749726])

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    async def interaction_check(self, interaction: discord.Interaction[Any]) -> bool:
        # Аналог @commands.has_role(...) на всей группе /owner
        if not isinstance(interaction.user, discord.Member) or interaction.user.get_role(OWNER_ROLE_ID) is None:
            raise app_commands.MissingRole(OWNER_ROLE_ID)

        return True

    @owner.command(name='give-badge')
    async def owner_give_badge(self, inter: discord.Interaction[Any], user: discord.User, badge: str) -> None:
        badges = cast("Leyla", inter.client).config.db.members.badges
        if await badges.count_documents({"_id": user.id}) == 0:
            await badges.insert_one({"_id": user.id, "badges": [str(badge)]})
        else:
            await badges.update_one({"_id": user.id}, {"$push": {"badges": str(badge)}})

        await send(inter, f'Значок {badge} был выдан **{user.name}**! Интересно, за что?')

    @owner.command(name='link')
    async def link(self, inter: discord.Interaction[Any], link: str | None = None) -> None:
        try:
            await cast("Leyla", inter.client).config.db.moderation.links.insert_one({"id": "bad", "link": link})
        except Exception as err:
            raise CustomError('Ссылка уже есть в базе.') from err

        await send(inter, 'Ссылка была добавлена.')

    @owner.command(name='unlink')
    async def unlink(self, inter: discord.Interaction[Any], link: str | None = None) -> None:
        await cast("Leyla", inter.client).config.db.moderation.links.delete_one({"id": "bad", "link": link})
        await send(inter, 'Ссылка была удалена.')

    @owner.command(name="jail")
    async def jail(self, inter: discord.Interaction[Any], user: discord.User) -> None:
        jail_db = cast("Leyla", inter.client).config.db.moderation.jail
        if await jail_db.count_documents({"_id": user.id}) == 0:
            await jail_db.insert_one({"_id": user.id})
            await send(inter, f'Эта бяка занесена в чёрный список! (**{await jail_db.count_documents({})}**)')
        else:
            await send(inter, 'Эта бяка и так в чёрном списке! (>~<)')

    @owner.command(name="unjail")
    async def unjail(self, inter: discord.Interaction[Any], user: discord.User) -> None:
        jail_db = cast("Leyla", inter.client).config.db.moderation.jail
        if await jail_db.count_documents({"_id": user.id}) != 0:
            await jail_db.delete_one({"_id": user.id})
            await send(inter, f'Эта пуфыстя больше не в чёрном списке! (^-^) (**{await jail_db.count_documents({})}**)')
        else:
            await send(inter, 'Эта бяка не в чёрном списке!')

    @owner.command(name="forced-divorce")
    async def force_divorce(self, inter: discord.Interaction[Any], user: discord.User) -> None:
        client = cast("Leyla", inter.client)
        marry = client.config.db.marriages.marry
        marry_data = await marry.find_one({'$or': [{'_id': user.id}, {'mate': user.id}]})
        if not marry_data:
            raise CustomError('У пользователя нет второй половинки.')

        mate_id = marry_data['_id'] if marry_data['_id'] != inter.user.id else marry_data['mate']
        if not isinstance(mate_id, int):
            raise CustomError('У пользователя нет второй половинки.')

        user = await client.fetch_user(mate_id)

        if not await marry.count_documents({'$or': [{'_id': user.id}, {'mate': user.id}]}):
            raise CustomError('Эти пользователи не женаты.')

        await marry.delete_one(marry_data)
        await send(inter, 'Брак принудительно расторгнут.')

    @owner.command(name="forced-marry")
    async def force_marry(self, inter: discord.Interaction[Any], first_user: discord.User, second_user: discord.User) -> None:
        await cast("Leyla", inter.client).config.db.marriages.marries.insert_one(
            {"_id": first_user.id, "mate": second_user.id, "time": datetime.now()}
        )
        await send(inter, 'Пользователь принудительно пожени.. на.. бл*ть, как это писать')


async def setup(bot: Any) -> None:
    await bot.add_cog(Owner(bot))
