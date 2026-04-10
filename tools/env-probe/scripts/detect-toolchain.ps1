[CmdletBinding()]
param(
    [string]$ProjectRoot = ".\"
)

$ErrorActionPreference = "Stop"

function Get-ToolProbe {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Command,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )

    $commandInfo = Get-Command $Command -ErrorAction SilentlyContinue
    if ($null -eq $commandInfo) {
        return @{
            exists = $false
            version = $null
        }
    }

    try {
        $output = & $Command @Arguments 2>&1
        $text = ($output | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE) {
            return @{
                exists = $false
                version = $null
            }
        }

        return @{
            exists = $true
            version = if ([string]::IsNullOrWhiteSpace($text)) { $null } else { $text.Split([Environment]::NewLine)[0].Trim() }
        }
    } catch {
        return @{
            exists = $false
            version = $null
        }
    }
}

$definitions = @(
    @{ key = "docker"; command = "docker"; args = @("--version") },
    @{ key = "dockerCompose"; command = "docker"; args = @("compose", "version") },
    @{ key = "python"; command = "python"; args = @("--version") },
    @{ key = "conda"; command = "conda"; args = @("--version") },
    @{ key = "node"; command = "node"; args = @("--version") },
    @{ key = "pnpm"; command = "pnpm"; args = @("--version") },
    @{ key = "go"; command = "go"; args = @("version") },
    @{ key = "cmake"; command = "cmake"; args = @("--version") }
)

$tools = [ordered]@{}
$toolVersions = [ordered]@{}

foreach ($definition in $definitions) {
    $probe = Get-ToolProbe -Name $definition.key -Command $definition.command -Arguments $definition.args
    $tools[$definition.key] = [bool]$probe.exists
    if ($probe.version) {
        $toolVersions[$definition.key] = [string]$probe.version
    }
}

$result = [ordered]@{
    tools = $tools
    toolVersions = $toolVersions
    java_env = [ordered]@{
        java_on_path = $false
        java_version = $null
        javac_on_path = $false
        javac_version = $null
        java_home = $env:JAVA_HOME
        java_home_valid = $false
        mvn_on_path = $false
        mvnw_usable = $false
    }
}

# 1. java on path
$javaCmd = Get-Command "java" -ErrorAction SilentlyContinue
if ($null -ne $javaCmd) {
    $result.java_env.java_on_path = $true
    try {
        $output = cmd.exe /c "java -version 2>&1"
        $text = ($output | Out-String).Trim()
        if ($text -match 'version "([^"]+)"') {
            $result.java_env.java_version = $matches[1]
        } else {
            $result.java_env.java_version = $text.Split([Environment]::NewLine)[0].Trim()
        }
    } catch {}
}

# 2. javac on path
$javacCmd = Get-Command "javac" -ErrorAction SilentlyContinue
if ($null -ne $javacCmd) {
    $result.java_env.javac_on_path = $true
    try {
        $output = cmd.exe /c "javac -version 2>&1"
        $text = ($output | Out-String).Trim()
        if ($text -match 'javac (\S+)') {
            $result.java_env.javac_version = $matches[1]
        } else {
            $result.java_env.javac_version = $text.Split([Environment]::NewLine)[0].Trim()
        }
    } catch {}
}

# 3. java_home_valid
if (-not [string]::IsNullOrWhiteSpace($result.java_env.java_home)) {
    if (Test-Path $result.java_env.java_home) {
        if ((Test-Path "$($result.java_env.java_home)\bin\java.exe") -or (Test-Path "$($result.java_env.java_home)/bin/java")) {
            $result.java_env.java_home_valid = $true
        }
    }
}

# 4. mvn on path
$mvnCmd = Get-Command "mvn" -ErrorAction SilentlyContinue
if ($null -ne $mvnCmd) {
    $result.java_env.mvn_on_path = $true
}

# 5. mvnw usable in target project directory
$mvnwCmdPath = Join-Path $ProjectRoot "mvnw.cmd"
$mvnwShPath = Join-Path $ProjectRoot "mvnw"
if ((Test-Path $mvnwCmdPath) -or (Test-Path $mvnwShPath)) {
    $result.java_env.mvnw_usable = $true
}

$result | ConvertTo-Json -Depth 5

