from datetime import datetime

from config import Config

import discord
from discord import app_commands
from discord.ext import commands
from Tools.exceptions import CustomError
from Tools.interactions import send


class MarryButton(discord.ui.View):

    def __init__(self, author, partner: discord.Member):
        super().__init__()
        self.partner = partner
        self.author = author
        self.value = None
        self.config = Config()

    @discord.ui.button(label="Принять", style=discord.ButtonStyle.green)
    async def marry_button_accept(self, inter: discord.Interaction, button: discord.ui.Button):
        if inter.user.id != self.partner.id:
            await inter.response.send_message("Принять должен тот, кого вы попросили!", ephemeral=True)
        else:
            await inter.response.send_message(f'{inter.user.mention} Согласен(на) быть партнёром 🎉')
            await self.config.DB.marries.insert_one({"_id": self.author.id, "mate": self.partner.id, 'time': datetime.now()})
            self.stop()

    @discord.ui.button(label="Отказать", style=discord.ButtonStyle.red)
    async def marry_button_cancel(self, inter: discord.Interaction, button: discord.ui.Button):
        if inter.user.id != self.partner.id:
            await inter.response.send_message("Нажать должен(на) тот, кого вы попросили!", ephemeral=True)
        else:
            await inter.response.send_message(f'{inter.user.id} Не согласен(на) быть партнёром')
            self.stop()


class DivorceButton(discord.ui.View):

    def __init__(self, partner: discord.Member):
        super().__init__()
        self.partner = partner
        self.value = None
        self.config = Config()

    @discord.ui.button(label="Разорвать брак", style=discord.ButtonStyle.red)
    async def divorce_button_accept(self, inter: discord.Interaction, button: discord.ui.Button):
        if inter.user.id != self.partner.id:
            await inter.response.send_message("Нажать должен(а) тот(а), с кем пользователь замужем!", ephemeral=True)
        else:
            await inter.response.send_message(f'{self.partner.mention} Согласился(ась) расторгнуть брак(. Удачи.')
            await self.config.DB.marries.delete_one({"$or": [{"_id": inter.user.id}, {"mate": self.partner.id}]})
            self.stop()


class Marries(commands.Cog, name="свадьбы", description="Можно пожениться с кем-нибудь, хихи"):

    COG_EMOJI = "💍"

    marry_cmd = app_commands.Group(name='marry', description="Свадьбы")

    def __init__(self, bot):
        self.bot = bot

    async def is_married(self, author: discord.Member, bot):
        return await bot.config.DB.marries.count_documents({'$or': [{'_id': author.id}, {'mate': author.id}]})

    @marry_cmd.command(name="invite", description="Предложить сыграть свадьбу кому-либо")
    async def marry_invite(self, inter: discord.Interaction, member: discord.Member):
        if inter.user.id == member.id:
            raise CustomError("Выйти замуж за самого себя..?")
        elif await self.is_married(inter.user, inter.client) == 0:
            await send(
                inter,
                embed=await inter.client.embeds.simple(
                    title="Свадьба, получается <3",
                    description=f"{inter.user.mention} предлагает {member.mention} сыграть свадьбу. Ммм...)",
                    footer={"text": "Только, давайте, без беременная в 16, хорошо?", 'icon_url': inter.user.display_avatar.url}
                ), view=MarryButton(author=inter.user, partner=member)
            )
        else:
            raise CustomError(f"Эм) Вы и/или {member.mention} женаты. На что вы надеетесь?")

    @marry_cmd.command(name='divorce', description="Развод с партнёром")
    async def marry_divorce(self, inter: discord.Interaction):
        if await self.is_married(inter.user, inter.client) > 0:
            await send(
                inter,
                embed=await inter.client.embeds.simple(
                    title='Вы уверены? :(',
                    description=f"{inter.user.mention} вдруг захотел(-а) порвать брачные узы."),
                view=DivorceButton(partner=inter.client.get_user(dict(await inter.client.config.DB.marries.find_one({'mate': inter.user.id}))['_id']) if await inter.client.config.DB.marries.count_documents({"mate": inter.user.id}) != 0 else inter.client.get_user(dict(await inter.client.config.DB.marries.find_one({'_id': inter.user.id}))['mate']))
            )
        else:
            raise CustomError("Вы и так не замужем, хихи.")

    @marry_cmd.command(name="marries", description="Выводит браки")
    async def marry_marries(self, inter: discord.Interaction):
        data = [
            f"`{inter.guild.get_member(i['_id']).name}` + `{inter.guild.get_member(i['mate']).name}` | <t:{round(i['time'].timestamp())}:D>"
            async for i in inter.client.config.DB.marries.find()
            if i['_id'] in [i.id for i in inter.guild.members] and i['mate'] in [i.id for i in inter.guild.members]
        ]
        await send(
            inter,
            embed=await inter.client.embeds.simple(
                title='Парочки, которые есть тута',
                description='\n'.join(data) if len(data) != 0 else "Нет парочек, получается."
            )
        )


async def setup(bot):
    await bot.add_cog(Marries(bot))
