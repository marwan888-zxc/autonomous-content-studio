# Run by Marwan: saves the Telegram bot token from the clipboard into secrets\.env (the token never goes through chat).
$t = (Get-Clipboard -Raw)
if ($t) { $t = $t.Trim() }
if ($t -match '^\d{6,}:[A-Za-z0-9_-]{30,}$') {
    $f = Join-Path (Split-Path -Parent $PSScriptRoot) 'secrets\.env'
    $body = "# Byte Tales HQ secrets (written by Marwan)`r`nTELEGRAM_BOT_TOKEN=$t`r`n"
    [IO.File]::WriteAllText($f, $body, (New-Object Text.UTF8Encoding $false))
    Set-Clipboard -Value ' '
    Write-Host ''
    Write-Host '  OK - token saved. Go back to Claude and say: saved' -ForegroundColor Green
} else {
    Write-Host ''
    Write-Host '  The clipboard does not contain a Telegram bot token.' -ForegroundColor Yellow
    Write-Host '  In Telegram, click the orange token in the BotFather message (it copies), then run this again.' -ForegroundColor Yellow
}
Write-Host ''
Read-Host '  Press Enter to close'
