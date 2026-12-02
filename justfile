default:
    @just --list

# Собрать образ бота и поднять стек (или рестартовать только bot, если соседи уже работают)
start:
    #!/usr/bin/env bash
    set -euo pipefail
    podman-compose build bot
    if [ -n "$(podman ps --filter name=leyla-mongo --filter status=running -q)" ] && [ -n "$(podman ps --filter name=leyla_lavalink_1 --filter status=running -q)" ]; then
        podman-compose up -d --force-recreate --no-deps bot
    else
        podman-compose up -d
    fi

# Подождать (до 60с) подключения бота к Gateway
check:
    #!/usr/bin/env bash
    set -euo pipefail
    for _ in $(seq 1 30); do
        if podman logs leyla-bot 2>&1 | grep -q 'has connected to Gateway'; then
            echo 'ok: бот подключился к Gateway'
            exit 0
        fi
        sleep 2
    done
    echo 'fail: бот не подключился к Gateway за 60с' >&2
    podman logs --tail 30 leyla-bot >&2 || true
    exit 1

# Ресборка + рестарт бота + healthcheck (то, что делает деплой)
deploy:
    #!/usr/bin/env bash
    set -euo pipefail
    just start
    just check
