$ErrorActionPreference='Continue'
$bad = kubectl get pods -A --no-headers 2>&1 | Select-String 'CrashLoopBackOff|ImagePullBackOff|ErrImagePull|CreateContainerConfigError'
foreach($line in $bad){
    $p = ($line -split '\s+'); $ns=$p[0]; $name=$p[1]; $reason=$p[3]; $age=$p[5]
    Write-Host "`n========== $ns/$name [$reason age=$age] =========="
    $img = kubectl get pod $name -n $ns -o jsonpath='{range .status.containerStatuses[*]}{.name}={.image};{end}' 2>$null
    Write-Host "  images: $img"
    if($reason -match 'ImagePull|ErrImage'){
        $msg = kubectl get pod $name -n $ns -o jsonpath='{range .status.containerStatuses[*]}{.state.waiting.message}{end}' 2>$null
        Write-Host "  pull-msg: $msg"
    } elseif($reason -match 'CrashLoop'){
        $cn = kubectl get pod $name -n $ns -o jsonpath='{.status.containerStatuses[0].name}' 2>$null
        Write-Host "  --- last log (prev crash) container=$cn ---"
        $log = kubectl logs $name -n $ns -c $cn --previous --tail=6 2>&1
        if(-not $log -or $log -match 'previous terminated container.*not found'){ $log = kubectl logs $name -n $ns -c $cn --tail=6 2>&1 }
        ($log | Select-Object -Last 6) | ForEach-Object { Write-Host "    $_" }
    } elseif($reason -match 'ConfigError'){
        $msg = kubectl get pod $name -n $ns -o jsonpath='{range .status.containerStatuses[*]}{.state.waiting.message}{end}' 2>$null
        Write-Host "  config-msg: $msg"
    }
}
