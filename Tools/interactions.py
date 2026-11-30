import discord

__all__ = ['send']


async def send(interaction: discord.Interaction, *args, **kwargs):
    """Аналог `inter.send` из disnake.

    Отвечает на взаимодействие, если ответа ещё не было,
    иначе отправляет follow-up сообщение.
    """
    if interaction.response.is_done():
        return await interaction.followup.send(*args, **kwargs)

    return await interaction.response.send_message(*args, **kwargs)
