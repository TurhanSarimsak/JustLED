<#
.SYNOPSIS
    JustLED'i paketler: bağımlılıklar -> OpenRGB/PawnIO indirme -> testler -> PyInstaller -> Inno Setup.

.DESCRIPTION
    Çıktılar:
      dist\JustLED\JustLED.exe            (PyInstaller onedir, OpenRGB dist\JustLED\openrgb\ içinde)
      dist\JustLED-Setup-<sürüm>.exe      (Inno Setup 6 kuruluysa)
    Windows PowerShell 5.1 ile uyumludur. Not: Bu dosya UTF-8 BOM'lu kaydedilmelidir.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\build.ps1
    powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -SkipTests -SkipInstaller
#>
[CmdletBinding()]
param(
    [switch]$SkipTests,
    [switch]$SkipInstaller,
    [switch]$Clean
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Write-Step([string]$Message) {
    Write-Host ''
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Invoke-Native {
    param([string]$FilePath, [string[]]$Arguments)
    # PS 5.1: yerel komutların stderr çıktısı 'Stop' altında hata sayılmasın; çıkış koduna bakılır.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $FilePath @Arguments
    } finally {
        $ErrorActionPreference = $prev
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Komut başarısız oldu (çıkış kodu $LASTEXITCODE): $FilePath $($Arguments -join ' ')"
    }
}

$Python = Join-Path $Root '.venv\Scripts\python.exe'

# --- (a) Sanal ortam ve bağımlılıklar --------------------------------------------------------
Write-Step 'Sanal ortam ve bağımlılıklar hazırlanıyor'
if (-not (Test-Path $Python)) {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        Invoke-Native 'py' @('-3.12', '-m', 'venv', '.venv')
    } else {
        Invoke-Native 'python' @('-m', 'venv', '.venv')
    }
}
Invoke-Native $Python @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '--upgrade', 'pip')
Invoke-Native $Python @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-e', '.[dev,build]')

$Version = (& $Python -c 'import justled; print(justled.__version__)').Trim()
if ($LASTEXITCODE -ne 0 -or -not $Version) { throw 'justled.__version__ okunamadı' }
Write-Host "Sürüm: $Version"

# --- (b) Paketlenecek OpenRGB + PawnIO -------------------------------------------------------
Write-Step 'OpenRGB ve PawnIO kontrol ediliyor'
$OpenRgbExe = Join-Path $Root 'vendor\openrgb\OpenRGB.exe'
$PawnIoSetup = Join-Path $Root 'vendor\pawnio\PawnIO_setup.exe'
if (-not (Test-Path $OpenRgbExe) -or -not (Test-Path $PawnIoSetup)) {
    Invoke-Native $Python @('scripts\fetch_openrgb.py')
}
if (-not (Test-Path $OpenRgbExe)) { throw "OpenRGB bulunamadı: $OpenRgbExe" }
Write-Host 'vendor\openrgb hazır.'

# Simge yoksa üret
$Icon = Join-Path $Root 'packaging\justled.ico'
if (-not (Test-Path $Icon)) {
    Write-Step 'Uygulama simgesi üretiliyor'
    $env:QT_QPA_PLATFORM = 'offscreen'
    Invoke-Native $Python @('packaging\make_icon.py')
    Remove-Item Env:\QT_QPA_PLATFORM
}

# --- (c) Testler -----------------------------------------------------------------------------
if (-not $SkipTests) {
    Write-Step 'Testler çalıştırılıyor'
    $env:QT_QPA_PLATFORM = 'offscreen'
    try {
        Invoke-Native $Python @('-m', 'pytest', '-q')
    } finally {
        Remove-Item Env:\QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    }
}

# --- (d) PyInstaller -------------------------------------------------------------------------
Write-Step 'PyInstaller ile paketleniyor'
$PyiArgs = @('-m', 'PyInstaller', 'packaging\justled.spec', '--noconfirm',
             '--distpath', 'dist', '--workpath', 'build\pyinstaller')
if ($Clean) { $PyiArgs += '--clean' }
Invoke-Native $Python $PyiArgs

$AppExe = Join-Path $Root 'dist\JustLED\JustLED.exe'
if (-not (Test-Path $AppExe)) { throw "PyInstaller çıktısı bulunamadı: $AppExe" }
if (-not (Test-Path (Join-Path $Root 'dist\JustLED\openrgb\OpenRGB.exe'))) {
    throw 'dist\JustLED\openrgb\OpenRGB.exe eksik; OpenRGB pakete kopyalanmadı.'
}
$SizeMb = [math]::Round(((Get-ChildItem (Join-Path $Root 'dist\JustLED') -Recurse -File |
    Measure-Object -Property Length -Sum).Sum / 1MB), 1)
Write-Host "dist\JustLED hazır ($SizeMb MB)."

# --- (e) Inno Setup --------------------------------------------------------------------------
if ($SkipInstaller) {
    Write-Host 'Kurulum dosyası adımı atlandı (-SkipInstaller).'
    exit 0
}

Write-Step 'Inno Setup derleyicisi (ISCC.exe) aranıyor'
$Iscc = $null
$cmd = Get-Command 'ISCC.exe' -ErrorAction SilentlyContinue
if ($cmd) { $Iscc = $cmd.Source }
if (-not $Iscc) {
    $candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'),
        (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'),
        (Join-Path $env:ProgramFiles 'Inno Setup 7\ISCC.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 7\ISCC.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 7\ISCC.exe')
    )
    foreach ($c in $candidates) {
        if ($c -and (Test-Path $c)) { $Iscc = $c; break }
    }
}

if (-not $Iscc) {
    Write-Host ''
    Write-Host 'Inno Setup 6 bulunamadı; kurulum dosyası oluşturulmadı.' -ForegroundColor Yellow
    Write-Host 'Kurmak için şunlardan birini kullanın:'
    Write-Host '  winget install --id JRSoftware.InnoSetup -e'
    Write-Host '  veya https://jrsoftware.org/isdl.php adresinden indirin.'
    Write-Host 'Sonra bu betiği yeniden çalıştırın.'
    exit 0
}

Write-Host "ISCC: $Iscc"
Write-Step 'Kurulum dosyası derleniyor'
Invoke-Native $Iscc @("/DAppVersion=$Version", '/Q', 'packaging\installer.iss')
$Setup = Join-Path $Root "dist\JustLED-Setup-$Version.exe"
if (-not (Test-Path $Setup)) { throw "Kurulum dosyası bulunamadı: $Setup" }
$SetupMb = [math]::Round((Get-Item $Setup).Length / 1MB, 1)
Write-Host ''
Write-Host "Tamamlandı: $Setup ($SetupMb MB)" -ForegroundColor Green
