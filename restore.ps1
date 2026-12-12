$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$stamp = [guid]::NewGuid().ToString('N')
$dbName = "restore_$stamp"
$dump = "/tmp/$stamp.dump"
function Invoke-DatabaseCommand {
    docker compose exec -T db @args
    if ($LASTEXITCODE) {throw "Database command failed"}
}
Invoke-DatabaseCommand pg_dump -U postgres -Fc -f $dump market
docker compose cp "db:$dump" ".local/$stamp.dump"
if ($LASTEXITCODE) { throw 'Copy failed' }
Invoke-DatabaseCommand createdb -U postgres $dbName
Invoke-DatabaseCommand pg_restore -U postgres -e -d $dbName $dump
Invoke-DatabaseCommand psql -U postgres -d $dbName -v ON_ERROR_STOP=1 -c 'SELECT version_num FROM alembic_version; SELECT count(*) FROM offers; SELECT count(*) FROM reservations;'
Write-Output "Restored database $dbName, backup .local/$stamp.dump"
