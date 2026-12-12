$ErrorActionPreference = 'Stop'
$workDir = 'E:\agentProject\.tmp\defense_template_work_20261124'
$draftPath = Join-Path $workDir 'defense-template-draft-v7.pptx'
$previewDir = Join-Path $workDir 'preview-v7'
$templatePath = 'C:\Users\王荣添\Desktop\西亚斯学院课件ppt参考模板1.0.pptx'
if (Test-Path -LiteralPath $draftPath) { throw "Draft already exists: $draftPath" }
New-Item -ItemType Directory -Path $previewDir -Force | Out-Null

function Get-TextShapes($slide) {
  $found = [System.Collections.Generic.List[object]]::new()
  function Add-FromShape($shape, $list) {
    if ($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1 -and $shape.TextFrame.TextRange.Text.Trim()) {
      $null = $list.Add($shape)
    }
    if ($shape.Type -eq 6) {
      for ($j = 1; $j -le $shape.GroupItems.Count; $j++) { Add-FromShape $shape.GroupItems.Item($j) $list }
    }
  }
  foreach ($shape in $slide.Shapes) { Add-FromShape $shape $found }
  return $found.ToArray()
}

function Set-ShapeText($shape, [string]$text) {
  $range = $shape.TextFrame.TextRange
  $oldText = [string]$range.Text
  if ($oldText -ceq $text) { return }
  $null = $range.Replace($oldText, $text, 0, $false, $false)
  $got = [string]$shape.TextFrame.TextRange.Text
  if ($got -cne $text) {
    $range.Delete()
    $null = $shape.TextFrame.TextRange.InsertAfter($text)
    $got = [string]$shape.TextFrame.TextRange.Text
  }
  if ($got -cne $text) { throw "Text replacement failed for shape $($shape.Name)" }
}

function Set-Heading($slide, [string]$text) {
  $heading = @(Get-TextShapes $slide | Where-Object { $_.Top -lt 70 } | Sort-Object Top)[0]
  Set-ShapeText $heading $text
}

function Set-ThreeRows($slide, [string[]]$titles, [string[]]$bodies) {
  $textShapes = @(Get-TextShapes $slide | Where-Object { $_.Top -gt 100 })
  $titleShapes = @($textShapes | Where-Object { $_.Width -lt 180 } | Sort-Object Top)
  $bodyShapes = @($textShapes | Where-Object { $_.Width -gt 300 } | Sort-Object Top)
  if ($titleShapes.Count -ne 3 -or $bodyShapes.Count -ne 3) { throw "Expected three title/body rows on slide $($slide.SlideIndex)" }
  for ($i = 0; $i -lt 3; $i++) {
    Set-ShapeText $titleShapes[$i] $titles[$i]
    Set-ShapeText $bodyShapes[$i] $bodies[$i]
  }
}

function Set-FourColumns($slide, [string[]]$titles, [string[]]$bodies) {
  $textShapes = @(Get-TextShapes $slide | Where-Object { $_.Top -gt 240 })
  $titleShapes = @($textShapes | Where-Object { $_.Top -lt 285 -and $_.Width -lt 165 } | Sort-Object Left)
  $bodyShapes = @($textShapes | Where-Object { $_.Top -gt 285 -and $_.Width -gt 150 } | Sort-Object Left)
  if ($titleShapes.Count -ne 4 -or $bodyShapes.Count -ne 4) { throw "Expected four columns on slide $($slide.SlideIndex)" }
  for ($i = 0; $i -lt 4; $i++) {
    Set-ShapeText $titleShapes[$i] $titles[$i]
    Set-ShapeText $bodyShapes[$i] $bodies[$i]
  }
}

$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Open($templatePath, -1, 0, 0)
$sourceOrder = @(1, 5, 7, 21, 7, 8, 21, 10, 22, 7, 21, 42)
$originals = @($pres.Slides | ForEach-Object { $_ })
$targets = [System.Collections.Generic.List[object]]::new()
foreach ($n in $sourceOrder) { $null = $targets.Add($originals[$n - 1].Duplicate().Item(1)) }
foreach ($slide in $originals) { $slide.Delete() }
for ($i = 0; $i -lt $targets.Count; $i++) { $targets[$i].MoveTo($i + 1) }

