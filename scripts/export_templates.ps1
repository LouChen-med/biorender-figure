#requires -Version 7.0
param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Plan,
    [Parameter(Mandatory)][string]$Output
)
# Windows PowerPoint. InsertFromFile leaves the system clipboard untouched.
$ErrorActionPreference = 'Stop'
$sourcePath = (Resolve-Path -LiteralPath $Source).ProviderPath
$root = [IO.Path]::GetFullPath($Output, $PWD.Path)
$templates = Join-Path $root '模板'
$names = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)

# Each CSV field contributes only one path component. Reject existing links and junctions.
$jobs = foreach ($row in Import-Csv -LiteralPath $Plan -Encoding utf8) {
    foreach ($name in $row.category, $row.title) {
        if (!$name -or $name -match '[\\/:*?"<>|\x00-\x1f]|[. ]$|^(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]) *(?:\.|$)') {
            throw "Invalid Windows path component: $name"
        }
    }
    $folder = Join-Path $templates $row.category
    foreach ($path in $root, $templates, $folder) {
        if ((Test-Path -LiteralPath $path) -and ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Linked output directory: $path"
        }
    }
    $stem = Join-Path $folder $row.title
    if (!$names.Add($stem) -or (Test-Path -LiteralPath "$stem.potx") -or (Test-Path -LiteralPath "$stem.png")) {
        throw "Duplicate output: $stem"
    }
    [pscustomobject]@{
        Page = [int]$row.page
        Category = $row.category
        Title = $row.title
        Shapes = 0
        Template = "$stem.potx"
        Preview = "$stem.png"
    }
}

function Read-PartXml($Package, $Part) {
    $xml = [xml]::new()
    $xml.Load($Package.GetEntry($Part).Open())
    $xml
}

# Read slide order and size from the package without opening the source in PowerPoint.
$sourceZip = [IO.Compression.ZipFile]::OpenRead($sourcePath)
try {
    $pres = (Read-PartXml $sourceZip 'ppt/presentation.xml').presentation
    $rels = (Read-PartXml $sourceZip 'ppt/_rels/presentation.xml.rels').Relationships.Relationship
    $width = [single]($pres.sldSz.cx / 12700) # EMU to points
    $height = [single]($pres.sldSz.cy / 12700)
    $pixels = [int][Math]::Round(3200 * $height / $width)
    $objects = './*[not(local-name()="nvGrpSpPr" or local-name()="grpSpPr" or local-name()="extLst")]'
    foreach ($job in $jobs) {
        $id = @($pres.sldIdLst.sldId)[$job.Page - 1].GetAttribute('r:id')
        $part = ($rels | Where-Object Id -eq $id).Target
        $original = Read-PartXml $sourceZip "ppt/$part"
        $job.Shapes = $original.SelectNodes('//*[local-name()="spTree" or local-name()="grpSp"]/*[not(local-name()="nvGrpSpPr" or local-name()="grpSpPr" or local-name()="extLst" or local-name()="grpSp")]').Count
    }
} finally {
    $sourceZip.Dispose()
}

$app = New-Object -ComObject PowerPoint.Application
# PowerPoint can exit when its last hidden presentation closes between jobs.
$session = $app.Presentations.Add(0)
try {
    foreach ($job in $jobs) {
        $target = $app.Presentations.Add(0)
        try {
            $target.PageSetup.SlideWidth = $width
            $target.PageSetup.SlideHeight = $height
            $null = $target.Slides.InsertFromFile($sourcePath, 0, $job.Page, $job.Page)
            $slide = $target.Slides.Item(1)
            do {
                $changed = $false
                for ($i = $slide.Shapes.Count; $i -ge 1; $i--) {
                    $shape = $slide.Shapes.Item($i)
                    if ($shape.Type -eq 6) { # msoGroup
                        $null = $shape.Ungroup()
                        $changed = $true
                    }
                }
            } while ($changed)
            if ($target.Slides.Count -ne 1 -or $slide.Shapes.Count -ne $job.Shapes) {
                throw "Slide $($job.Page) changed during copy or ungrouping."
            }

            # Stage under unique names. File.Move refuses to replace an existing destination.
            $folder = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($job.Template))
            $temp = Join-Path $folder.FullName ([guid]::NewGuid().ToString('N'))
            $target.SaveCopyAs("$temp.potx", 26) # ppSaveAsOpenXMLTemplate
            $slide.Export("$temp.png", 'PNG', 3200, $pixels)
            $zip = [IO.Compression.ZipFile]::OpenRead("$temp.potx")
            try {
                $tree = (Read-PartXml $zip 'ppt/slides/slide1.xml').sld.cSld.spTree
                if ($tree.SelectNodes($objects).Count -ne $job.Shapes -or $tree.grpSp) {
                    throw "Slide $($job.Page) failed the saved template object count check."
                }
            } finally {
                $zip.Dispose()
            }
            [IO.File]::Move("$temp.potx", $job.Template)
            [IO.File]::Move("$temp.png", $job.Preview)
            $job
        } finally {
            $target.Saved = -1
            $target.Close()
        }
    }
} finally {
    $session.Close()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
