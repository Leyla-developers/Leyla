from PIL import Image
from io import BytesIO
from typing import Union, Literal, Optional

import discord
import easy_pil as pil
from discord import app_commands
from discord.ext import commands
from Tools.exceptions import CustomError
from Tools.interactions import send


class ImageEditor(commands.Cog, name="картинки", description="Работа с изображениями"):

    COG_EMOJI = "<:comen:875434518746644531>"

    image_editor = app_commands.Group(name='images', description="Всячески можно изменять картинки")

    def __init__(self, bot):
        self.bot = bot

    @image_editor.command(name='resize', description="Изменение вашего изображения")
    async def image_resize(self, inter: discord.Interaction, x: int, y: int, image_link: Optional[str] = None):
        image = inter.user.display_avatar.url if not image_link else image_link

        if (x+y) > (2048+1080):
            raise CustomError('Можно максимум 2К (2048 x 1080)')
        else:
            async with inter.client.session.get(image) as response:
                data = await response.read()

            img = Image.open(BytesIO(data)).resize((x, y))
            img.save('resized_image.png')
            await send(inter, 'Ваше изображение ->', file=discord.File(BytesIO(open('resized_image.png', 'rb').read()), 'resized_image.png'))

    @image_editor.command(name='rotate', description='Вертела я эти ваши картинки...')
    async def rotate_image(self, inter: discord.Interaction, degree: float, expand: Literal['Изменять размер', 'Не изменять размер'], image: str):
        image = pil.Editor(pil.load_image(image))
        image.rotate(degree, True if expand == 'Изменять размер' else False)
        file = discord.File(image.image_bytes, f'rotated_image.png')
        await send(inter, 'Люблю всё вертеть.', file=file)


async def setup(bot):
    await bot.add_cog(ImageEditor(bot))
