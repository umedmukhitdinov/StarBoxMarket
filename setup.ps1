$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
[void][IO.Directory]::CreateDirectory((Join-Path $PWD '.local'))
if (!(Test-Path .env)) {
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
  $lines = foreach ($key in 'CONTACT_KEY','POSTGRES_PASSWORD','DEMO_BUYER','DEMO_SECOND','DEMO_SELLER','DEMO_VENDOR','DEMO_STAFF','DEMO_ADMIN') {
    $bytes = New-Object byte[] 18
    $rng.GetBytes($bytes)
    $key + '=' + ([BitConverter]::ToString($bytes)).Replace('-','').ToLowerInvariant()
  }
  $lines | Set-Content -Encoding ascii .env
}
if (!(Select-String -Quiet -Path .env -Pattern '^CONTACT_KEY=')) {
  $keyBytes = New-Object byte[] 32
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($keyBytes)
  Add-Content -Encoding ascii .env ('CONTACT_KEY=' + ([BitConverter]::ToString($keyBytes)).Replace('-',''))
}
