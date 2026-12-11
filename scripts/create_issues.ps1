# Creates one GitHub issue per spec in docs/specs/, in file order.
# Run from the repo root:  .\scripts\create_issues.ps1
# Needs GitHub CLI: winget install GitHub.cli ; then: gh auth login

$ErrorActionPreference = 'Stop'

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Error "GitHub CLI not found. Install: winget install GitHub.cli ; then run: gh auth login"
}

$labels = @{
    'spec' = '5319e7'; 'backend' = '1d76db'; 'frontend' = '0e8a16'; 'quality' = 'fbca04'
    'devops' = 'c5def5'; 'docs' = 'bfd4f2'; 'must' = 'b60205'; 'stretch' = 'd4c5f9'
}
foreach ($name in $labels.Keys) {
    gh label create $name --color $labels[$name] --force | Out-Null
}

$utf8NoBom = New-Object System.Text.UTF8Encoding $false
$specDir = Join-Path $PSScriptRoot '..\docs\specs'

Get-ChildItem -Path $specDir -Filter *.md | Sort-Object Name | ForEach-Object {
    $lines = Get-Content -Path $_.FullName -Encoding UTF8
    $title = $lines[0] -replace '^#\s*', ''

    $area = 'backend'
    if ($title -match '^\[(\w+)\]') { $area = $Matches[1] }

    $priority = 'must'
    if (($lines -join "`n") -match 'Priority:\*\* stretch') { $priority = 'stretch' }

    $body = (($lines | Select-Object -Skip 1) -join "`n") + "`n`nSpec file: ``docs/specs/$($_.Name)``"

    $tmp = [System.IO.Path]::GetTempFileName()
    [System.IO.File]::WriteAllText($tmp, $body, $utf8NoBom)
    gh issue create --title $title --body-file $tmp --label "spec,$area,$priority"
    Remove-Item $tmp
}
