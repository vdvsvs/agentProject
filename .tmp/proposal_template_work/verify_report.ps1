$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem

$sourcePath = 'C:\Users\王荣添\Desktop\论文\开题报告-王荣添-2023140034731-审阅稿.docx'
$outputPath = 'C:\Users\王荣添\Desktop\论文\开题报告-王荣添-2023140034731-修订版.docx'
$qaPath = Join-Path $env:TEMP 'codex_proposal_final_iter6_20261124'
New-Item -ItemType Directory -Force -Path $qaPath | Out-Null

function Get-PackagePartHashes([string]$path) {
    $result = @{}
    $archive = [System.IO.Compression.ZipFile]::OpenRead($path)
    try {
        foreach ($part in $archive.Entries) {
            if ($part.FullName.EndsWith('/')) { continue }
            $stream = $part.Open()
            $sha = [System.Security.Cryptography.SHA256]::Create()
            try {
                $hash = [Convert]::ToHexString($sha.ComputeHash($stream))
                $result[$part.FullName] = @{ Hash = $hash; Length = $part.Length }
            }
            finally {
                $sha.Dispose()
                $stream.Dispose()
            }
        }
    }
    finally { $archive.Dispose() }
    return $result
}

$sourceParts = Get-PackagePartHashes $sourcePath
$outputParts = Get-PackagePartHashes $outputPath
if ($sourceParts.Count -ne $outputParts.Count) { throw 'Package part count changed.' }
foreach ($name in $sourceParts.Keys) {
    if (-not $outputParts.ContainsKey($name)) { throw "Package part was removed: $name" }
    if ($name -ne 'word/document.xml' -and $sourceParts[$name].Hash -ne $outputParts[$name].Hash) {
        throw "Unintended package-part change: $name"
    }
}
if ($sourceParts['word/document.xml'].Hash -eq $outputParts['word/document.xml'].Hash) {
    throw 'The main document XML was not changed.'
}
Write-Output ("Package check passed: {0} parts; only word/document.xml changed." -f $sourceParts.Count)

$app = New-Object -ComObject Word.Application
$app.Visible = $false
$app.DisplayAlerts = 0
try {
    $doc = $app.Documents.Open($outputPath, $false, $true, $false)
    try {
        $allText = $doc.Content.Text
        $normalized = $allText -replace '\s', ''
        foreach ($required in @('基于混合检索的个人知识库问答系统设计与实现', '王荣添', '2023140034731', '软件工程', '位亚')) {
            if (-not $allText.Contains($required)) { throw "Required report text is missing: $required" }
        }
        $schedule = @(
            '2026年10月19日至10月25日', '2026年10月26日至11月29日',
            '2026年11月30日至2027年1月6日', '2027年1月7日至2月14日',
            '2027年2月15日至3月7日', '2027年3月8日至3月21日',
            '2027年3月22日至4月4日', '2027年4月5日至4月25日',
            '2027年4月26日至5月16日'
        )
        foreach ($date in $schedule) {
            if (-not $normalized.Contains($date)) { throw "Task-book schedule date is missing: $date" }
        }

        $inReferences = $false
        $referenceParagraphs = @()
        for ($i = 1; $i -le $doc.Paragraphs.Count; $i++) {
            $text = $doc.Paragraphs.Item($i).Range.Text.Trim()
            if ($text -match '参考文献') { $inReferences = $true; continue }
            if ($inReferences -and $text -match '^四、研究思路') { break }
            if ($inReferences -and $text -match '^\[\d+\]') { $referenceParagraphs += $text }
        }
        if ($referenceParagraphs.Count -ne 12) { throw "Expected 12 bibliography paragraphs; found $($referenceParagraphs.Count)." }
        for ($number = 1; $number -le 12; $number++) {
            if ($referenceParagraphs[$number - 1] -notmatch "^\[$number\] ") {
                throw "Bibliography entry order is wrong at index $number."
            }
        }

        $pdfPath = Join-Path $qaPath 'proposal-final.pdf'
        $doc.ExportAsFixedFormat($pdfPath, 17)
        $pageCount = $doc.ComputeStatistics(2)
        Write-Output ("Word check passed: pages={0}; sections={1}; tables={2}; bibliography paragraphs={3}" -f $pageCount, $doc.Sections.Count, $doc.Tables.Count, $referenceParagraphs.Count)
        Write-Output 'Bibliography:'
        $referenceParagraphs | ForEach-Object { Write-Output $_ }
    }
    finally { $doc.Close([ref]0) }
}
finally {
    $app.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}

$pdftoppm = (Get-Command pdftoppm).Source
$imageBase = Join-Path $qaPath 'proposal-final'
& $pdftoppm -png -r 125 $pdfPath $imageBase
Get-ChildItem -LiteralPath $qaPath -Filter 'proposal-final-*.png' | Select-Object Name, Length
