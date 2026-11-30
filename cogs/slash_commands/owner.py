from datetime import datetime
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands
from Tools.exceptions import CustomError
from Tools.interactions import send

OWNER_ROLE_ID = 918557563241500674


class Owner(commands.Cog, description="Люблю ебаться в задницу"):

    COG_EMOJI = "👑"

    hidden = True

    owner = app_commands.Group(name='owner', description="Команды разработчиков", guild_ids=[864367089102749726])

    def __init__(self, bot):
        self.bot = bot

    async def interaction_check(self, inter: discord.Interaction) -> bool:
        # Аналог @commands.has_role(...) на всей группе /owner
        if not isinstance(inter.user, discord.Member) or inter.user.get_role(OWNER_ROLE_ID) is None:
            raise app_commands.MissingRole(OWNER_ROLE_ID)

        return True

    @owner.command(name='give-badge')
    async def owner_give_badge(self, inter: discord.Interaction, user: discord.User, badge: str):
        if await inter.client.config.DB.badges.count_documents({"_id": user.id}) == 0:
            await inter.client.config.DB.badges.insert_one({"_id": user.id, "badges": [str(badge)]})
        else:
            await inter.client.config.DB.badges.update_one({"_id": user.id}, {"$push": {"badges": str(badge)}})

        await send(inter, f'Значок {badge} был выдан **{user.name}**! Интересно, за что?')

    @owner.command(name='link')
    async def link(self, inter: discord.Interaction, link: Optional[str] = None):
        try:
            await inter.client.config.OLD_DB.links.insert_one({"id": "bad", "link": link})
        except:
            raise CustomError('Ссылка уже есть в базе.')

        await send(inter, 'Ссылка была добавлена.')

    @owner.command(name='unlink')
    async def unlink(self, inter: discord.Interaction, link: Optional[str] = None):
        await inter.client.config.OLD_DB.links.delete_one({"id": "bad", "link": link})
        await send(inter, 'Ссылка была удалена.')

    @owner.command(name="jail")
    async def jail(self, inter: discord.Interaction, user: discord.User):
        if await inter.client.config.OLD_DB.jail.count_documents({"_id": user.id}) == 0:
            await inter.client.config.OLD_DB.jail.insert_one({"_id": user.id})
            await send(inter, f'Эта бяка занесена в чёрный список! (**{await inter.client.config.OLD_DB.jail.count_documents({})}**)')
        else:
            await send(inter, 'Эта бяка и так в чёрном списке! (>~<)')

    @owner.command(name="unjail")
    async def unjail(self, inter: discord.Interaction, user: discord.User):
        if await inter.client.config.OLD_DB.jail.count_documents({"_id": user.id}) != 0:
            await inter.client.config.OLD_DB.jail.delete_one({"_id": user.id})
            await send(inter, f'Эта пуфыстя больше не в чёрном списке! (^-^) (**{await inter.client.config.OLD_DB.jail.count_documents({})}**)')
        else:
            await send(inter, f'Эта бяка не в чёрном списке!')

    @owner.command(name="forced-divorce")
    async def force_divorce(self, inter: discord.Interaction, user: discord.User):
        marry_data = await inter.client.config.DB.marry.find_one({'$or': [{'_id': user.id}, {'mate': user.id}]})
        if not marry_data:
            raise CustomError('У пользователя нет второй половинки.')

        user = await inter.client.fetch_user(marry_data['_id'] if marry_data['_id'] != inter.user.id else marry_data['mate'])

        if not await inter.client.config.DB.marry.count_documents({'$or': [{'_id': user.id}, {'mate': user.id}]}):
            raise CustomError('Эти пользователи не женаты.')

        await inter.client.config.DB.marry.delete_one(marry_data)
        await send(inter, 'Брак принудительно расторгнут.')

    @owner.command(name="forced-marry")
    async def force_marry(self, inter: discord.Interaction, first_user: discord.User, second_user: discord.User):
        await inter.client.config.DB.marries.insert_one({"_id": first_user.id, "mate": second_user.id, "time": datetime.now()})
        await send(inter, 'Пользователь принудительно пожени.. на.. бл*ть, как это писать')


async def setup(bot):
    await bot.add_cog(Owner(bot))
