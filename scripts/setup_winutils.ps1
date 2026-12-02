# Optional Windows helper: fetch Hadoop winutils so Spark can read MinIO via S3A.
# This is only needed when running Spark on Windows. The containerised Spark
# environment used from Phase 4 runs on Linux and does not need it.

$ErrorActionPreference = "Stop"
$target = Join-Path (Join-Path $PSScriptRoot "..") ".hadoop\bin"
New-Item -ItemType Directory -Path $target -Force | Out-Null

$base = "https://raw.githubusercontent.com/kontext-tech/winutils/master/hadoop-3.3.1/bin"
foreach ($file in @("winutils.exe", "hadoop.dll")) {
    $destination = Join-Path $target $file
    if (-not (Test-Path -LiteralPath $destination)) {
        Invoke-WebRequest -Uri "$base/$file" -OutFile $destination -TimeoutSec 60
        Write-Output "downloaded $file"
    }
}

$hadoopHome = (Resolve-Path (Join-Path $target "..")).Path
Write-Output ""
Write-Output "Hadoop helpers installed in $target"
Write-Output "Set these in the current shell before running Spark on Windows:"
Write-Output "  `$env:HADOOP_HOME = `"$hadoopHome`""
Write-Output "  `$env:PATH = `"$hadoopHome\bin;`$env:PATH`""
