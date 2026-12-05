param([string]$InstallRoot=(Join-Path $env:LOCALAPPDATA 'PaperDays'))
$ErrorActionPreference='Stop'
if([Security.Principal.WindowsIdentity]::GetCurrent().Name -match 'CodexSandbox'){
    throw 'Run this repair as the actual Windows user, not the sandbox account.'
}
$taskProject=Split-Path -Parent $PSScriptRoot
$taskSource=Join-Path $taskProject 'desktop\assets\paper.ico'
$taskLauncher=Join-Path $InstallRoot 'PaperDays.exe'
if(-not(Test-Path -LiteralPath $taskLauncher)){throw 'The installed PaperDays launcher is missing.'}
$taskDigest=(Get-FileHash -LiteralPath $taskSource -Algorithm SHA256).Hash.ToLower()
$taskIconDir=Join-Path $InstallRoot 'shortcut-icons'
New-Item -ItemType Directory -Path $taskIconDir -Force | Out-Null
$taskIcon=Join-Path $taskIconDir ('paper-'+$taskDigest.Substring(0,16)+'.ico')
if(Test-Path -LiteralPath $taskIcon){
    if((Get-FileHash -LiteralPath $taskIcon -Algorithm SHA256).Hash.ToLower() -ne $taskDigest){throw 'Unexpected existing icon file.'}
}else{Copy-Item -LiteralPath $taskSource -Destination $taskIcon}
$taskBackup=Join-Path $taskProject ('_work\shortcut-icons-'+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $taskBackup | Out-Null
$taskDesktop=[Environment]::GetFolderPath('Desktop')
$taskPrograms=Join-Path ([Environment]::GetFolderPath('ApplicationData')) 'Microsoft\Windows\Start Menu\Programs\Paper & Days'
$taskShell=New-Object -ComObject WScript.Shell
$taskExplorer=New-Object -ComObject Shell.Application
$taskResult=@()
if(-not('PaperDays.IconRefresh' -as [type])){
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace PaperDays {
    public static class IconRefresh {
        [DllImport("shell32.dll", CharSet=CharSet.Unicode)]
        public static extern void SHChangeNotify(uint eventId, uint flags, string path, IntPtr unused);
    }
}
'@
}
foreach($taskLocation in @(@{name='desktop';folder=$taskDesktop},@{name='start-menu';folder=$taskPrograms})){
    $taskPath=Join-Path $taskLocation.folder '纸间商店.lnk'
    if(-not(Test-Path -LiteralPath $taskPath)){continue}
    $taskLink=$taskShell.CreateShortcut($taskPath)
    $taskFolder=$taskExplorer.Namespace($taskLocation.folder)
    $taskItem=$taskFolder.ParseName('纸间商店.lnk')
    $taskAppId=$taskItem.ExtendedProperty('System.AppUserModel.ID')
    if($taskAppId -ne 'com.squirrel.PaperDays.PaperDays' -or [IO.Path]::GetFileName($taskLink.TargetPath) -ne 'PaperDays.exe'){
        throw 'Refusing to change a shortcut that does not belong to PaperDays.'
    }
    Copy-Item -LiteralPath $taskPath -Destination (Join-Path $taskBackup ($taskLocation.name+'.lnk'))
    $taskOriginalTarget=$taskLink.TargetPath
    $taskOriginalArguments=$taskLink.Arguments
    $taskOldIcon=$taskLink.IconLocation
    $taskLink.IconLocation=$taskIcon+',0'
    $taskLink.Save()
    $taskRead=$taskShell.CreateShortcut($taskPath)
    $taskItem=$taskFolder.ParseName('纸间商店.lnk')
    if($taskRead.TargetPath -ne $taskOriginalTarget -or $taskRead.Arguments -ne $taskOriginalArguments -or $taskItem.ExtendedProperty('System.AppUserModel.ID') -ne $taskAppId){
        Copy-Item -LiteralPath (Join-Path $taskBackup ($taskLocation.name+'.lnk')) -Destination $taskPath -Force
        throw 'Shortcut properties changed unexpectedly; original restored.'
    }
    [PaperDays.IconRefresh]::SHChangeNotify(0x00002000,0x00001005,$taskPath,[IntPtr]::Zero)
    $taskResult += [ordered]@{path=$taskPath;oldIcon=$taskOldIcon;newIcon=$taskRead.IconLocation;targetPreserved=$true;appIdPreserved=$true}
}
if(-not $taskResult.Count){throw 'No existing PaperDays shortcuts were found.'}
$taskReport=[ordered]@{iconSha256=$taskDigest;iconFile=$taskIcon;shortcuts=$taskResult;backup=$taskBackup;targetedShellRefresh=$true}
$taskReport | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $taskBackup 'result.json') -Encoding utf8
$taskReport | ConvertTo-Json -Depth 5
