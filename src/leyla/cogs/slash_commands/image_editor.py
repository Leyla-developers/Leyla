from io import BytesIO
from typing import TYPE_CHECKING, Any, Literal, cast

import discord
import easy_pil as pil
from discord import app_commands
from discord.ext import commands
from PIL import Image

from leyla.tools.exceptions import CustomError
from leyla.tools.interactions import send

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

# PIL не поставляет полные типы — обращаемся через Any-алиас (паттерн из Tools/blurplefier)
pil_image: Any = Image


class ImageEditor(commands.Cog, name="картинки", description="Работа с изображениями"):

    COG_EMOJI = "<:comen:875434518746644531>"

    image_editor = app_commands.Group(name='images', description="Всячески можно изменять картинки")
    def __init__(self, bot: Any) -> None:
        self.bot = bot

    @image_editor.command(name='resize', description="Изменение вашего изображения")
    async def image_resize(self, inter: discord.Interaction[Any], x: int, y: int, image_link: str | None = None) -> None:
        image = image_link if image_link else inter.user.display_avatar.url

        if (x+y) > (2048+1080):
            raise CustomError('Можно максимум 2К (2048 x 1080)')
        else:
            async with cast("Leyla", inter.client).http_session().get(image) as response:
                data = await response.read()

            img = pil_image.open(BytesIO(data)).resize((x, y))  # easy_pil/PIL без типов
            img.save('resized_image.png')
            with open('resized_image.png', 'rb') as resized:
                await send(inter, 'Ваше изображение ->', file=discord.File(BytesIO(resized.read()), 'resized_image.png'))

    @image_editor.command(name='rotate', description='Вертела я эти ваши картинки...')
    async def rotate_image(self, inter: discord.Interaction[Any], degree: float, expand: Literal['Изменять размер', 'Не изменять размер'], image: str) -> None:
        editor: Any = pil.Editor(pil.load_image(image))  # easy_pil без типов
        editor.rotate(degree, expand == 'Изменять размер')
        file = discord.File(editor.image_bytes, 'rotated_image.png')
        await send(inter, 'Люблю всё вертеть.', file=file)


async def setup(bot: Any) -> None:
    await bot.add_cog(ImageEditor(bot))
