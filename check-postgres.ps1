$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
docker compose exec -T db createdb -U postgres market_test
if ($LASTEXITCODE) {throw 'A new isolated market_test database is required'}
docker compose exec -T api sh -ec 'TEST_DATABASE_URL="${DATABASE_URL%/*}/market_test" python -m pytest -q'
if ($LASTEXITCODE) {throw 'Tests failed. Inspect market_test.'}
docker compose exec -T db dropdb -U postgres market_test
if ($LASTEXITCODE) {throw 'Test database cleanup failed'}
