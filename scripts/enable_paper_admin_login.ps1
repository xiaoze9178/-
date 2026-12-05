param(
    [string]$ProfileDirectory=(Join-Path ([Environment]::GetFolderPath('ApplicationData')) '纸间商店'),
    [switch]$Disable
)
$ErrorActionPreference='Stop'
$taskIdentity=[Security.Principal.WindowsIdentity]::GetCurrent()
if($taskIdentity.Name -match 'CodexSandbox'){throw 'Run as the actual Windows user.'}
if(Get-Process -Name PaperDays -ErrorAction SilentlyContinue){throw 'Close PaperDays before changing its profile.'}
$taskProject=Split-Path -Parent $PSScriptRoot
$taskElectron=Join-Path $taskProject 'desktop\node_modules\electron\dist\electron.exe'
$taskHelper=Join-Path $taskProject 'desktop\scripts\configure-admin-login.cjs'
$taskArguments=@($taskHelper,'--profile',$ProfileDirectory)
if($Disable){$taskArguments+='--disable'}else{
    $taskArguments+=@('--credentials',(Join-Path $taskProject 'instance\production-access.json'))
}
Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue
Remove-Item Env:NODE_OPTIONS -ErrorAction SilentlyContinue
$taskOutput=Join-Path $taskProject 'desktop\.test-output'
New-Item -ItemType Directory -Path $taskOutput -Force | Out-Null
$taskQuotedArguments=$taskArguments | ForEach-Object { '"'+$_.Replace('"','\"')+'"' }
$taskProcess=Start-Process -FilePath $taskElectron -ArgumentList $taskQuotedArguments -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput (Join-Path $taskOutput 'admin-configure-output.json') -RedirectStandardError (Join-Path $taskOutput 'admin-configure-error.log')
if($taskProcess.ExitCode -ne 0){throw 'Encrypted configuration utility failed.'}
$taskCredential=Join-Path $ProfileDirectory 'admin-login.enc'
if($Disable){$taskCredential+='.disabled'}
foreach($taskProtected in @($taskCredential,(Join-Path $ProfileDirectory 'admin-login.enc.previous'),(Join-Path $ProfileDirectory 'admin-login.enc.disabled'))){
    if(Test-Path -LiteralPath $taskProtected){
        & icacls.exe $taskProtected '/inheritance:r' '/grant:r' ('*'+$taskIdentity.User.Value+':(F)') '*S-1-5-18:(F)' | Out-Null
        if($LASTEXITCODE -ne 0){throw 'Unable to restrict encrypted credentials.'}
        $taskReadAcl=Get-Acl -LiteralPath $taskProtected
        if(-not $taskReadAcl.AreAccessRulesProtected){throw 'Encrypted credentials still inherit permissions.'}
        foreach($taskRule in $taskReadAcl.Access){
            $taskSid=$taskRule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
            if($taskSid -notin @($taskIdentity.User.Value,'S-1-5-18')){throw 'Unexpected credential file access rule.'}
        }
    }
}
[ordered]@{enabled=(-not $Disable);encrypted=$true;profile=$ProfileDirectory;aclRestricted=$true} | ConvertTo-Json
