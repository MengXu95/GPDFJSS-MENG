param(
    [switch]$Preflight,
    [switch]$Resume,
    [switch]$PrepareIdea,
    [string]$JdkHome = "$env:USERPROFILE\.jdks\openjdk-26.0.1",
    [string]$ResultsRoot = 'D:\research\Response\ACM-TELO-2025-90\revision-results\experiment-C-qdgpf-dc-v1'
)

$ErrorActionPreference = 'Stop'
if ($PrepareIdea -and ($Preflight -or $Resume)) { throw 'Use -PrepareIdea on its own.' }
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..\..\..\..')).Path
$study = (Resolve-Path -LiteralPath $ResultsRoot).Path
$ideaOutput = Join-Path $project 'out\production\GPDFJSS-MENG'
$certificate = Join-Path $study 'io-recovery-v1\compatibility.properties'
$config = Join-Path $study 'test\resolved-test.properties'
$java = Join-Path $JdkHome 'bin\java.exe'
$javac = Join-Path $JdkHome 'bin\javac.exe'
foreach ($file in @($java, $javac, $certificate, $config)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required file not found: $file" }
}
if (-not (Test-Path -LiteralPath $ideaOutput -PathType Container)) {
    throw "Original IDEA compiled classes are missing: $ideaOutput"
}

$jars = @(Get-ChildItem -LiteralPath (Join-Path $project 'libraries') -File -Filter '*.jar' |
    Where-Object Name -NotMatch 'javadoc' | ForEach-Object FullName)
$deps = (@($ideaOutput, (Join-Path $project 'bin')) + $jars) -join ';'
function Compile-EntryPoint([string]$Destination) {
    & $javac -encoding UTF-8 -proc:none -implicit:none -cp $deps -d $Destination `
        (Join-Path $PSScriptRoot 'DcSampledTest.java')
    if ($LASTEXITCODE -ne 0) { throw 'Sampled-test entry point failed to compile.' }
}
if ($PrepareIdea) {
    Compile-EntryPoint $ideaOutput
    Write-Output 'IDEA entry point compiled. No simulations run.'
    return
}

$overlay = Join-Path ([IO.Path]::GetTempPath()) ('dc-sampled-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $overlay | Out-Null
try {
    Compile-EntryPoint $overlay
    $args = @((Join-Path $study 'sampled-test-v1'), '--config', $config)
    if ($Preflight) { $args += '--dry-run' }
    if ($Resume) { $args += '--resume' }
    Push-Location -LiteralPath $project
    try {
        & $java -Xmx4g "-Ddc.io.compatibility=$certificate" -cp "$overlay;$deps" `
            mengxu.algorithm.MAPElites.GridMapElites.DescriptorSensitivityGPQD.DcSampledTest @args
        if ($LASTEXITCODE -ne 0) { throw "Sampled-test runner exited with code $LASTEXITCODE." }
    } finally {
        Pop-Location
    }
} finally {
    $generatedDirectory = (Resolve-Path -LiteralPath $overlay).Path
    Remove-Item -LiteralPath $generatedDirectory -Recurse
}
