#Requires -Version 5.1
# Instala Holdfire solo para tu usuario, sin permiso de administrador. No hace falta tener Python: baja el oficial y lo usa solo para esto.
# Uso:  doble clic en instalar.cmd, o  .\instalar.ps1 [-Idioma es|en]     Para sacarlo:  .\instalar.ps1 -Quitar
param([ValidateSet('es', 'en')][string]$Idioma = $(if ((Get-UICulture).TwoLetterISOLanguageName -eq 'es') { 'es' } else { 'en' }), [switch]$Quitar, [switch]$SinAbrir)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'          # con la barra de progreso, la descarga tarda mucho mas

function Get-Texto($es, $en) { if ($Idioma -eq 'es') { $es } else { $en } }

$destino = Join-Path $env:LOCALAPPDATA 'Programs\Holdfire'
$perfil = Join-Path $env:LOCALAPPDATA 'Holdfire\ventana'
$acceso = Join-Path ([Environment]::GetFolderPath('Programs')) 'Holdfire.lnk'
$comando = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\holdfire.cmd'          # Windows ya busca comandos en esa carpeta
$registro = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Holdfire'
$python = @{ url = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip'; sha256 = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38' }

# Si ya hay otro comando con este nombre, no se toca.
function Test-Comando { (Test-Path $comando) -and [bool](Select-String -Path $comando -SimpleMatch 'Programs\Holdfire\' -Quiet) }

try {
    if (-not $Quitar -and -not (Test-Path "$PSScriptRoot\holdfire\motor.py")) { throw (Get-Texto 'Falta el programa al lado del instalador. Extrae el ZIP completo antes de instalar.' 'The program is not next to the installer. Extract the whole ZIP before installing.') }
    # Una ventana abierta no deja reemplazar ni borrar los archivos.
    $abiertos = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' or Name='pythonw.exe'" | Where-Object { $_.ExecutablePath -like "$destino\python\*" } | ForEach-Object ProcessId)
    if ($abiertos) {
        Stop-Process -Id $abiertos -Force -ErrorAction SilentlyContinue
        Wait-Process -Id $abiertos -Timeout 10 -ErrorAction SilentlyContinue
    }
    if ($Quitar) {
        Set-Location $env:SystemRoot
        if (Test-Comando) { Remove-Item $comando -Force }
        foreach ($x in $acceso, $registro, $destino) { if (Test-Path $x) { Remove-Item $x -Recurse -Force } }
        if (Test-Path $perfil) { Remove-Item $perfil -Recurse -Force -ErrorAction SilentlyContinue }
        Write-Host (Get-Texto 'Holdfire quedo desinstalado.' 'Holdfire was removed.')
    } else {
        New-Item -ItemType Directory -Force $destino | Out-Null
        Write-Host (Get-Texto 'Bajando Python de python.org (11 MB)...' 'Downloading Python from python.org (11 MB)...')
        $zip = Join-Path $destino 'python.zip'
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest $python.url -OutFile $zip -UseBasicParsing
        if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $python.sha256) { Remove-Item $zip; throw (Get-Texto 'El Python que bajo no es el esperado. No se instalo nada.' 'The downloaded Python is not the expected one. Nothing was installed.') }

        foreach ($x in 'python', 'holdfire') { if (Test-Path "$destino\$x") { Remove-Item "$destino\$x" -Recurse -Force } }
        Expand-Archive $zip "$destino\python"
        Remove-Item $zip
        Add-Content "$destino\python\python313._pth" '..' -Encoding ascii          # para que encuentre el programa, que queda al lado
        foreach ($x in 'holdfire', 'LICENSE', 'instalar.ps1') { Copy-Item "$PSScriptRoot\$x" $destino -Recurse -Force }

        $l = (New-Object -ComObject WScript.Shell).CreateShortcut($acceso)
        $l.TargetPath = "$destino\python\pythonw.exe"          # sin consola: abre la ventana
        $l.Arguments = '-m holdfire'
        $l.WorkingDirectory = $env:USERPROFILE          # parado en $destino, el navegador deja ocupada la carpeta y no se puede desinstalar
        $l.IconLocation = "$destino\holdfire\holdfire.ico"
        $l.Save()

        if ((Test-Path (Split-Path $comando)) -and ((Test-Comando) -or -not (Test-Path $comando))) {
            Set-Content $comando "@`"%LOCALAPPDATA%\Programs\Holdfire\python\python.exe`" -m holdfire %*" -Encoding ascii
        }

        New-Item $registro -Force | Out-Null
        $datos = @{ DisplayName = 'Holdfire'; DisplayVersion = '1.0.0'; DisplayIcon = "$destino\holdfire\holdfire.ico"; Publisher = 'FW-MechBoy'; InstallLocation = $destino; URLInfoAbout = 'https://github.com/FW-MechBoy/holdfire'
                    UninstallString = "powershell -NoProfile -ExecutionPolicy Bypass -File `"$destino\instalar.ps1`" -Quitar" }
        foreach ($k in $datos.Keys) { Set-ItemProperty $registro $k $datos[$k] }
        foreach ($k in 'NoModify', 'NoRepair') { Set-ItemProperty $registro $k 1 -Type DWord }

        Write-Host (Get-Texto 'Listo. Para abrirlo, busca Holdfire en el menu Inicio, o escribi holdfire --consola en una terminal.' 'Done. To open it, search for Holdfire in the Start menu, or type holdfire --console in a terminal.')
        if (-not $SinAbrir) { Start-Process $acceso }
    }
} catch {
    Write-Host "$(Get-Texto 'No se pudo' 'It failed'): $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
exit 0
