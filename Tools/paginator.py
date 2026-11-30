from typing import List

import discord


class Paginator(discord.ui.View):
    def __init__(self, pages: List[discord.Embed], author: discord.abc.User) -> None:
        super().__init__()

        self.author = author
        self.pages = pages
        self.first_page.disabled = True
        self.last_page.disabled = False
        self.page_index = 0

        if not len(pages) or len(pages) == 1:
            self.first_page.disabled = True
            self.previous_page.disabled = True
            self.close_paginator.disabled = True
            self.next_page.disabled = True
            self.last_page.disabled = True

    async def interaction_check(self, inter: discord.Interaction) -> bool:
        if inter.user.id != self.author.id:
            await inter.response.send_message("Не вы вызывали команду!", ephemeral=True)
            return False

        return True

    @discord.ui.button(emoji="<:double_left_arrow:984444620010311692>")
    async def first_page(self, inter: discord.Interaction, button: discord.ui.Button):
        self.page_index = 0
        embed = self.pages[0]
        self.first_page.disabled = True
        self.next_page.disabled = False
        self.previous_page.disabled = True
        self.last_page.disabled = False

        await inter.response.edit_message(embed=embed, view=self)

    @discord.ui.button(emoji="<:left_arrow1:984444666797768755>")
    async def previous_page(self, inter: discord.Interaction, button: discord.ui.Button):
        self.page_index -= 1
        embed = self.pages[self.page_index]

        self.next_page.disabled = False
        self.last_page.disabled = False

        if self.page_index == 0:
            self.first_page.disabled = True
            self.previous_page.disabled = True

        await inter.response.edit_message(embed=embed, view=self)

    @discord.ui.button(emoji='❌')
    async def close_paginator(self, inter: discord.Interaction, button: discord.ui.Button):
        await inter.response.defer()
        await inter.delete_original_response()

    @discord.ui.button(emoji="<:right_arrow:984444669679255583>")
    async def next_page(self, inter: discord.Interaction, button: discord.ui.Button):
        self.page_index += 1
        embed = self.pages[self.page_index]

        self.first_page.disabled = False
        self.previous_page.disabled = False

        if self.page_index == len(self.pages) - 1:
            self.next_page.disabled = True
            self.last_page.disabled = True

        await inter.response.edit_message(embed=embed, view=self)

    @discord.ui.button(emoji="<:double_right_arrow:984444618840096798>")
    async def last_page(self, inter: discord.Interaction, button: discord.ui.Button):
        self.page_index = len(self.pages) - 1
        embed = self.pages[-1]
        self.last_page.disabled = True
        self.next_page.disabled = True
        self.previous_page.disabled = False
        self.first_page.disabled = False

        await inter.response.edit_message(embed=embed, view=self)
