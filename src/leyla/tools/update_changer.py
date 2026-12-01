import discord


def updated_username(user: discord.abc.User) -> str:
    return user.name
