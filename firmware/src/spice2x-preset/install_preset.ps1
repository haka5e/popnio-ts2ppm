# popnio-ts2ppm spice2x 프리셋 설치: popnio-ts2ppm_presets.xml 의 템플릿을 spice2x 사용자 프리셋 파일에 넣는다.
# spice2x 가 읽는 곳 (cfg/controller_presets.cpp, util/fileutils.cpp): %APPDATA%\spice2x\spicetools_presets.xml,
# 없고 옛 위치 %APPDATA%\spicetools_presets.xml 이 있으면 그쪽. 이미 있는 파일은 지우지 않고 "popnio-ts2ppm" 로 시작하는 템플릿만 바꿔 끼운다.
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'popnio-ts2ppm_presets.xml'
$new = Join-Path $env:APPDATA 'spice2x\spicetools_presets.xml'
$old = Join-Path $env:APPDATA 'spicetools_presets.xml'
$dst = if (Test-Path $new) { $new } elseif (Test-Path $old) { $old } else { $new }

[xml]$ours = Get-Content $src -Raw -Encoding UTF8
if (Test-Path $dst) {
    [xml]$doc = Get-Content $dst -Raw -Encoding UTF8
    Copy-Item $dst "$dst.bak" -Force
} else {
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    [xml]$doc = '<?xml version="1.0" encoding="UTF-8"?><templates/>'
}
$root = $doc.DocumentElement
foreach ($t in @($root.SelectNodes('template'))) { if ($t.GetAttribute('name').StartsWith('popnio-ts2ppm')) { [void]$root.RemoveChild($t) } }
foreach ($t in $ours.DocumentElement.SelectNodes('template')) { [void]$root.AppendChild($doc.ImportNode($t, $true)) }

$settings = New-Object System.Xml.XmlWriterSettings
$settings.Indent = $true
$settings.Encoding = New-Object System.Text.UTF8Encoding($false)
$w = [System.Xml.XmlWriter]::Create($dst, $settings)
$doc.Save($w); $w.Close()
Write-Host "설치함: $dst"
Write-Host "spicecfg → Pop'n Music → Buttons → Presets → 'popnio-ts2ppm (HID)' → popnio-ts2ppm 줄에서 popnio-ts2ppm 장치 고르고 Apply"
Write-Host "램프: Lights → Auto Match Lights → popnio-ts2ppm"
