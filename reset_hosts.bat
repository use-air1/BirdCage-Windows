@echo off
setlocal

net session >nul 2>&1
if errorlevel 1 (
    echo Requesting Administrator privileges to clear Birdcage entries from Windows hosts...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b 0
)

echo Clearing Birdcage block entries from C:\Windows\System32\drivers\etc\hosts...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$p = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts';" ^
  "$lines = Get-Content -Path $p -ErrorAction Stop;" ^
  "$out = New-Object System.Collections.Generic.List[string];" ^
  "$skip = $false;" ^
  "foreach ($l in $lines) {" ^
  "  $t = $l.Trim();" ^
  "  if ($t -eq '# >>> BIRDCAGE-START >>>') { $skip = $true; continue }" ^
  "  if ($skip) { if ($t -eq '# <<< BIRDCAGE-END <<<') { $skip = $false }; continue }" ^
  "  $out.Add($l)" ^
  "}" ^
  "while ($out.Count -gt 0 -and $out[$out.Count - 1] -eq '') { $out.RemoveAt($out.Count - 1) }" ^
  "Set-Content -Path $p -Value $out -Encoding UTF8;"

ipconfig /flushdns >nul 2>&1
echo.
echo Done! All Birdcage hosts entries have been removed and DNS cache flushed.
pause
endlocal
