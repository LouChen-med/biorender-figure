param(
    [Parameter(Mandatory)][string[]]$Figure,
    [int]$ExpectedSlides=$Figure.Count,
    [switch]$KeepForIndex
)
$ErrorActionPreference='Stop'
if (($Figure | Sort-Object -Unique).Count -ne $Figure.Count) { throw 'Repeated title.' }
$dir=(Resolve-Path -LiteralPath '.\tmp').Path
$path=Join-Path $dir ("br-"+[guid]::NewGuid().ToString("N")+".pptx")
$lock=[Threading.Mutex]::new($false,'Local\BioRenderPptImport')
if (!$lock.WaitOne(0)) { throw 'PowerPoint import already running.' }
try {
    $result=& "$PSScriptRoot\import_biorender.ps1" -Figure $Figure -Output $path -ExpectedSlides $ExpectedSlides
    $ppt=[IO.Compression.ZipFile]::OpenRead($path)
    try {
        Add-Type -AssemblyName System.Drawing
        $dimensions=foreach($image in $ppt.Entries | Where-Object FullName -Match '^ppt/media/.*\.(png|jpe?g)$'){
            $stream=$image.Open()
            $im=[Drawing.Image]::FromStream($stream)
            "$($im.Width)x$($im.Height)"
            $im.Dispose()
            $stream.Dispose()
        }
        $slides=@($ppt.Entries | Where-Object FullName -Match '^ppt/slides/slide\d+\.xml$' | Sort-Object { [int]($_.Name -replace '\D','') })
        $counts=foreach ($part in $slides) {
            $reader=[IO.StreamReader]::new($part.Open())
            $xml=[xml]$reader.ReadToEnd()
            $reader.Dispose()
            $xml.SelectNodes("//*[local-name()='pic']//*[local-name()='blip'][@*[local-name()='embed']]").Count
        }
        if ($slides.Count -ne 1+$ExpectedSlides -or $counts[0] -ne 0 -or $counts[1..$ExpectedSlides] -contains 0 -or !$dimensions) {throw 'Inspect the new presentation. Do not submit again.'}
    } finally { $ppt.Dispose() }
    if ($result.Path -ne $path -or (Resolve-Path -LiteralPath $path).Path -cne $path) {throw 'Unexpected output path'}
    if (!$KeepForIndex) { Remove-Item -LiteralPath $path }
    $result | Add-Member -NotePropertyName Pictures -NotePropertyValue ($counts -join ',')
    $result | Add-Member -NotePropertyName Dimensions -NotePropertyValue ($dimensions -join ',')
    $result | Add-Member -NotePropertyName Removed -NotePropertyValue (!(Test-Path -LiteralPath $path)) -PassThru
} finally {
    $lock.ReleaseMutex()
    $lock.Dispose()
}
