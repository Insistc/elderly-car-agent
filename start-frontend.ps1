$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot 'prototype')
try {
    npm run dev
} finally {
    Pop-Location
}
