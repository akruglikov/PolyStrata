# Emit engine arguments for the Qwen4 RTX 5060 Ti measurements.
# Capture as an array, then append to the engine command with @flags.
[CmdletBinding()]
param(
    [ValidateSet(11000, 12500, 13750)]
    [int]$BudgetMiB = 12500,
    [ValidateRange(0, 65535)]
    [int]$Gpu = 0,
    [ValidateSet(4, 8)]
    [int]$ExpertSwaps = 4
)

$ErrorActionPreference = "Stop"
$vocab = (Resolve-Path -LiteralPath "$PSScriptRoot/../../terminal/data/draft_vocab_cyrillic.bin").Path
$reading = nvidia-smi "--id=$Gpu" --query-gpu=memory.free --format=csv,noheader,nounits
$free = 0
if ($LASTEXITCODE -ne 0 -or @($reading).Count -ne 1 -or ![int]::TryParse($reading, [ref]$free)) {
    throw "Could not read free VRAM on GPU $Gpu."
}
$required = $BudgetMiB + 1100
if ($free -lt $required) {
    throw "GPU $Gpu has $free MiB free. This profile requires at least $required MiB."
}

@("--expert-swaps", "$ExpertSwaps", "--draft-cache-boost", "3",
  "--max-vram-mib", "$BudgetMiB", "--draft-vocab-file", $vocab)
