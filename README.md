[![Official Discord Server](https://discordapp.com/api/guilds/864367089102749726/embed.png)](https://discord.gg/43zapTjgvm)
[![GPL Licence](https://badges.frapsoft.com/os/gpl/gpl.svg?v=103)](LICENSE)
<a href="https://github.com/leyla-developers/Leyla">
    <img src="https://img.shields.io/tokei/lines/github/leyla-developers/Leyla?color=blue&label=Lines%20of%20code&logo=github&logoColor=blue" alt="boosty">
</a>
# <b>Leyla - multifunctional bot for Discord</b> 

<p align="center">
    <img src="data/assets/images/bot_avatar.png" alt="drawing" width="200"/>
</p>

>Links: [`Official Discord Server`](https://discord.gg/43zapTjgvm)

>Creator: [`MagM1go`](https://discord.com/users/598387707311554570)
___

#### **A little about the capabilities of the bot:**
- **RP commands** 🎭
- **Fun commands** 🥳
- **Utilities** 🔨
- **Settings** ⚙
- **Custom server commands** 🔧
___
### Other info

> Language: [`Python 3.10`](https://python.org)

> Library: [`discord.py`](https://pypi.org/project/discord.py/)

> Package manager: [`uv`](https://docs.astral.sh/uv/)
___
### Installation & run

```bash
cp .env.example .env         # fill in the Discord bot TOKEN
podman compose up -d         # local MongoDB (docker compose works too)
uv sync                      # create .venv and install dependencies from uv.lock
uv run leyla                 # run the bot (src-layout package)
```

### Checks

```bash
uv run nox                   # ruff + basedpyright (strict)
```
