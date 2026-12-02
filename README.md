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

### Deploy

`deploy.yml` rolls the bot out to the server on every push to `discord-py-migration` (or manually via workflow dispatch) through the GitHub environment **`leyla`**.

One-time server setup:

```bash
apt-get install -y git podman podman-compose
git clone https://github.com/Leyla-developers/Leyla /opt/leyla
cd /opt/leyla
cp .env.example .env && $EDITOR .env    # TOKEN, GRADIUS_TOKEN, LAVA_PASS
podman-compose up -d                    # first run starts mongo + lavalink + bot
```

GitHub environment `leyla` secrets:

| Secret | Value |
|---|---|
| `SSH_HOST` | server hostname |
| `SSH_USER` | ssh user |
| `SSH_PRIVATE_KEY` | dedicated ed25519 deploy key (private part) |
| `SSH_KNOWN_HOSTS` | output of `ssh-keyscan <host>` |
| `DEPLOY_PATH` | repo path on the server (e.g. `/opt/leyla`) |

Per deploy: `git fetch` + `reset --hard` to the pushed ref, image rebuild, recreate **only** the `bot` container (`--no-deps`, mongo/lavalink untouched), then wait up to 60s for the gateway connection. `.env` lives only on the server; the workflow uses no third-party actions and pins the host key via `SSH_KNOWN_HOSTS`.

### Checks

```bash
uv run nox                   # ruff + basedpyright (strict)
```
