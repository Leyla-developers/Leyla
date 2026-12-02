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
just start                   # build image + bring the stack up (mongo, lavalink, bot)
```

Bare metal alternative: `uv sync && uv run leyla`.

### Deploy

`deploy.yml` rolls the bot out on every push to `discord-py-migration` (or manually via workflow dispatch) through the GitHub environment **`leyla`**. The workflow clones the repo if `DEPLOY_PATH` is missing, syncs it to the pushed ref and calls `just deploy` (rebuild → restart only the `bot` container → wait for the gateway connection).

One-time server setup:

```bash
apt-get install -y git podman podman-compose
curl --proto '=https' --tlsv1.2 -sSf https://just.systems/install.sh | bash -s -- --to /usr/local/bin
mkdir -p /opt/leyla
cat > /opt/leyla/.env <<'EOF'
TOKEN=<discord bot token>
GRADIUS_TOKEN=<gradius token>
EOF
```

The first deploy clones the repo into `DEPLOY_PATH` itself; it only requires `.env` to exist there beforehand (the run fails with a hint otherwise).

GitHub environment `leyla` secrets:

| Secret | Value |
|---|---|
| `SSH_HOST` | server hostname |
| `SSH_USER` | ssh user |
| `SSH_PRIVATE_KEY` | dedicated ed25519 deploy key (private part) |
| `SSH_KNOWN_HOSTS` | output of `ssh-keyscan <host>` |
| `DEPLOY_PATH` | repo path on the server (e.g. `/opt/leyla`) |

`.env` lives only on the server; the workflow uses no third-party actions and pins the host key via `SSH_KNOWN_HOSTS`.

### Checks

```bash
uv run nox                   # ruff + basedpyright (strict)
```