$coverTexts = @(Get-TextShapes $targets[0] | Sort-Object Top)
Set-ShapeText $coverTexts[0] '基于混合检索的个人知识库问答系统设计与实现'
$coverTexts[0].Left = 350
$coverTexts[0].Width = 600
$coverTexts[0].TextFrame.TextRange.Font.Size = 38
Set-ShapeText $coverTexts[1] "王荣添  软件工程  学号 2023140034731`r指导教师：位亚  郑州西亚斯学院  2026年11月24日"
$contents = @(Get-TextShapes $targets[1] | Where-Object { $_.Left -gt 500 })[0]
Set-ShapeText $contents "一、背景与相关研究`r二、研究目标与系统方案`r三、研究方法与评价指标`r四、进度安排与预期成果"

Set-Heading $targets[2] '一、研究背景与问题'
Set-ThreeRows $targets[2] @('资料分散', '检索局限', '研究重点') @(
  '个人学习笔记与项目资料多以 Markdown 保存在本地，资料逐渐增多后，人工查找和回忆成本上升。',
  '关键词检索擅长精确词项，向量检索擅长语义近似；单一路径难以同时兼顾术语与改写提问。',
  '本课题比较关键词、向量与混合检索，并关注答案能否回到原文证据。'
)

Set-Heading $targets[3] '一、相关研究与课题定位'
Set-FourColumns $targets[3] @('混合检索', '文档切分', '系统评价', '课题定位') @(
  '孙飒等（2026）研究层次化分块与混合检索[1]；张凯等（2026）研究铁路规范混合 RAG[2]。',
  '谢圣富（2026）研究基于语义分块的 RAG 问答系统[3]。',
  '陈阳等（2026）研究内嵌 RAG 系统的测评方法[4]。',
  '聚焦个人中文 Markdown，比较关键词、向量与 RRF，核查证据召回、引用质量和耗时。'
)

Set-Heading $targets[4] '二、研究目标与关键问题'
Set-ThreeRows $targets[4] @('研究目标', '检索问题', '证据问题') @(
  '实现可本地运行的个人 Markdown 知识库问答系统，并保留检索证据的来源定位。',
  '关键词、向量与 RRF 混合检索，在不同问题类型上的召回、排序和耗时表现有何差异？',
  '如何核验引用是否对应实际读取的原文，并在证据不足时约束回答？'
)

Set-Heading $targets[5] '三、系统总体方案'
$systemTexts = @(Get-TextShapes $targets[5] | Where-Object { $_.Top -gt 100 })
$systemLabels = @($systemTexts | Where-Object { $_.Left -lt 180 } | Sort-Object Top)
$systemBodies = @($systemTexts | Where-Object { $_.Left -gt 200 } | Sort-Object Top)
if ($systemLabels.Count -ne 3 -or $systemBodies.Count -ne 3) { throw 'Expected three system-flow rows.' }
$systemLabelValues = @('文档索引', '混合检索', '证据问答')
$systemBodyValues = @(
  '只读读取授权目录中的 Markdown，完成解析与切分，记录相对路径、片段号和原文位置。',
  '关键词与本地中文向量检索并行召回，使用 RRF 融合并去重，形成可回查的证据片段。',
  '远端模型仅在明确授权后参与生成；回答附来源，证据不足时提示，并保留本地检索能力。'
)
for ($i = 0; $i -lt 3; $i++) { Set-ShapeText $systemLabels[$i] $systemLabelValues[$i]; Set-ShapeText $systemBodies[$i] $systemBodyValues[$i] }

Set-Heading $targets[6] '三、主要功能与访问边界'
Set-FourColumns $targets[6] @('文档管理', '检索对照', '来源问答', '访问边界') @(
  '浏览 Markdown 文档，完成切分并维护本地索引。',
  '并列查看关键词、向量和混合检索命中的片段。',
  '授权后生成回答，引用回查至原文位置；证据不足时提示。',
  '目录只读；远端调用需授权；本地检索可独立使用。'
)

Set-Heading $targets[7] '四、实验设计与评价指标'
$experimentTexts = @(Get-TextShapes $targets[7] | Where-Object { $_.Top -gt 100 })
$experimentTitles = @($experimentTexts | Where-Object { $_.Left -gt 100 -and $_.Left -lt 260 } | Sort-Object Top)
$experimentBodies = @($experimentTexts | Where-Object { $_.Left -gt 300 } | Sort-Object Top)
if ($experimentTitles.Count -ne 4 -or $experimentBodies.Count -ne 4) { throw 'Expected four evaluation rows.' }
$experimentTitleValues = @('检索方式', '固定条件', '检索指标', '人工核查')
$experimentBodyValues = @(
  '关键词检索、向量检索与 RRF 混合检索。正式结果待测。',
  '同一语料、切分规则、问题集、Top-5 与运行环境。',
  'Recall@5、MRR@5、无答案误命中率与检索耗时。',
  '核对回答事实是否有原文支持，引用位置是否正确，并记录失败案例。'
)
for ($i = 0; $i -lt 4; $i++) { Set-ShapeText $experimentTitles[$i] $experimentTitleValues[$i]; Set-ShapeText $experimentBodies[$i] $experimentBodyValues[$i] }

