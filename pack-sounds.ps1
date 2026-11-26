# sounds フォルダの音素材(.wav .mp3 .ogg .m4a)と settings.json を sounds/sounds.js にまとめる。
# index.html はこの sounds.js を読みこむので、ファイルを直接ダブルクリックで開いても音が鳴る。
$ErrorActionPreference = 'Stop'
$dir = Join-Path $PSScriptRoot 'sounds'
if (-not (Test-Path $dir)) { New-Item -ItemType Directory $dir | Out-Null }

$settings = '{}'
$settingsPath = Join-Path $dir 'settings.json'
if (Test-Path $settingsPath) {
  $settings = [IO.File]::ReadAllText($settingsPath, [Text.Encoding]::UTF8)
  try { $null = $settings | ConvertFrom-Json } catch { Write-Host "settings.json の書き方がまちがっています: $_" -ForegroundColor Red; exit 1 }
}

$files = Get-ChildItem $dir -File | Where-Object { $_.Extension -match '^\.(wav|mp3|ogg|m4a)$' } | Sort-Object Name
$sb = New-Object Text.StringBuilder
[void]$sb.Append("// pack-sounds.ps1 が作ったファイル。手で書きかえないでください。`n")
[void]$sb.Append("window.SOUND_PACK={settings:$settings,files:{`n")
$seen = @{}
foreach ($f in $files) {
  $name = $f.BaseName
  if ($seen.ContainsKey($name)) { Write-Host "  同じ名前が2つあります(あとの方を無視): $($f.Name)" -ForegroundColor Yellow; continue }
  $seen[$name] = $true
  $b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($f.FullName))
  [void]$sb.Append("`"$name`":`"$b64`",`n")
  Write-Host ("  {0,-22} {1,8:N0} KB" -f $f.Name, ($f.Length / 1KB))
}
[void]$sb.Append("}};`n")
$out = Join-Path $dir 'sounds.js'
[IO.File]::WriteAllText($out, $sb.ToString(), (New-Object Text.UTF8Encoding($false)))
Write-Host ("{0} 個の音を sounds\sounds.js にまとめました。ゲームを開き直すと反映されます。" -f $seen.Count) -ForegroundColor Green
