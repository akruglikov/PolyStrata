# Emit the full engine argument list for the measured RTX 5060 Ti profile.
# Pass the original Qwen4 config's args array, without the executable.
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string[]]$EngineArgs,
    [ValidateSet(11000, 12500, 13750)]
    [int]$BudgetMiB = 12500,
    [ValidateRange(0, 65535)]
    [int]$Gpu = 0
)

$ErrorActionPreference = "Stop"
$flags = @(& "$PSScriptRoot/profile.ps1" -BudgetMiB $BudgetMiB -Gpu $Gpu -ExpertSwaps 8)
$settings = [ordered]@{ "--threads" = "7" }
for ($i = 0; $i -lt $flags.Count; $i += 2) {
    $settings[$flags[$i]] = $flags[$i + 1]
}

# Replace options in place. Keep all other arguments, including paths with spaces.
$result = for ($i = 0; $i -lt $EngineArgs.Count; $i++) {
    $key = $EngineArgs[$i]
    if ($key.Contains("=") -and $settings.Contains($key.Split("=")[0])) {
        throw "Pass separate name and value arguments for $($key.Split('=')[0])."
    }
    if ($settings.Contains($key)) {
        if ($i + 1 -ge $EngineArgs.Count -or $EngineArgs[$i + 1].StartsWith("--")) {
            throw "Missing value for $key."
        }
        if ($null -eq $settings[$key]) { throw "Duplicate option $key." }
        $key
        $settings[$key]
        $settings[$key] = $null
        $i++
    } else {
        $key
    }
}
$result
foreach ($key in $settings.Keys) {
    if ($null -ne $settings[$key]) {
        $key
        $settings[$key]
    }
}
