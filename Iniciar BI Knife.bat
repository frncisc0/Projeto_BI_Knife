@echo off
rem ---------------------------------------------------------------------------
rem  BI Knife - inicializador para Windows
rem
rem  Dois cliques neste arquivo:
rem    1a vez: cria o ambiente (.venv) e instala as dependencias do lockfile.
rem    depois: abre o BI Knife no navegador em http://127.0.0.1:8000
rem
rem  O servidor so escuta em 127.0.0.1: nada fica acessivel pela rede.
rem  Para encerrar, feche esta janela.
rem
rem  Opcoes:
rem    BI_KNIFE_PORT=8001   usa outra porta
rem    --check              so prepara o ambiente e testa a importacao (CI)
rem ---------------------------------------------------------------------------
setlocal EnableExtensions
title BI Knife
cd /d "%~dp0"

set "CHECK_ONLY="
if /i "%~1"=="--check" set "CHECK_ONLY=1"

if not defined BI_KNIFE_PORT set "BI_KNIFE_PORT=8000"
set "URL=http://127.0.0.1:%BI_KNIFE_PORT%"
set "VENV_PY=.venv\Scripts\python.exe"
set "STAMP=.venv\bi-knife-installed.lock"

echo.
echo   BI Knife - diagnostico de planilhas para Power BI
echo   ------------------------------------------------
echo.

rem --- 1. Ambiente (.venv) ---------------------------------------------------
if exist "%VENV_PY%" goto :deps

call :find_python
if not defined PYTHON goto :no_python

echo   Primeira execucao: preparando o ambiente. Isso leva alguns minutos.
echo.
%PYTHON% -m venv .venv
if errorlevel 1 (
    echo   [erro] Nao foi possivel criar o ambiente em .venv
    goto :fail
)

rem --- 2. Dependencias (reinstala quando o lockfile muda) ---------------------
:deps
if exist "%STAMP%" (
    fc /b "requirements.lock" "%STAMP%" >nul 2>&1 && goto :ready
)
echo   Instalando dependencias...
"%VENV_PY%" -m pip install --disable-pip-version-check --quiet --require-hashes -r requirements.lock
if errorlevel 1 (
    echo.
    echo   [erro] A instalacao das dependencias falhou.
    echo   Verifique a conexao com a internet e tente de novo.
    goto :fail
)
copy /y "requirements.lock" "%STAMP%" >nul
echo   Dependencias instaladas.
echo.

:ready
if not defined CHECK_ONLY goto :serve
"%VENV_PY%" -c "import app.main; print('  BI Knife pronto, versao', app.main.app.version)"
exit /b

:serve

rem --- 3. Ja esta aberto? -----------------------------------------------------
call :is_running
if not errorlevel 1 (
    echo   O BI Knife ja esta rodando. Abrindo o navegador...
    start "" "%URL%"
    timeout /t 3 >nul
    exit /b 0
)

rem --- 4. Inicia o servidor e abre o navegador quando ele responder ----------
echo   Iniciando em %URL%
echo   Seus arquivos sao analisados neste computador e nao saem dele.
echo   Para encerrar, feche esta janela.
echo.
start "" /b powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "for ($i = 0; $i -lt 60; $i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 '%URL%/api/health' | Out-Null; Start-Process '%URL%'; break } catch { Start-Sleep -Milliseconds 500 } }"
"%VENV_PY%" -m uvicorn app.main:app --host 127.0.0.1 --port %BI_KNIFE_PORT%
if errorlevel 1 (
    echo.
    echo   [erro] O servidor parou com erro. A mensagem acima diz o motivo.
    echo   Se a porta %BI_KNIFE_PORT% estiver em uso, rode com outra porta:
    echo     set BI_KNIFE_PORT=8001 ^&^& "Iniciar BI Knife.bat"
    goto :fail
)
exit /b 0

rem ---------------------------------------------------------------------------
:find_python
rem Procura um Python 3.11 ou mais novo: primeiro o lancador "py", depois "python".
set "PYTHON="
for %%V in (3.14 3.13 3.12 3.11) do (
    if not defined PYTHON (
        py -%%V -c "import sys" >nul 2>&1 && set "PYTHON=py -%%V"
    )
)
if defined PYTHON exit /b 0
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PYTHON=python"
exit /b 0

:is_running
powershell -NoProfile -Command ^
  "try { $r = Invoke-RestMethod -TimeoutSec 2 '%URL%/api/health'; if ($r.privacy -eq 'local-only') { exit 0 } } catch {}; exit 1" >nul 2>&1
exit /b %errorlevel%

:no_python
echo   [erro] Python 3.11 ou mais novo nao foi encontrado.
echo.
echo   Instale uma vez pelo site oficial:  https://www.python.org/downloads/
echo   Na primeira tela do instalador, marque "Add python.exe to PATH".
echo   Depois, de dois cliques neste arquivo de novo.
echo.
if not defined CHECK_ONLY start "" "https://www.python.org/downloads/"
goto :fail

:fail
echo.
if not defined CHECK_ONLY pause
exit /b 1
