param(
    [Parameter(Mandatory)][string[]]$Figure,
    [Parameter(Mandatory)][string]$Output,
    [int]$ExpectedSlides = 1
)
# Import into a new, dedicated deck. Windows Microsoft 365 with the BioRender add-in.
$ErrorActionPreference = 'Stop'
$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../private.json') -Raw | ConvertFrom-Json
$Folder = $config.folder
if (!$Folder -or $Folder -eq 'My files' -or $config.folderId -notmatch '^[a-f0-9]{24}$') { throw 'Bind your own folder first.' }
$timer = [Diagnostics.Stopwatch]::StartNew()
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$desktop = [System.Windows.Automation.AutomationElement]::RootElement
$any = [System.Windows.Automation.Condition]::TrueCondition
function Wait-BRControl([scriptblock]$Find, [int]$Seconds = 30) {
    $until = [DateTime]::Now.AddSeconds($Seconds)
    do {
        $matchesFound = @(& $Find)
        if ($matchesFound.Count -eq 1) { return $matchesFound[0] }
        if ($matchesFound.Count -gt 1) { throw 'Ambiguous target. Check the folder, title and open panes.' }
        Start-Sleep -Milliseconds 500
    } while ([DateTime]::Now -lt $until)
    throw "No unique target. Check the add-in, login and active deck. Do not resubmit an import before inspecting the deck. $Find"
}
function Get-BRNodes($Root, $Type, $Label) {
    $Root.FindAll(4,$any) | Where-Object {
        $_.Current.ControlType.ProgrammaticName -eq "ControlType.$Type" -and $_.Current.Name -ceq $Label
    }
}
function Invoke-BRControl($Element) {
    $Element.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Get-BRWebWindow($Title) {
    $class = [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::ClassNameProperty,'Chrome_WidgetWin_1')
    $name = [System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::NameProperty,$Title)
    $desktop.FindAll(2,[System.Windows.Automation.AndCondition]::new($class,$name)) | Where-Object { !$_.Current.BoundingRectangle.IsEmpty }
}
function Get-BRPicker {
    foreach ($separator in ' - ',' | ',' – ',' — ',': ',' ') {
        Get-BRWebWindow "BioRender${separator}Add figure"
    }
}
$path = [IO.Path]::GetFullPath($Output, $PWD.Path)
if ([IO.Path]::GetDirectoryName($path) -ne (Resolve-Path -LiteralPath '.\tmp').Path -or [IO.Path]::GetFileName($path) -notmatch '^br-[a-f0-9]{32}\.pptx$') { throw 'Use import_check.ps1 in a project with an existing tmp.' }
if ([IO.File]::Exists($path)) { throw 'Choose a new .pptx output path.' }
if (Get-BRPicker) { throw 'An existing figure picker is open.' }
$pp = New-Object -ComObject PowerPoint.Application
$deck = $pp.Presentations.Add(-1)
$null = $deck.Slides.Add(1,12)
$deck.SaveAs($path,24)
$stem = [IO.Path]::GetFileNameWithoutExtension($path)
$window = Wait-BRControl {
    $desktop.FindAll(2,$any) | Where-Object {
        $_.Current.ClassName -eq 'PPTFrameClass' -and $_.Current.Name -in "$stem - PowerPoint","$stem.pptx - PowerPoint"
    }
}
$button = Wait-BRControl { Get-BRNodes $window Button 'BioRender' }
Invoke-BRControl $button
$holder = Wait-BRControl { $window.FindAll(4,$any) | Where-Object { $_.Current.ClassName -eq 'WebView2Holder' } }
$pane = Wait-BRControl { Get-BRWebWindow 'BioRender' | Where-Object { $_.Current.BoundingRectangle -eq $holder.Current.BoundingRectangle } }
$add = Wait-BRControl { Get-BRNodes $pane Button 'Add figure' }
Invoke-BRControl $add
$picker = Wait-BRControl { Get-BRPicker }
if ($Folder -ne 'My files' -and !(Get-BRNodes $picker Button $Folder)) {
    $menu = Wait-BRControl { Get-BRNodes $picker Button 'My files' }
    $menu.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand()
    $choice = Wait-BRControl { Get-BRNodes $picker ListItem $Folder }
    Invoke-BRControl $choice
}
$null = Wait-BRControl { Get-BRNodes $picker Button $Folder }
$search = Wait-BRControl { Get-BRNodes $picker Edit 'Search' }
$query = if ($Figure.Count -eq 1) { $Figure[0] } else { '' }
$search.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($query)
Start-Sleep -Milliseconds 1500
$cards = foreach ($name in $Figure) {
    $card = Wait-BRControl { Get-BRNodes $picker Text $name }
    while ($card.Current.ClassName -notlike '*template-card__clickable*') {
        $card = [System.Windows.Automation.TreeWalker]::RawViewWalker.GetParent($card)
    }
    $card
}
foreach ($card in $cards) { Invoke-BRControl $card }
$submit = Wait-BRControl {
    $picker.FindAll(4,$any) | Where-Object {
        $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Button' -and
        $_.Current.IsEnabled -and $_.Current.Name -match '^Add( \d+ figures?)? to new slides?$'
    }
}
$null = Wait-BRControl { Get-BRNodes $picker Button 'Editable' } 5
$null = Wait-BRControl { Get-BRNodes $picker Button 'Change where the figure is inserted, currently New slide' } 5
$null = Wait-BRControl { Get-BRNodes $picker Button $Folder } 5
if ($Figure.Count -gt 1 -and $submit.Current.Name -notmatch "^Add $($Figure.Count) figures to new slides?$") {
    throw 'Cannot verify the full selection. Inspect the existing picker without resubmitting.'
}
if ($pp.ActivePresentation.FullName -ne $path) { throw 'Target presentation changed.' }
Invoke-BRControl $submit
# Wait for populated slides. Never click Add twice after a timeout.
$null = Wait-BRControl {
    if ($deck.Slides.Count -eq (1 + $ExpectedSlides) -and $deck.Slides.Item(1 + $ExpectedSlides).Shapes.Count -gt 0) { $true }
} 180
$stable = 0
$previous = ''
$deadline = [DateTime]::Now.AddSeconds(180)
while ($stable -lt 4) {
    if ([DateTime]::Now -gt $deadline) { throw 'Object counts still changing. Inspect the new deck.' }
    Start-Sleep -Seconds 2
    $counts = @($deck.Slides | ForEach-Object { $_.Shapes.Count })
    $current = $counts -join ','
    if ($current -eq $previous) { $stable++ } else { $stable = 0 }
    $previous = $current
}
if ($counts.Count -ne (1 + $ExpectedSlides)) { throw 'Unexpected number of slides. Inspect the new deck.' }
if ($counts[1..$ExpectedSlides] -contains 0) { throw 'An imported slide is empty. Inspect the new deck.' }
$deck.Save()
$deck.Close()
[PSCustomObject]@{Path=$path; Figure=$Figure; ImportedSlides=$ExpectedSlides; ShapesPerSlide=$current; ImportMs=$timer.ElapsedMilliseconds}
