param(
    [ValidatePattern('^[A-Za-z0-9_.-]+@[A-Za-z0-9][A-Za-z0-9.-]*$')][string]$Server = 'user@your-server-ip',
    [ValidateSet('all', 'frontend', 'backend')][string]$Target = 'all'
)

$ErrorActionPreference = 'Stop'
$ReleaseId = [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0, 6)
$Package = Join-Path ([IO.Path]::GetTempPath()) "$ReleaseId.zip"
$RemoteRoot = '~/elderly-care-agent'

try {
    python (Join-Path $PSScriptRoot 'package.py') $Package
    if ($LASTEXITCODE -ne 0) { throw 'Could not package the release.' }
    $Digest = (Get-FileHash -LiteralPath $Package -Algorithm SHA256).Hash.ToLowerInvariant()
    scp -o StrictHostKeyChecking=yes $Package "${Server}:elderly-care-agent/incoming/$ReleaseId.zip"
    if ($LASTEXITCODE -ne 0) { throw 'Upload failed.' }
    # Inspect the uploaded archive before executing its installer.
    $Install = "cd $RemoteRoot && printf '%s  %s\n' $Digest incoming/$ReleaseId.zip | sha256sum -c - && unzip -p incoming/$ReleaseId.zip deploy/install-release.sh | sh -s -- $ReleaseId $Target"
    ssh -t -o StrictHostKeyChecking=yes $Server $Install
    if ($LASTEXITCODE -ne 0) { throw 'Remote release failed. Check the output above.' }
} finally {
    if (Test-Path -LiteralPath $Package) { Remove-Item -LiteralPath $Package }
}
