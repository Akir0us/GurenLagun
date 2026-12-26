param(
    [string]$TargetDir = "$env:LOCALAPPDATA\GurenLagun",
    [switch]$SkipDesktopShortcut,
    [switch]$NoLaunch
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (Test-Path (Join-Path $ScriptDir 'GurenLagun.exe')) {
    $SourceRoot = $ScriptDir
} elseif (Test-Path (Join-Path (Split-Path -Parent $ScriptDir) 'run.py')) {
    $SourceRoot = Split-Path -Parent $ScriptDir
} else {
    Write-Error "Не найдены файлы GurenLagun рядом со скриптом: $ScriptDir"
    exit 1
}

$IsBundled = Test-Path (Join-Path $SourceRoot '_internal')
Write-Host "=== Установка GurenLagun ===" -ForegroundColor Cyan
Write-Host "Источник : $SourceRoot (автономная сборка: $IsBundled)"
Write-Host "Папка    : $TargetDir"

New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null

# 1. Копирование программы (без перезаписи пользовательских .env и data/)
$ExcludeTop = @('.env', 'data', 'tmp', '.git', '__pycache__', 'dist', 'build')
Get-ChildItem -LiteralPath $SourceRoot -Force | Where-Object {
    $ExcludeTop -notcontains $_.Name
} | ForEach-Object {
    $dst = Join-Path $TargetDir $_.Name
    if ($_.PSIsContainer) {
        if (Test-Path $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
        Copy-Item -LiteralPath $_.FullName -Destination $dst -Recurse -Force
    } else {
        Copy-Item -LiteralPath $_.FullName -Destination $dst -Force
    }
}

$DataDir = Join-Path $TargetDir 'data'
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

# Если установка из исходников (без PyInstaller _internal) — ставим зависимости Python при наличии
if (-not $IsBundled) {
    $ReqFile = Join-Path $TargetDir 'requirements.txt'
    $PyExe = Get-Command python -ErrorAction SilentlyContinue
    if ($PyExe -and (Test-Path $ReqFile)) {
        Write-Host "Устанавливаю зависимости Python (requirements.txt)..." -ForegroundColor Yellow
        & $PyExe.Source -m pip install -r $ReqFile
    } elseif (-not $PyExe) {
        Write-Warning "Python 3.10-3.12 не найден в PATH. Для запуска из исходников установите Python и выполните: pip install -r requirements.txt"
    }
}

# 2. Установка плагина в Antigravity (~/.gemini/config/plugins/guren-lagun)
$PluginSrc = $null
foreach ($cand in @(
    (Join-Path $SourceRoot 'plugin'),
    (Join-Path $SourceRoot 'source_open\plugin'),
    (Join-Path $SourceRoot '_internal\plugin')
)) {
    if (Test-Path (Join-Path $cand 'plugin.json')) {
        $PluginSrc = $cand
        break
    }
}
if ($PluginSrc) {
    $PluginDst = Join-Path $env:USERPROFILE '.gemini\config\plugins\guren-lagun'
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $PluginDst) | Out-Null
    if (Test-Path $PluginDst) { Remove-Item -LiteralPath $PluginDst -Recurse -Force }
    Copy-Item -LiteralPath $PluginSrc -Destination $PluginDst -Recurse -Force
    Write-Host "Плагин Antigravity установлен: $PluginDst" -ForegroundColor Green
}

# 3. Ярлыки
$ExePath = Join-Path $TargetDir 'GurenLagun.exe'
$IconPath = Join-Path $TargetDir 'assets\icon.ico'
if (-not (Test-Path $IconPath)) {
    $altIcon = Join-Path $TargetDir '_internal\assets\icon.ico'
    if (Test-Path $altIcon) { $IconPath = $altIcon }
}

if (Test-Path $ExePath) {
    $Wsh = New-Object -ComObject WScript.Shell
    $StartDir = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\GurenLagun'
    New-Item -ItemType Directory -Force -Path $StartDir | Out-Null

    foreach ($sc in @(
        @{ Path = (Join-Path $StartDir 'GurenLagun.lnk'); Args = '--menu' },
        @{ Path = (Join-Path $StartDir 'GurenLagun (Пульт).lnk'); Args = '--profile mini_deck' }
    )) {
        $s = $Wsh.CreateShortcut($sc.Path)
        $s.TargetPath = $ExePath
        $s.Arguments = $sc.Args
        $s.WorkingDirectory = $TargetDir
        if (Test-Path $IconPath) { $s.IconLocation = $IconPath }
        $s.Save()
    }
    if (-not $SkipDesktopShortcut) {
        $DeskLnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'GurenLagun.lnk'
        $s = $Wsh.CreateShortcut($DeskLnk)
        $s.TargetPath = $ExePath
        $s.Arguments = '--menu'
        $s.WorkingDirectory = $TargetDir
        if (Test-Path $IconPath) { $s.IconLocation = $IconPath }
        $s.Save()
    }
    Write-Host "Ярлыки созданы в меню Пуск." -ForegroundColor Green
}

# 4. Проверка и запуск
if ($IsBundled -and (Test-Path $ExePath)) {
    Write-Host "Проверяю сборку (--check)..." -ForegroundColor Cyan
    & $ExePath --check
    if (-not $NoLaunch) {
        Write-Host "Готово! Перезапустите Antigravity, чтобы подхватился плагин. Запускаю меню GurenLagun..." -ForegroundColor Green
        Start-Process -FilePath $ExePath -ArgumentList '--menu' -WorkingDirectory $TargetDir
    }
} elseif (-not $NoLaunch) {
    Write-Host "Готово! Перезапустите Antigravity и запустите GurenLagun.exe --menu" -ForegroundColor Green
}
