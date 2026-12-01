from datetime import datetime
from typing import TYPE_CHECKING, Any, cast

import discord
from discord import app_commands
from discord.ext import commands

from leyla.tools.exceptions import CustomError
from leyla.tools.interactions import send
from leyla.tools.ui import message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class MarryButton(discord.ui.View):

    def __init__(self, author: discord.abc.User, partner: discord.Member) -> None:
        super().__init__()
        self.partner = partner
        self.author = author
        self.value: bool | None = None

    @discord.ui.button(label="Принять", style=discord.ButtonStyle.green)
    async def marry_button_accept(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        if inter.user.id != self.partner.id:
            await send(inter, "Принять должен тот, кого вы попросили!", ephemeral=True)
        else:
            await send(inter, f'{inter.user.mention} Согласен(на) быть партнёром 🎉')
            bot = cast("Leyla", inter.client)
            await bot.config.db.marriages.marries.insert_one(
                {"_id": self.author.id, "mate": self.partner.id, 'time': datetime.now()}
            )
            self.stop()

    @discord.ui.button(label="Отказать", style=discord.ButtonStyle.red)
    async def marry_button_cancel(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        if inter.user.id != self.partner.id:
            await send(inter, "Нажать должен(на) тот, кого вы попросили!", ephemeral=True)
        else:
            await send(inter, f'{inter.user.id} Не согласен(на) быть партнёром')
            self.stop()


class DivorceButton(discord.ui.View):

    def __init__(self, partner: discord.abc.User | None) -> None:
        super().__init__()
        self.partner = partner
        self.value: bool | None = None

    @discord.ui.button(label="Разорвать брак", style=discord.ButtonStyle.red)
    async def divorce_button_accept(
        self, inter: discord.Interaction[Any], button: discord.ui.Button[Any]
    ) -> None:
        if self.partner is None or inter.user.id != self.partner.id:
            await send(inter, "Нажать должен(а) тот(а), с кем пользователь замужем!", ephemeral=True)
        else:
            await send(inter, f'{self.partner.mention} Согласился(ась) расторгнуть брак(. Удачи.')
            bot = cast("Leyla", inter.client)
            await bot.config.db.marriages.marries.delete_one(
                {"$or": [{"_id": inter.user.id}, {"mate": self.partner.id}]}
            )
            self.stop()


class Marries(commands.Cog, name="свадьбы", description="Можно пожениться с кем-нибудь, хихи"):

    COG_EMOJI = "💍"

    marry_cmd = app_commands.Group(name='marry', description="Свадьбы")

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    async def is_married(self, author: discord.abc.User, bot: Any) -> int:
        return await bot.config.db.marriages.marries.count_documents(
            {'$or': [{'_id': author.id}, {'mate': author.id}]}
        )

    @marry_cmd.command(name="invite", description="Предложить сыграть свадьбу кому-либо")
    async def marry_invite(self, inter: discord.Interaction[Any], member: discord.Member) -> None:
        if inter.user.id == member.id:
            raise CustomError("Выйти замуж за самого себя..?")
        elif await self.is_married(inter.user, inter.client) == 0:
            await send(
                inter,
                view=message(
                    title="Свадьба, получается <3",
                    description=f"{inter.user.mention} предлагает {member.mention} сыграть свадьбу. Ммм...)",
                    footer={"text": "Только, давайте, без беременная в 16, хорошо?", 'icon_url': inter.user.display_avatar.url},
                    view=MarryButton(author=inter.user, partner=member)
                )
            )
        else:
            raise CustomError(f"Эм) Вы и/или {member.mention} женаты. На что вы надеетесь?")

    @marry_cmd.command(name='divorce', description="Развод с партнёром")
    async def marry_divorce(self, inter: discord.Interaction[Any]) -> None:
        bot = cast("Leyla", inter.client)
        marries = bot.config.db.marriages.marries

        if await self.is_married(inter.user, inter.client) > 0:
            # партнёр — владелец записи (_id), если пользователь записан как mate, иначе вторая половинка
            married_by_mate = await marries.count_documents({"mate": inter.user.id}) != 0
            doc = await marries.find_one(
                {"mate": inter.user.id} if married_by_mate else {"_id": inter.user.id}
            )
            partner: discord.abc.User | None = None
            if doc is not None:
                partner_id = doc["_id"] if married_by_mate else doc["mate"]
                if isinstance(partner_id, int):
                    partner = bot.get_user(partner_id)

            await send(
                inter,
                view=message(
                    title='Вы уверены? :(',
                    description=f"{inter.user.mention} вдруг захотел(-а) порвать брачные узы.",
                    view=DivorceButton(partner=partner)
                )
            )
        else:
            raise CustomError("Вы и так не замужем, хихи.")

    @marry_cmd.command(name="marries", description="Выводит браки")
    async def marry_marries(self, inter: discord.Interaction[Any]) -> None:
        bot = cast("Leyla", inter.client)
        guild = inter.guild
        if guild is None:
            return

        member_ids = [member.id for member in guild.members]
        data: list[str] = []
        async for doc in bot.config.db.marriages.marries.find({}):
            partner_id, mate_id, time = doc["_id"], doc["mate"], doc["time"]
            if not (isinstance(partner_id, int) and isinstance(mate_id, int) and isinstance(time, datetime)):
                continue
            if partner_id in member_ids and mate_id in member_ids:
                first = guild.get_member(partner_id)
                second = guild.get_member(mate_id)
                if first is not None and second is not None:
                    data.append(f"`{first.name}` + `{second.name}` | <t:{round(time.timestamp())}:D>")

        await send(
            inter,
            view=await bot.embeds.simple(
                description='\n'.join(data) if len(data) != 0 else "Нет парочек, получается."
            )
        )


async def setup(bot: Any) -> None:
    await bot.add_cog(Marries(bot))
