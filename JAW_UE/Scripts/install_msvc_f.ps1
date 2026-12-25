$ErrorActionPreference = 'Continue'
$log = 'F:\BuildTools_install.log'
"START $(Get-Date -Format o)" | Out-File -FilePath $log -Encoding utf8
$InstallPath = 'F:\BuildTools'
New-Item -ItemType Directory -Force -Path $InstallPath | Out-Null
"Installing VS 2022 Build Tools to $InstallPath ..." | Out-File -FilePath $log -Append -Encoding utf8
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --accept-package-agreements --accept-source-agreements `
    --override "--wait --passive --norestart --installPath $InstallPath --add Microsoft.VisualStudio.Workload.VCTools --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 --add Microsoft.VisualStudio.Component.Windows11SDK.22621 --includeRecommended" *>> $log
"EXIT=$LASTEXITCODE END $(Get-Date -Format o)" | Out-File -FilePath $log -Append -Encoding utf8