Set-Heading $targets[8] '四、进度安排'
$scheduleTexts = @(Get-TextShapes $targets[8] | Where-Object { $_.Top -gt 220 })
$scheduleTitles = @($scheduleTexts | Where-Object { $_.Top -gt 220 -and $_.Top -lt 270 } | Sort-Object Left)
$scheduleBodies = @($scheduleTexts | Where-Object { $_.Top -gt 270 } | Sort-Object Left)
if ($scheduleTitles.Count -ne 3 -or $scheduleBodies.Count -ne 3) { throw 'Expected three schedule columns.' }
$scheduleTitleValues = @('范围与设计', '开发与评测', '验收与论文')
$scheduleBodyValues = @(
  "2026.10.19–2027.02.14`r确定范围，整理文献，完成需求分析与架构设计。",
  "2027.02.15–2027.04.04`r完善交互和功能，准备验收题，开展三路检索对照。",
  "2027.04.05–2027.05.16`r独立验收与引用核查，完成论文定稿和答辩准备。"
)
for ($i = 0; $i -lt 3; $i++) { Set-ShapeText $scheduleTitles[$i] $scheduleTitleValues[$i]; Set-ShapeText $scheduleBodies[$i] $scheduleBodyValues[$i] }

Set-Heading $targets[9] '四、可行性、风险与预期成果'
Set-ThreeRows $targets[9] @('前期基础', '主要风险', '应对措施') @(
  '已有原型覆盖 Markdown 读取、关键词与向量检索、混合检索、网页问答及来源定位。',
  '现有回归来自合成示例，不能代表正式效果；引用存在也不等于回答有证据支持。',
  '冻结配置并另设独立验收题，人工核对事实和引用；交付系统、评测记录与毕业论文。'
)

$references = $targets[10]
Set-Heading $references '参考文献'
$referenceTexts = @(Get-TextShapes $references | Where-Object { $_.Top -gt 240 })
$referenceTitles = @($referenceTexts | Where-Object { $_.Top -lt 285 -and $_.Width -lt 165 } | Sort-Object Left)
$referenceBodies = @($referenceTexts | Where-Object { $_.Top -gt 285 -and $_.Width -gt 150 } | Sort-Object Left)
if ($referenceTitles.Count -ne 4 -or $referenceBodies.Count -ne 4) { throw 'Expected four reference columns.' }
$referenceTitleValues = @('[1]', '[2]', '[3]', '[4]')
$referenceBodyValues = @(
  '孙飒, 张经伟, 江卫. 面向企业知识库的层次化分块与混合检索增强生成方法设计[J]. 通信技术, 2026, 59(7): 745-754.',
  '张凯, 满广垠, 叶治荣. 基于混合RAG的铁路工程规范智能问答方法研究[J]. 中国铁路, 2026(9): 214-223.',
  '谢圣富. 基于语义分块的RAG智能问答系统设计与实现[D]. 贵州师范大学, 2026.',
  '陈阳, 孟旭阳, 陈熙. 内嵌RAG的科技文献发现系统测评方法研究[J]. 数字图书馆论坛, 2026, 22(6): 59-69.'
)
for ($i = 0; $i -lt 4; $i++) {
  Set-ShapeText $referenceTitles[$i] $referenceTitleValues[$i]
  Set-ShapeText $referenceBodies[$i] $referenceBodyValues[$i]
  $referenceBodies[$i].TextFrame.TextRange.Font.Size = 14
}

$closing = @(Get-TextShapes $targets[11])[0]
Set-ShapeText $closing "敬请各位老师批评指正`r谢 谢！"
$pres.SaveAs($draftPath, 24)
for ($i = 0; $i -lt $pres.Slides.Count; $i++) {
  $pres.Slides.Item($i + 1).Export((Join-Path $previewDir ("slide-{0:D2}.png" -f ($i + 1))), 'PNG', 1280, 720)
}
$slideCount = $pres.Slides.Count
$pres.Close()
$app.Quit()
[pscustomobject]@{ Draft = $draftPath; SlideCount = $slideCount; PreviewDirectory = $previewDir; Bytes = (Get-Item -LiteralPath $draftPath).Length } | ConvertTo-Json -Compress
