param(
    [Parameter(Mandatory)][string]$Svg,
    [Parameter(Mandatory)][string]$StageDir
)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $Svg).Path
$target = [IO.Path]::ChangeExtension($source, '.ai')
if (Test-Path -LiteralPath $target) { throw 'Choose a new basename for the SVG and AI pair.' }
$stage = Join-Path (Resolve-Path -LiteralPath $StageDir).Path ([guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $stage
$copy = Join-Path $stage 'input.svg'
[IO.File]::Copy($source, $copy)
$inputJS = ConvertTo-Json -Compress $copy.Replace('\','/')
$outputJS = ConvertTo-Json -Compress $target.Replace('\','/')
$illustrator = New-Object -ComObject Illustrator.Application
$script = @"
(function(){
    var src=File($inputJS), dst=File($outputJS);
    var before=app.userInteractionLevel;
    function inspect(doc,name){
        var rect=doc.artboards[0].artboardRect;
        var opt=new ExportOptionsPNG24();
        opt.horizontalScale=opt.verticalScale=180000/(rect[2]-rect[0]);
        opt.artBoardClipping=true;
        opt.transparency=false;
        opt.antiAliasing=true;
        doc.exportFile(File(src.parent+'/'+name+'.png'),ExportType.PNG24,opt);
        return [doc.textFrames.length,doc.rasterItems.length,doc.placedItems.length,
                doc.pathItems.length,(rect[2]-rect[0]).toFixed(2),(rect[1]-rect[3]).toFixed(2)].join(',');
    }
    try {
        app.userInteractionLevel=UserInteractionLevel.DONTDISPLAYALERTS;
        var doc=app.open(src);
        try {
            var original=inspect(doc,'source');
            var opt=new IllustratorSaveOptions();
            opt.pdfCompatible=true;
            opt.compressed=true;
            opt.embedLinkedFiles=true;
            doc.saveAs(dst,opt);
        } finally { doc.close(SaveOptions.DONOTSAVECHANGES); }
        var ai=app.open(dst);
        try { return original+'|'+inspect(ai,'reopened'); }
        finally { ai.close(SaveOptions.DONOTSAVECHANGES); }
    } finally { app.userInteractionLevel=before; }
})()
"@
$stats = $illustrator.DoJavaScript($script).Split('|')
[PSCustomObject]@{
    AI=$target
    Proofs=$stage
    Fields='textFrames,rasterItems,placedItems,paths,widthPt,heightPt'
    Source=$stats[0]
    Reopened=$stats[1]
    IdenticalPreview=((Get-FileHash "$stage\source.png").Hash -eq (Get-FileHash "$stage\reopened.png").Hash)
}
