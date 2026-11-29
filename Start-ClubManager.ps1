param(
    [string]$Database = '',
    [int]$Port = 8765,
    [string]$ListenAddress = '127.0.0.1'
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$bundledCandidates = Get-ChildItem -LiteralPath 'C:\Program Files\WindowsApps' -Directory -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending |
    ForEach-Object { Join-Path $_.FullName 'dependencies\python\python.exe' } |
    Where-Object { Test-Path -LiteralPath $_ }
$taskPython = $bundledCandidates | Select-Object -First 1
if (-not $taskPython) {
    $taskPython = (Get-Command python -ErrorAction Stop).Source
}
& $taskPython -c 'import openpyxl, pypdf, PIL'
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Instale as dependências com: python -m pip install -r requirements.txt'
    exit 1
}
$clubArguments = @('-m', 'app.server', '--port', [string]$Port, '--host', $ListenAddress)
if ($Database) { $clubArguments += @('--database', $Database) }
& $taskPython @clubArguments
