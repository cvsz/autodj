# Restore the verified portable NSIS distribution into an isolated directory.
# No package install scripts, executable installers, or system changes.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Destination,
    [string]$PackagePath
)
$ErrorActionPreference = 'Stop'
# Published package verification: https://community.chocolatey.org/packages/nsis.portable/3.13.0
# Source archive checksum: https://github.com/mkevenaar/chocolatey-packages/blob/master/automatic/nsis.portable/legal/VERIFICATION.txt
$packageHash = 'c3597a5bbb40521bad9e762b3175b8bcde4768fb8a51376471a3d8293a2e86f2'
$payloadHash = 'ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8'
if (Test-Path -LiteralPath $Destination) { throw 'NSIS destination must not already exist' }
New-Item -ItemType Directory -Path $Destination | Out-Null
$root = (Resolve-Path -LiteralPath $Destination).Path
if (-not $PackagePath) {
    $PackagePath = Join-Path $root 'nsis.portable.3.13.0.nupkg'
    $url = 'https://community.chocolatey.org/api/v2/package/nsis.portable/3.13.0'
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        try {
            Invoke-WebRequest -Uri $url -OutFile $PackagePath -TimeoutSec 60 -MaximumRedirection 5
            break
        } catch {
            if ($attempt -eq 3) { throw }
            Start-Sleep -Seconds (2 * $attempt)
        }
    }
}
if ((Get-FileHash -LiteralPath $PackagePath -Algorithm SHA256).Hash -ne $packageHash) {
    throw 'Portable NSIS package SHA256 mismatch'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$payload = Join-Path $root 'nsis-3.13.zip'
$archive = [IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $PackagePath).Path)
try {
    $entries = @($archive.Entries | Where-Object {$_.FullName -ceq 'tools/nsis-3.13.zip'})
    if ($entries.Count -ne 1 -or $entries[0].Length -ne 2363925) {
        throw 'Unexpected NSIS package payload'
    }
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entries[0], $payload, $false)
} finally {
    $archive.Dispose()
}
if ((Get-FileHash -LiteralPath $payload -Algorithm SHA256).Hash -ne $payloadHash) {
    throw 'Portable NSIS distribution SHA256 mismatch'
}
[IO.Compression.ZipFile]::ExtractToDirectory($payload, $root)
$nsisRoot = Join-Path $root 'nsis-3.13'
$compiler = Join-Path $nsisRoot 'Bin\makensis.exe'
if (-not (Test-Path -LiteralPath $compiler -PathType Leaf)) { throw 'Verified NSIS compiler not found' }
$env:NSISDIR = $nsisRoot
if ($env:GITHUB_ENV) {
    "NSISDIR=$nsisRoot" | Out-File -LiteralPath $env:GITHUB_ENV -Encoding utf8 -Append
}
Write-Output $compiler
