param([string]$VoiceName = 'Microsoft Yating', [string]$NarrationFile = 'final\presentation\narration.json', [string]$OutputDirectory = 'final\video\audio')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$narrationPath = Join-Path $projectRoot $NarrationFile
$audioDirectory = Join-Path $projectRoot $OutputDirectory
New-Item -ItemType Directory -Force -Path $audioDirectory | Out-Null
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speaker.SelectVoice($VoiceName)
$speaker.Rate = -1
$speaker.Volume = 100
$narrationData = Get-Content -LiteralPath $narrationPath -Raw -Encoding utf8 | ConvertFrom-Json
try {
    foreach ($segment in $narrationData.segments) {
        $target = Join-Path $audioDirectory ('slide-{0:d2}.wav' -f [int]$segment.slide)
        $speaker.SetOutputToWaveFile($target)
        $spoken = $segment.narration.Replace('Agent','智慧代理人').Replace('GIS','地理資訊系統').Replace('Persistence','持續值基準').Replace('Random Forest','隨機森林').Replace('HistGradientBoosting','直方圖梯度提升').Replace('MAE','平均絕對誤差').Replace('RMSE','均方根誤差').Replace('API','資料介面').Replace('baseline','基準方法').Replace('Demo','展示').Replace('Trace','決策軌跡').Replace('DISABLED','停用').Replace('UNVERIFIED','尚未驗證')
        $speaker.Speak($spoken)
        $speaker.SetOutputToNull()
        Write-Output ('Rendered audio {0:d2}' -f [int]$segment.slide)
    }
} finally { $speaker.Dispose() }
