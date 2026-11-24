# Re-run the baseline environment inspection and print tool versions.
$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor
$gpu = Get-CimInstance Win32_VideoController
"OS: $($os.Caption) $($os.Version) Build $($os.BuildNumber)"
"CPU: $($cpu.Name) | Cores: $($cpu.NumberOfCores) | Logical: $($cpu.NumberOfLogicalProcessors)"
"RAM total GB: $([math]::Round($os.TotalVisibleMemorySize/1MB,2)) | free GB: $([math]::Round($os.FreePhysicalMemory/1MB,2))"
$gpu | ForEach-Object { "GPU: $($_.Name) | Driver: $($_.DriverVersion)" }
foreach ($tool in @('git','python','node','npm.cmd','npx.cmd','docker','ollama','ffmpeg','gh')) {
  $command = Get-Command $tool -ErrorAction SilentlyContinue
  if ($command) { "$tool : $($command.Source)" } else { "$tool : NOT FOUND" }
}
