[CmdletBinding()]
param(
    [ValidateRange(1,128)][int]$Jobs = 2,
    [switch]$Offline,
    [ValidateSet("all","next","parallel","profiler","instrumented","optimized","optimized-instrumented","comparison","reference-014","geometry","shader","isolation","diagnostics","reference-014-instrumented","reference-015","audio020","jit020","graphics020","optimized-lto","legacy-isolation","reference-020","dynarec030","microcode030","rspvec030","display030","reference-030","alloc040","fastmem040","rspaudio040","tmem040","ucode040","reference-040","native050","dynmem050","const050","cache050","rsp050","readback050","reference-050","spill060","fusion060","dispatch060","tier060","pipeline060","reference-rsp","optimized-rsp","rsp-comparison","adaptive-cpu","hot060","region060","ssa060","ssa070","ssa071","ssa072","ssa080","reference-072","reference-072-eager","reference-071","reference-060-eager","safe-cpu","ssa-eager","reference-060","experimental-080","recovery","recovery-ablation","comparison-051","candidate-fbconv","without-gl-state-instrumented","without-native050","without-dynmem050","without-const050","without-cache050","without-rsp050","without-readback050")][string]$Target = "comparison-051"
)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    if ($Offline) { docker image inspect retro64-build:0.1.1 | Out-Null }
    else { docker build --platform linux/amd64 -f docker/Dockerfile -t retro64-build:0.1.1 . }
    if ($LASTEXITCODE -ne 0) { throw "Falha ao preparar imagem Docker" }
    $root = (Get-Location).Path
    $buildArgs = @("--jobs", "$Jobs", "--target", $Target)
    $networkArgs = @()
    if ($Offline) { $buildArgs += "--offline"; $networkArgs = @("--network", "none") }
    docker run --rm @networkArgs --platform linux/amd64 -e HOME=/tmp -v "${root}:/project" retro64-build:0.1.1 python3 scripts/build.py @buildArgs
    if ($LASTEXITCODE -ne 0) { throw "Falha na compilação Retro64 ($LASTEXITCODE)" }
} finally { Pop-Location }
