param(
    [Parameter(Mandatory = $true)][string]$OutputCsv,
    [ValidateRange(1, 30)][int]$Runs = 30,
    [string]$ResultsRoot = (Join-Path $env:USERPROFILE 'Desktop\2026Paper\QDGP\Paper2025GECCO\Paper2025GECCO\NewResults3'),
    [string]$JdkHome = (Join-Path $env:USERPROFILE '.jdks\openjdk-26.0.1')
)

$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..\..\..')).Path
$javac = Join-Path $JdkHome 'bin\javac.exe'
$java = Join-Path $JdkHome 'bin\java.exe'
foreach ($tool in @($javac, $java)) {
    if (-not (Test-Path -LiteralPath $tool -PathType Leaf)) { throw "Missing JDK executable: $tool" }
}
$results = (Resolve-Path -LiteralPath $ResultsRoot).Path
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputCsv)
if ((Test-Path -LiteralPath $output) -or -not (Test-Path -LiteralPath (Split-Path -Parent $output))) {
    throw "Output must be a new CSV in an existing directory: $output"
}

$classes = Join-Path ([System.IO.Path]::GetTempPath()) ('qdgp-archive-voting-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $classes | Out-Null
try {
    $classpath = "$project\bin;$project\libraries\*"
    $source = Join-Path $PSScriptRoot 'ArchiveVotingEnsembleStudy.java'
    & $javac -encoding UTF-8 -proc:none '-Xprefer:source' -sourcepath "$project\src" -classpath $classpath -d $classes $source
    if ($LASTEXITCODE -ne 0) { throw 'Ensemble study compilation failed.' }
    & $java -classpath "$classes;$classpath" mengxu.algorithm.MAPElites.GridMapElites.ArchiveVotingEnsembleStudy `
        $results $output $Runs
    if ($LASTEXITCODE -ne 0) { throw 'Ensemble study failed.' }
    Write-Output "Results: $output"
} finally {
    Remove-Item -LiteralPath $classes -Recurse -Force
}
