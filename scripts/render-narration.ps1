# Offline narration from fictional presentation text. No microphone or network.
$ErrorActionPreference = 'Stop'
$projectDirectory = Split-Path -Parent $PSScriptRoot
$segmentsPath = Join-Path $projectDirectory '.work\media\narration-segments.json'
$audioDirectory = Join-Path $projectDirectory '.work\media\audio'
$segments = Get-Content -LiteralPath $segmentsPath -Raw | ConvertFrom-Json
if ($segments.Count -ne 9) { throw 'Expected the reviewed nine-scene storyboard.' }
[IO.Directory]::CreateDirectory($audioDirectory) | Out-Null
Add-Type -AssemblyName System.Speech
$synthesizer = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $selected = $synthesizer.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'en' } | Select-Object -First 1
    if (-not $selected) { throw 'An installed English Windows voice is required.' }
    $synthesizer.SelectVoice($selected.VoiceInfo.Name)
    $synthesizer.Rate = 0
    foreach ($segment in $segments) {
        $outputPath = Join-Path $audioDirectory ('scene-{0:d2}.wav' -f [int]$segment.id)
        $synthesizer.SetOutputToWaveFile($outputPath)
        $synthesizer.Speak([string]$segment.text)
        $synthesizer.SetOutputToNull()
    }
    [pscustomobject]@{Scenes=$segments.Count;Voice=$selected.VoiceInfo.Name;NetworkRequests=0} | ConvertTo-Json
} finally { $synthesizer.Dispose() }
