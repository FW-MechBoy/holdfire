#Requires -Version 5.1
# Instala Holdfire solo para tu usuario, sin permiso de administrador. No hace falta tener Python: baja el oficial y lo usa solo para esto.
# Uso:  doble clic en instalar.cmd, o  .\instalar.ps1 [-Idioma es|en]     Para sacarlo:  .\instalar.ps1 -Quitar
param([ValidateSet('es', 'en')][string]$Idioma = $(if ((Get-UICulture).TwoLetterISOLanguageName -eq 'es') { 'es' } else { 'en' }), [switch]$Quitar, [switch]$SinAbrir, [switch]$Ventana)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'          # la barra de PowerShell no se vería bien: el avance va en la ventana

function Get-Texto($es, $en) { if ($Idioma -eq 'es') { $es } else { $en } }

$destino = Join-Path $env:LOCALAPPDATA 'Programs\Holdfire'
$perfil = Join-Path $env:LOCALAPPDATA 'Holdfire\ventana'
$acceso = Join-Path ([Environment]::GetFolderPath('Programs')) 'Holdfire.lnk'
$comando = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\holdfire.cmd'          # Windows ya busca comandos en esa carpeta
$registro = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Holdfire'
$python = @{ url = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip'; sha256 = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38' }

if ($Ventana) {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    [Windows.Forms.Application]::EnableVisualStyles()
    $cuadro = New-Object Windows.Forms.Form -Property @{ Text = 'Holdfire'; ClientSize = '440,130'; StartPosition = 'CenterScreen'; FormBorderStyle = 'FixedSingle'; MaximizeBox = $false; ControlBox = $false; BackColor = '#07110f'; ForeColor = 'White'; Font = 'Segoe UI,11'; Icon = [Drawing.Icon]::ExtractAssociatedIcon("$PSScriptRoot\holdfire\holdfire.ico") }
    $letrero = New-Object Windows.Forms.Label -Property @{ Location = '24,26'; Size = '392,28' }
    $barra = New-Object Windows.Forms.ProgressBar -Property @{ Location = '24,68'; Size = '392,14' }
    $cuadro.Controls.AddRange(@($letrero, $barra))
    $cuadro.Show()
}

function Show-Paso($texto, $avance) {
    Write-Host $texto
    if ($Ventana) { $letrero.Text = $texto; $barra.Value = $avance; [Windows.Forms.Application]::DoEvents() }
}

function Show-Final($texto, $icono) {
    if ($Ventana) { $cuadro.Close(); [void][Windows.Forms.MessageBox]::Show($texto, 'Holdfire', 'OK', $icono) }
}

# Si ya hay otro comando con este nombre, no se toca.
function Test-Comando { (Test-Path $comando) -and [bool](Select-String -Path $comando -SimpleMatch 'Programs\Holdfire\' -Quiet) }

try {
    if (-not $Quitar -and -not (Test-Path "$PSScriptRoot\holdfire\motor.py")) { throw (Get-Texto 'Falta el programa al lado del instalador. Extraé el ZIP completo antes de instalar.' 'The program is not next to the installer. Extract the whole ZIP before installing.') }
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
        Write-Host (Get-Texto 'Holdfire quedó desinstalado.' 'Holdfire was removed.')
        Show-Final (Get-Texto 'Holdfire quedó desinstalado.' 'Holdfire was removed.') 'Information'
    } else {
        New-Item -ItemType Directory -Force $destino | Out-Null
        Show-Paso (Get-Texto 'Bajando Python de python.org (11 MB)...' 'Downloading Python from python.org (11 MB)...') 5
        $zip = Join-Path $destino 'python.zip'
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $bajada = (New-Object Net.WebClient).DownloadFileTaskAsync($python.url, $zip)
        while (-not $bajada.IsCompleted) {
            if ($Ventana) { if (Test-Path $zip) { $barra.Value = [Math]::Min(80, 5 + (Get-Item $zip).Length / 150KB) }; [Windows.Forms.Application]::DoEvents() }
            Start-Sleep -Milliseconds 50
        }
        [void]$bajada.GetAwaiter().GetResult()          # si falló, acá salta el error
        if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne $python.sha256) { Remove-Item $zip; throw (Get-Texto 'El Python que bajó no es el esperado. No se instaló nada.' 'The downloaded Python is not the expected one. Nothing was installed.') }

        Show-Paso (Get-Texto 'Instalando...' 'Installing...') 85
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
            # sin opciones abre la ventana y suelta la terminal; con opciones, contesta en texto
            Set-Content $comando "@if `"%~1`"==`"`" (start `"`" `"%LOCALAPPDATA%\Programs\Holdfire\python\pythonw.exe`" -m holdfire) else `"%LOCALAPPDATA%\Programs\Holdfire\python\python.exe`" -m holdfire %*" -Encoding ascii
        }

        New-Item $registro -Force | Out-Null
        $datos = @{ DisplayName = 'Holdfire'; DisplayVersion = '1.0.0'; DisplayIcon = "$destino\holdfire\holdfire.ico"; Publisher = 'FW-MechBoy'; InstallLocation = $destino; URLInfoAbout = 'https://github.com/FW-MechBoy/holdfire'
                    UninstallString = "powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$destino\instalar.ps1`" -Quitar -Ventana" }
        foreach ($k in $datos.Keys) { Set-ItemProperty $registro $k $datos[$k] }
        foreach ($k in 'NoModify', 'NoRepair') { Set-ItemProperty $registro $k 1 -Type DWord }

        Show-Paso (Get-Texto 'Listo. Para abrirlo, buscá Holdfire en el menú Inicio.' 'Done. To open it, search for Holdfire in the Start menu.') 100
        if (-not $SinAbrir) { Start-Process $acceso }
    }
} catch {
    Write-Host "$(Get-Texto 'No se pudo' 'It failed'): $($_.Exception.Message)" -ForegroundColor Red
    Show-Final "$(Get-Texto 'No se pudo' 'It failed'): $($_.Exception.Message)" 'Error'
    exit 1
}
exit 0
