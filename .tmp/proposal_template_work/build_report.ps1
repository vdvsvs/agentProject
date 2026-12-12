$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem

$templatePath = 'C:\Users\王荣添\Desktop\论文\2.开题报告-王荣添-草稿.docx'
$sourcePath = 'C:\Users\王荣添\Desktop\论文\开题报告-王荣添-2023140034731-审阅稿.docx'
$outputPath = 'C:\Users\王荣添\Desktop\论文\开题报告-王荣添-2023140034731-修订版.docx'
$templateHash = 'C2AF352EF02AB9BAD1030F5D86539EBE8AA70BA004A9F9C4FB9CB1C14AA9C38B'
$sourceHash = 'B98365B579ED90926D7A779601CD18CC69EA9091F73D1ED1B0BA15A7D9C97BB9'
$previousOutputHash = '34B4533CD1D16F689279FAF629A795E4380D7910E2ABCD3E3F4DA0B7D48B658E'

if ((Get-FileHash -Algorithm SHA256 -LiteralPath $templatePath).Hash -ne $templateHash) {
    throw 'The official template changed after inspection.'
}
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $sourcePath).Hash -ne $sourceHash) {
    throw 'The reviewed source changed after inspection.'
}
if (Test-Path -LiteralPath $outputPath) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $outputPath).Hash -ne $previousOutputHash) {
        throw "Refusing to overwrite an output that changed after the first build: $outputPath"
    }
    Remove-Item -LiteralPath $outputPath
}

