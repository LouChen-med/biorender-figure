param([Parameter(Mandatory)][string]$Source,[Parameter(Mandatory)][string]$StageDir)
$ErrorActionPreference='Stop'
$sourcePath=(Resolve-Path -LiteralPath $Source).Path
$name=[IO.Path]::GetFileNameWithoutExtension($sourcePath)+'-vector'
$dest=Join-Path (Split-Path $sourcePath) "$name.ai"
if(Test-Path -LiteralPath $dest){throw 'Choose a unique output name'}
$stage=Join-Path (Resolve-Path -LiteralPath $StageDir).Path ([guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $stage
[IO.File]::Copy($sourcePath,(Join-Path $stage 'source.ai'))
$loc=ConvertTo-Json -Compress ($stage.Replace('\','/')+'/')
$app=New-Object -ComObject Illustrator.Application
$jsx=@"
(function(){
var loc=$loc, before=app.userInteractionLevel;
try{
app.userInteractionLevel=UserInteractionLevel.DONTDISPLAYALERTS;
var doc=app.open(File(loc+'source.ai'));
try {
var ras=[];for(var i=0;i<doc.rasterItems.length;i++)ras.push(doc.rasterItems[i]);
for(i=0;i<ras.length;i++){
var plug=ras[i].trace();var tr=plug.tracing;var opt=tr.tracingOptions;
opt.tracingMode=TracingModeType.TRACINGMODECOLOR;opt.maxColors=24;opt.ignoreWhite=true;opt.fills=true;opt.strokes=false;opt.resample=true;opt.resampleResolution=170;opt.pathFitting=0.8;opt.minArea=4;
app.redraw();tr.expandTracing();
}
var ai=new IllustratorSaveOptions();ai.pdfCompatible=true;ai.compressed=true;ai.embedLinkedFiles=true;
doc.saveAs(File(loc+'Vector.ai'),ai);
var eo=new ExportOptionsPNG24();eo.horizontalScale=eo.verticalScale=160;eo.artBoardClipping=true;eo.transparency=false;doc.exportFile(File(loc+'trace-proof.png'),ExportType.PNG24,eo);
var counts=[doc.pathItems.length,doc.rasterItems.length,doc.textFrames.length].join(",");
}finally{doc.close(SaveOptions.DONOTSAVECHANGES)}
var check=app.open(File(loc+'Vector.ai'));
try{
var after=[check.pathItems.length,check.rasterItems.length,check.textFrames.length].join(',');
if(check.rasterItems.length||check.placedItems.length||counts!=after)throw Error("Inspect trace and embedded objects");
return after;
}finally{check.close(SaveOptions.DONOTSAVECHANGES)}
}finally{app.userInteractionLevel=before}
})()
"@
$counts=$app.DoJavaScript($jsx)
[IO.File]::Copy((Join-Path $stage 'Vector.ai'),$dest)
[PSCustomObject]@{Variant=$dest;Proof=(Join-Path $stage 'trace-proof.png');PathsRastersTexts=$counts}