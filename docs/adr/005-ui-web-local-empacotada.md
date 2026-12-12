# ADR-005: UI web local empacotada com PyInstaller e pywebview

**Status:** Aceita · **Situação:** Planejada (v4.3.0)

## Contexto
O público não é programador e usa Windows. Hoje é preciso instalar Python e rodar o uvicorn.

## Decisão
Manter a interface web atual servida pelo FastAPI, empacotada com PyInstaller e aberta numa janela `pywebview` (WebView2 do Windows 10/11); fallback para o navegador padrão. Instalador com Inno Setup.

## Alternativas descartadas
Electron ou Tauri (segunda toolchain, Node ou Rust); PySide/Qt (reescrever a UI); Streamlit (sem controle de estado e layout).

## Consequências
Uma só linguagem para manter. O frontend continua HTML/JS sem build até a fase de telas de transformação.