Copy-Item -LiteralPath $sourcePath -Destination $outputPath
$zip = [System.IO.Compression.ZipFile]::Open($outputPath, [System.IO.Compression.ZipArchiveMode]::Update)
try {
    $entry = $zip.GetEntry('word/document.xml')
    if ($null -eq $entry) { throw 'word/document.xml is missing.' }
    $input = $entry.Open()
    $memory = New-Object System.IO.MemoryStream
    $input.CopyTo($memory)
    $input.Dispose()

    $xml = New-Object System.Xml.XmlDocument
    $xml.PreserveWhitespace = $true
    $memory.Position = 0
    $xml.Load($memory)
    $memory.Dispose()

    $wordNs = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    $ns = New-Object System.Xml.XmlNamespaceManager($xml.NameTable)
    $ns.AddNamespace('w', $wordNs)
    $paragraphs = @($xml.SelectNodes('/w:document/w:body//w:p', $ns))

    function Get-ParagraphText($paragraph) {
        $builder = New-Object System.Text.StringBuilder
        foreach ($node in $paragraph.SelectNodes('.//w:t', $ns)) {
            [void]$builder.Append($node.InnerText)
        }
        return $builder.ToString()
    }

    function Set-ParagraphText($paragraph, [string]$text) {
        $firstRun = $paragraph.SelectSingleNode('./w:r', $ns)
        $runProperties = $null
        if ($null -ne $firstRun) {
            $existingProperties = $firstRun.SelectSingleNode('./w:rPr', $ns)
            if ($null -ne $existingProperties) { $runProperties = $existingProperties.CloneNode($true) }
        }

        foreach ($run in @($paragraph.SelectNodes('./w:r', $ns))) {
            [void]$paragraph.RemoveChild($run)
        }

        $newRun = $xml.CreateElement('w', 'r', $wordNs)
        if ($null -ne $runProperties) { [void]$newRun.AppendChild($runProperties) }
        $textNode = $xml.CreateElement('w', 't', $wordNs)
        $spaceAttribute = $xml.CreateAttribute('xml', 'space', 'http://www.w3.org/XML/1998/namespace')
        $spaceAttribute.Value = 'preserve'
        [void]$textNode.Attributes.Append($spaceAttribute)
        $textNode.InnerText = $text
        [void]$newRun.AppendChild($textNode)
        [void]$paragraph.AppendChild($newRun)
    }

    function Add-LineBreakBefore($paragraph, [string]$marker) {
        $run = $paragraph.SelectSingleNode('./w:r', $ns)
        $textNode = $run.SelectSingleNode('./w:t', $ns)
        $fullText = $textNode.InnerText
        $position = $fullText.IndexOf($marker, [System.StringComparison]::Ordinal)
        if ($position -lt 0) { throw "Line-break marker not found: $marker" }
        $before = $fullText.Substring(0, $position)
        $after = $fullText.Substring($position)
        $runProperties = $run.SelectSingleNode('./w:rPr', $ns)
        if ($null -ne $runProperties) { $runProperties = $runProperties.CloneNode($true) }
        foreach ($existingRun in @($paragraph.SelectNodes('./w:r', $ns))) {
            [void]$paragraph.RemoveChild($existingRun)
        }

        $leadingRun = $xml.CreateElement('w', 'r', $wordNs)
        if ($null -ne $runProperties) { [void]$leadingRun.AppendChild($runProperties.CloneNode($true)) }
        $leadingText = $xml.CreateElement('w', 't', $wordNs)
        $leadingSpace = $xml.CreateAttribute('xml', 'space', 'http://www.w3.org/XML/1998/namespace')
        $leadingSpace.Value = 'preserve'
        [void]$leadingText.Attributes.Append($leadingSpace)
        $leadingText.InnerText = $before
        [void]$leadingRun.AppendChild($leadingText)
        [void]$paragraph.AppendChild($leadingRun)

        $breakRun = $xml.CreateElement('w', 'r', $wordNs)
        if ($null -ne $runProperties) { [void]$breakRun.AppendChild($runProperties.CloneNode($true)) }
        [void]$breakRun.AppendChild($xml.CreateElement('w', 'br', $wordNs))
        [void]$paragraph.AppendChild($breakRun)

        $trailingRun = $xml.CreateElement('w', 'r', $wordNs)
        if ($null -ne $runProperties) { [void]$trailingRun.AppendChild($runProperties.CloneNode($true)) }
        $trailingText = $xml.CreateElement('w', 't', $wordNs)
        $trailingSpace = $xml.CreateAttribute('xml', 'space', 'http://www.w3.org/XML/1998/namespace')
        $trailingSpace.Value = 'preserve'
        [void]$trailingText.Attributes.Append($trailingSpace)
        $trailingText.InnerText = $after
        [void]$trailingRun.AppendChild($trailingText)
        [void]$paragraph.AppendChild($trailingRun)
    }

    function Keep-ParagraphLinesTogether($paragraph) {
        $properties = $paragraph.SelectSingleNode('./w:pPr', $ns)
        if ($null -eq $properties) {
            $properties = $xml.CreateElement('w', 'pPr', $wordNs)
            [void]$paragraph.PrependChild($properties)
        }
        if ($null -ne $properties.SelectSingleNode('./w:keepLines', $ns)) { return }
        $keepLines = $xml.CreateElement('w', 'keepLines', $wordNs)
        $insertBefore = $null
        $orderedFollowers = @('pageBreakBefore','framePr','widowControl','numPr','suppressLineNumbers','pBdr','shd','tabs','suppressAutoHyphens','kinsoku','wordWrap','overflowPunct','topLinePunct','autoSpaceDE','autoSpaceDN','bidi','adjustRightInd','snapToGrid','spacing','ind','contextualSpacing','mirrorIndents','suppressOverlap','jc','textDirection','textAlignment','textboxTightWrap','outlineLvl','divId','cnfStyle','rPr','sectPr','pPrChange')
        foreach ($child in $properties.ChildNodes) {
            if ($child.LocalName -in $orderedFollowers) { $insertBefore = $child; break }
        }
        if ($null -ne $insertBefore) { [void]$properties.InsertBefore($keepLines, $insertBefore) }
        else { [void]$properties.AppendChild($keepLines) }
    }

    function Keep-ParagraphWithNext($paragraph) {
        $properties = $paragraph.SelectSingleNode('./w:pPr', $ns)
        if ($null -eq $properties) {
            $properties = $xml.CreateElement('w', 'pPr', $wordNs)
            [void]$paragraph.PrependChild($properties)
        }
        if ($null -ne $properties.SelectSingleNode('./w:keepNext', $ns)) { return }
        $keepNext = $xml.CreateElement('w', 'keepNext', $wordNs)
        $style = $properties.SelectSingleNode('./w:pStyle', $ns)
        if ($null -ne $style) { [void]$properties.InsertAfter($keepNext, $style) }
        else { [void]$properties.PrependChild($keepNext) }
    }

    function Set-ParagraphSpaceAfter($paragraph, [int]$twips) {
        $properties = $paragraph.SelectSingleNode('./w:pPr', $ns)
        $spacing = $properties.SelectSingleNode('./w:spacing', $ns)
        if ($null -eq $spacing) {
            $spacing = $xml.CreateElement('w', 'spacing', $wordNs)
            $insertBefore = $null
            $followers = @('ind','contextualSpacing','mirrorIndents','suppressOverlap','jc','textDirection','textAlignment','textboxTightWrap','outlineLvl','divId','cnfStyle','rPr','sectPr','pPrChange')
            foreach ($child in $properties.ChildNodes) {
                if ($child.LocalName -in $followers) { $insertBefore = $child; break }
            }
            if ($null -ne $insertBefore) { [void]$properties.InsertBefore($spacing, $insertBefore) }
            else { [void]$properties.AppendChild($spacing) }
        }
        $afterAttribute = $spacing.GetAttributeNode('after', $wordNs)
        if ($null -eq $afterAttribute) {
            $afterAttribute = $xml.CreateAttribute('w', 'after', $wordNs)
            [void]$spacing.Attributes.Append($afterAttribute)
        }
        $afterAttribute.Value = [string]$twips
    }

    function Find-ParagraphByPrefix([string]$prefix) {
        $matches = @($paragraphs | Where-Object { (Get-ParagraphText $_).StartsWith($prefix) })
        if ($matches.Count -ne 1) { throw "Expected one paragraph beginning '$prefix'; found $($matches.Count)." }
        return $matches[0]
    }

    $updates = @(
        @{
            Prefix = 'Karpukhin 等提出基于双编码器的段落检索方法'
            Text = 'Karpukhin 等提出基于双编码器的段落检索方法，将问题与段落表示为向量，再按相似度寻找候选[2]。Chen 等的 M3-Embedding 研究同时覆盖稠密、稀疏和多向量表示，为多语言资料检索提供了参考[3]。谢圣富围绕语义分块开展 RAG 问答系统设计[9]，为考察片段边界与上下文完整性提供了应用参考。本课题借鉴语义表示的思路，采用适合本地运行的中文嵌入模型；文献中的语料和模型与本项目不同，其结果不能直接代表本系统效果。'
        },
        @{
            Prefix = 'Cormack 等提出倒数排名融合方法'
            Text = 'Cormack 等提出倒数排名融合方法，依据候选在不同结果列表中的名次计算融合分数[4]。这一方法可以合并不同检索器的排序，减少直接混合异构分数带来的处理。本课题拟用它合并关键词与向量检索候选，并保留两个单路方案进行同条件比较。孙飒等面向企业知识库提出层次化分块与混合检索策略，结合结构化分块、父子块索引和跨重排处理知识库结构[10]；卢涛等在光网络运维问答中结合 BM25、中文向量检索和交叉编码器重排[11]。这些研究的语料与技术链条不同，本课题仍按任务书聚焦关键词、向量和 RRF 三种方案的对照，不把倒数排名融合本身表述为算法创新。'
        },
        @{
            Prefix = 'BEIR 在多种任务和领域中比较检索系统'
            Text = 'BEIR 比较多任务和多领域的检索系统，显示方法表现受数据与任务影响[8]。陈阳等提出同时评价检索、生成与溯源质量的科技文献 RAG 系统测评方法，并结合自动评价和人工核对[12]。本课题将在固定资料与问题集上分别记录检索指标、回答事实和引用支持，不移用跨领域实验结论。'
        },
        @{
            Prefix = '前期资料包括现有本地原型、虚构示例文档'
            Text = '前期基础包括本地原型、虚构示例文档和开发回归题。后续将比较两至三种同类工具的文档处理、检索及来源展示方式，另设未参与调参的独立验收题，避免以开发回归结果代替系统效果评估。'
        }
    )
    foreach ($update in $updates) {
        Set-ParagraphText (Find-ParagraphByPrefix $update.Prefix) $update.Text
    }

    $reference8 = Find-ParagraphByPrefix '[8] THAKUR N, REIMERS N, RÜCKLÉ A, et al.'
    Set-ParagraphText $reference8 '[8] THAKUR N, REIMERS N, RÜCKLÉ A, et al. BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models[C]//Proceedings of the Neural Information Processing Systems Track on Datasets and Benchmarks. 2021, 1.'
    Add-LineBreakBefore $reference8 'Neural Information Processing Systems Track'

    $newReferences = @(
        '[9] 谢圣富. 基于语义分块的RAG智能问答系统设计与实现[D]. 贵阳:贵州师范大学, 2026.',
        '[10] 孙飒,张经伟,江卫. 面向企业知识库的层次化分块与混合检索增强生成方法设计[J]. 通信技术,2026,59(7):745-754. DOI:10.3969/j.issn.1002-0802.2026.07.002.',
        '[11] 卢涛,赵康辉,陈龙,胡记伟,吕建新,张彦锋. 混合检索重排序增强的光网络运维RAG[J/OL]. 光通信研究,2026-08-10. https://link.cnki.net/urlid/42.1266.TN.20260810.1240.002.',
        '[12] 陈阳,孟旭阳,陈熙. 内嵌RAG的科技文献发现系统测评方法研究[J]. 数字图书馆论坛,2026,22(6):59-69. DOI:10.3772/j.issn.1673-2286.2026.06.006.'
    )
    $cursor = $reference8
    foreach ($referenceText in $newReferences) {
        $newParagraph = $reference8.CloneNode($true)
        Set-ParagraphText $newParagraph $referenceText
        Keep-ParagraphLinesTogether $newParagraph
        if ($referenceText.StartsWith('[9]')) {
            Add-LineBreakBefore $newParagraph '2026.'
            Keep-ParagraphWithNext $newParagraph
            Set-ParagraphSpaceAfter $newParagraph 360
        }
        [void]$cursor.ParentNode.InsertAfter($newParagraph, $cursor)
        $cursor = $newParagraph
    }

    $updatedParagraphs = @($xml.SelectNodes('/w:document/w:body//w:p', $ns))
    for ($number = 1; $number -le 12; $number++) {
        $marker = "[$number] "
        $count = @($updatedParagraphs | Where-Object { (Get-ParagraphText $_).StartsWith($marker) }).Count
        if ($count -ne 1) { throw "Reference $marker must occur in exactly one bibliography paragraph; found $count." }
    }
    foreach ($marker in '[9]', '[10]', '[11]', '[12]') {
        if (-not (($updatedParagraphs | ForEach-Object { Get-ParagraphText $_ }) -match [regex]::Escape($marker))) {
            throw "Expected in-text citation $marker was not found."
        }
    }

    $entry.Delete()
    $replacement = $zip.CreateEntry('word/document.xml', [System.IO.Compression.CompressionLevel]::Optimal)
    $output = $replacement.Open()
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($xml.OuterXml)
    $output.Write($bytes, 0, $bytes.Length)
    $output.Dispose()
}
finally {
    $zip.Dispose()
}

Write-Output "Created: $outputPath"
Write-Output ("Output SHA-256: {0}" -f (Get-FileHash -Algorithm SHA256 -LiteralPath $outputPath).Hash)
