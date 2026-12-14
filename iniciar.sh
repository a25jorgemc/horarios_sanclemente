#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
command -v docker >/dev/null || { echo 'Instala Docker y Docker Compose antes de iniciar Horarios.' >&2; exit 1; }
docker_cmd=(docker)
if ! docker info >/dev/null 2>&1; then
    docker_cmd=(sudo docker)
fi
"${docker_cmd[@]}" compose version >/dev/null
if [[ ! -f .env ]]; then
    (umask 077; set -o noclobber; cat .env.example > .env)
fi
"${docker_cmd[@]}" compose up --build -d --wait
printf '%s\n' 'Aplicación: http://localhost:8080' 'Buzón de correo: http://localhost:8025'
