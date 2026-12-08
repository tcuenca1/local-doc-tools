@echo off
setlocal EnableExtensions
set "TITULO_TOOL=Analizar PDF (Transcripcion + Vision con Gemini)"
set "TITULO_LNK=Analizar PDF"
set "NOMBRE_BAT=Analizar_PDF.bat"
set "NOMBRE_PY=analizar_pdf.py"
set "DESC_LNK=Transcripcion literal de PDF e imagenes a Markdown con Gemini File API"
set "VENV_PY=%~dp0.venv\Scripts\python.exe"

title %TITULO_TOOL%

echo =======================================================
echo  %TITULO_TOOL%
echo =======================================================

:: Si no se arrastro ningun archivo, entrar en modo de instalacion / ayuda
if "%~1"=="" goto MODO_INTERACTIVO

call :ASEGURAR_ENTORNO
if errorlevel 1 goto FIN

echo Iniciando analisis profundo...
echo -------------------------------------------------------
"%VENV_PY%" "%~dp0%NOMBRE_PY%" --interactive %*
goto FIN

:MODO_INTERACTIVO
echo.
echo No se detectaron archivos o carpetas arrastrados.
echo Esta herramienta procesa PDFs al arrastrarlos sobre ella o sobre su acceso directo.
echo.
echo Opciones:
echo  [1] Crear o actualizar acceso directo en el Escritorio con icono
echo  [2] Instalar o actualizar dependencias en el entorno local (.venv)
echo  [3] Salir
echo.
set /p "OPC=Elige una opcion [1-3] (Enter = 1): "
if "%OPC%"=="" set "OPC=1"
if "%OPC%"=="1" goto CREAR_ACCESO
if "%OPC%"=="2" (
    call :INSTALAR_ENTORNO
    goto FIN
)
goto FIN

:CREAR_ACCESO
echo.
echo Creando acceso directo en el Escritorio...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $d = [Environment]::GetFolderPath('Desktop'); $s = $ws.CreateShortcut(\"$d\$env:TITULO_LNK.lnk\"); $s.TargetPath = '%~dp0' + $env:NOMBRE_BAT; $s.WorkingDirectory = '%~dp0'; if (Test-Path ('%~dp0' + 'icono.ico')) { $s.IconLocation = ('%~dp0' + 'icono.ico,0') }; $s.Description = $env:DESC_LNK; $s.Save(); Write-Output '[OK] Acceso directo creado exitosamente en el Escritorio.'"
echo.
echo Acceso directo listo. Arrastra tus PDFs o carpetas sobre '%TITULO_LNK%'.
goto FIN

:DETECTAR_PYTHON
set "BASE_PY="
py -3 -c "exit()" >nul 2>&1
if not errorlevel 1 set "BASE_PY=py -3"
if "%BASE_PY%"=="" (
    python -c "exit()" >nul 2>&1
    if not errorlevel 1 set "BASE_PY=python"
)
if "%BASE_PY%"=="" (
    echo.
    echo [ERROR] Python 3.10 o superior no esta disponible en este equipo.
    echo Instala Python desde https://www.python.org/ marcando 'Add Python to PATH'.
    exit /b 1
)
exit /b 0

:ASEGURAR_ENTORNO
if exist "%VENV_PY%" exit /b 0
echo.
echo [INFO] Primera ejecucion detectada: configurando entorno local (.venv)...
call :INSTALAR_ENTORNO
exit /b %errorlevel%

:INSTALAR_ENTORNO
call :DETECTAR_PYTHON
if errorlevel 1 exit /b 1
if not exist "%VENV_PY%" (
    echo Creando entorno virtual en "%~dp0.venv"...
    %BASE_PY% -m venv "%~dp0.venv"
    if errorlevel 1 (
        echo [ERROR] No se pudo crear el entorno virtual.
        exit /b 1
    )
)
echo Instalando dependencias desde requirements.txt...
"%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo [ERROR] Fallo la instalacion de dependencias.
    exit /b 1
)
echo [OK] Entorno local listo.
exit /b 0

:FIN
echo.
echo =======================================================
echo Presiona cualquier tecla para cerrar esta ventana...
pause > nul
endlocal
