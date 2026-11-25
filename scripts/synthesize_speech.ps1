<#
.SYNOPSIS
Creates a local 16 kHz mono PCM WAV from text for offline STT evaluation.

.DESCRIPTION
Uses the installed Windows System.Speech voices. No network service is used.
This is only a deterministic test-fixture generator; it is not NAI speech
generation and must not be used to claim Sesame TTS works.
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Text,
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [string]$VoiceName = "Microsoft David Desktop"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech

$directory = Split-Path -Parent $OutputPath
if (-not [string]::IsNullOrEmpty($directory)) {
    New-Item -ItemType Directory -Force -Path $directory | Out-Null
}

$synthesizer = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $synthesizer.SelectVoice($VoiceName)
    $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(
        16000,
        [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
        [System.Speech.AudioFormat.AudioChannel]::Mono
    )
    $synthesizer.SetOutputToWaveFile($OutputPath, $format)
    $synthesizer.Speak($Text)
} finally {
    $synthesizer.Dispose()
}

if (-not (Test-Path $OutputPath)) { throw "Synthesizer did not create $OutputPath" }
Write-Output $OutputPath
