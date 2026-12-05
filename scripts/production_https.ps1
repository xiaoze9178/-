$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$taskCaddy='C:\CarLog\runtime\caddy-2.11.7\caddy.exe'
$taskConfig='C:\CarLog\deployment\Caddyfile'
$taskBackup='C:\PaperDays\deployment\Caddyfile.before-paper'
$taskCandidate='C:\PaperDays\deployment\Caddyfile.candidate'
if((Invoke-RestMethod 'http://127.0.0.1:5188/api/health' -TimeoutSec 10).status -ne 'ok'){throw 'Paper application is not ready.'}
if(-not(Invoke-RestMethod 'http://127.0.0.1:3000/api/health' -TimeoutSec 10).ok){throw 'CarLog is not ready.'}
$taskOriginal=[IO.File]::ReadAllText($taskConfig)
if($taskOriginal.Contains('paper.xiaozecarlog.cn')){throw 'Paper hostname is already configured; inspect before changing.'}
if(Test-Path -LiteralPath $taskBackup){throw 'A previous backup exists; refusing to overwrite.'}
$taskSite=@'

paper.xiaozecarlog.cn {
    encode zstd gzip
    header Strict-Transport-Security "max-age=31536000"
    header X-Content-Type-Options nosniff
    handle /static/* {
        root * C:/PaperDays/app
        header Cache-Control "public, max-age=3600"
        file_server
    }
    handle {
        reverse_proxy 127.0.0.1:5188
    }
    log {
        output file C:/PaperDays/logs/caddy-access.jsonl {
            roll_size 10MiB
            roll_keep 5
            roll_keep_for 720h
        }
        format json
    }
}
'@
$taskUtf8=New-Object Text.UTF8Encoding($false)
[IO.File]::WriteAllText($taskCandidate,$taskOriginal+"`n"+$taskSite+"`n",$taskUtf8)
& $taskCaddy validate --config $taskCandidate --adapter caddyfile
if($LASTEXITCODE -ne 0){throw 'Caddy candidate validation failed; active configuration is unchanged.'}
Copy-Item -LiteralPath $taskConfig -Destination $taskBackup
[IO.File]::WriteAllText($taskConfig,$taskOriginal+"`n"+$taskSite+"`n",$taskUtf8)
& $taskCaddy reload --config $taskConfig --adapter caddyfile
if($LASTEXITCODE -ne 0){
    Copy-Item -LiteralPath $taskBackup -Destination $taskConfig -Force
    & $taskCaddy reload --config $taskConfig --adapter caddyfile
    throw 'HTTPS reload failed; original configuration restored.'
}
[ordered]@{httpsHost='paper.xiaozecarlog.cn';backup=$taskBackup;carlogHealthy=(Invoke-RestMethod 'http://127.0.0.1:3000/api/health' -TimeoutSec 10).ok}|ConvertTo-Json -Compress
