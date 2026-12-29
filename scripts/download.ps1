# Optional local setup. Download archives only, never run system installers.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1"
function Get-LocalServer($url, $digest, $name, $parts) {
    $zip = ".local\$name.zip"
    if (!(Test-Path $zip) -or (Get-FileHash $zip).Hash -ne $digest) {
        curl.exe -fLSs --retry 2 -o "$zip.part" $url
        if ($LASTEXITCODE -or (Get-FileHash "$zip.part").Hash -ne $digest) {
            throw "Could not verify $name. Do not run it."
        }
        Move-Item -LiteralPath "$zip.part" -Destination $zip -Force
    }
    Write-Host "$name archive verified"
    tar.exe -xf $zip -C .local\bin @parts
    if ($LASTEXITCODE) { throw "Could not unpack $name" }
}
Get-LocalServer 'https://get.enterprisedb.com/postgresql/postgresql-16.16-4-windows-x64-binaries.zip' '0e826c1a89861d42ebd2cbbb39a98a6ee500e5a4777851b28649351813a9dd96' 'pg' @('pgsql/bin','pgsql/share','pgsql/lib')
Get-LocalServer 'https://fastdl.mongodb.org/windows/mongodb-windows-x86_64-8.0.18.zip' '0e579ddfdc69d3733f42fee725b5478f22d3e2879f9e454c22d124512123039e' 'mongo' @('*/bin/mongod.exe')
