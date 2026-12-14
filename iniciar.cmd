@echo off
setlocal
cd /d "%~dp0" || goto :error
if not exist compose.yaml (
  echo Coloca iniciar.cmd junto a compose.yaml.
  goto :error
)
docker info >nul 2>&1 || (
  echo Abre Docker Desktop, espera a que el motor este listo y vuelve a ejecutar este archivo.
  goto :error
)
if not exist .env (
  copy /y .env.example .env >nul || goto :error
)
docker compose up --build -d --wait || goto :error
echo Aplicacion: http://localhost:8080
echo Correo: http://localhost:8025
start "" "http://localhost:8080"
exit /b 0
:error
pause
exit /b 1
