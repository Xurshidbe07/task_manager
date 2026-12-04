# Tailwind CSS'ni yig'ish (Node.js talab qilinmaydi).
#
# Birinchi marta Tailwind standalone CLI'ni yuklab oladi, keyin
# app/web/static/css/app.css faylini minify qilib qayta yozadi.
#
# Ishlatish:  .\scripts\build_css.ps1

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$toolsDir = Join-Path $root ".tools"
$tailwind = Join-Path $toolsDir "tailwindcss.exe"

if (-not (Test-Path $tailwind)) {
    New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
    Write-Host "Tailwind CLI yuklanmoqda..."
    Invoke-WebRequest `
        -Uri "https://github.com/tailwindlabs/tailwindcss/releases/download/v3.4.17/tailwindcss-windows-x64.exe" `
        -OutFile $tailwind `
        -UseBasicParsing
}

Push-Location $root
try {
    & $tailwind `
        -c tailwind.config.js `
        -i app/web/static/css/input.css `
        -o app/web/static/css/app.css `
        --minify
    if ($LASTEXITCODE -ne 0) {
        throw "Tailwind build failed with exit code $LASTEXITCODE"
    }
    $size = (Get-Item "app/web/static/css/app.css").Length
    Write-Host "Tayyor: app/web/static/css/app.css ($([math]::Round($size / 1024, 1)) KB)"
}
finally {
    Pop-Location
}
