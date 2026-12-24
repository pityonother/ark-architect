#Requires -Version 7.0
# Render the checked-in guide using its local evidence folder. Never copy game assets.
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Folder
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Path $PSScriptRoot
$guide = Join-Path $repo 'docs/hammer-skin-source.md'
$layout = Join-Path $repo 'work/devkit/rose-map/source.html'
$folderPath = (Resolve-Path -LiteralPath $Folder).Path
$source = (ConvertFrom-Markdown -Path $guide).Html
$wrapper = Get-Content -LiteralPath $layout -Raw -Encoding utf8
if ($source -notmatch '<h2 ' -or $wrapper -notmatch '<!--SOURCE-->') {
    throw '文档结构和阅读模板不兼容。'
}
foreach ($link in [regex]::Matches($wrapper,'(?:href|src)="([^"]+)"')) {
    $file = Join-Path $folderPath $link.Groups[1].Value
    if ((Split-Path $file -Leaf) -ne '原版模板锤皮肤逻辑.md' -and -not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "缺少引用文件 $file"
    }
}
Copy-Item -LiteralPath $guide -Destination (Join-Path $folderPath '原版模板锤皮肤逻辑.md')
$wrapper.Replace('<!--SOURCE-->', $source) | Set-Content -LiteralPath (Join-Path $folderPath '原版模板锤皮肤逻辑.html') -Encoding utf8NoBOM
