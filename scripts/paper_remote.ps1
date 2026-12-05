param([Parameter(Mandatory=$true)][string]$ScriptPath)
$ErrorActionPreference='Stop'
$taskKnown='E:\各项大作业\软件工程Carlog\.local\deployment\known_hosts'
$taskKey='E:\各项大作业\软件工程Carlog\.local\deployment\carlog-cloud-ed25519'
$taskPrint=(& ssh-keygen.exe -lf $taskKnown | Out-String)
if($LASTEXITCODE -ne 0 -or -not $taskPrint.Contains('SHA256:pUDE44HmC3RX6z3iJ5dBEmqnJ4U7LGZBkR31zlUWXvo')){throw 'Unexpected server fingerprint.'}
$taskSource=Get-Content -LiteralPath $ScriptPath -Raw -Encoding UTF8
$taskSource | & ssh.exe -T -i $taskKey -o BatchMode=yes -o StrictHostKeyChecking=yes -o ('UserKnownHostsFile='+$taskKnown) -o ConnectTimeout=15 -o ServerAliveInterval=10 -o ServerAliveCountMax=2 Administrator@106.53.124.152 powershell.exe -NoProfile -NonInteractive -Command -
if($LASTEXITCODE -ne 0){throw 'Remote command did not complete successfully.'}
