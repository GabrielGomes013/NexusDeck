$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$img = [Drawing.Bitmap]::new(1280,800)
$g = [Drawing.Graphics]::FromImage($img)
$g.TextRenderingHint = 'AntiAliasGridFit'
function New-DeckBrush($color) { [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml("#$color")) }
function Write-DeckLabel($value,$x,$y,$size,$color) {
    $font = [Drawing.Font]::new("Segoe UI",$size,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
    $brush = New-DeckBrush $color
    $g.DrawString($value,$font,$brush,$x,$y)
    $font.Dispose()
    $brush.Dispose()
}
$g.Clear([Drawing.ColorTranslator]::FromHtml('#0D141E'))
$mint='63E5C4'
$white='F3F7FF'
$grey='A6B8CF'
$g.FillRectangle((New-DeckBrush $mint),68,66,12,36)
Write-DeckLabel 'NexusDeck' 94 55 36 $white
Write-DeckLabel 'LABORATÓRIO    /    01' 976 70 19 $mint
Write-DeckLabel 'Diagnóstico de vídeo' 60 174 66 $white
Write-DeckLabel 'Linux ARMv7    /    QEMU virt    /    Cortex-A7' 67 275 28 $grey
$labels='Resolução','Formato de pixel','Saída'
$values='1280 × 800','32 bits','/dev/fb0'
for($i=0;$i -lt 3;$i++){
    $x=68+388*$i
    $g.FillRectangle((New-DeckBrush '192639'),$x,380,368,170)
    Write-DeckLabel $labels[$i] ($x+24) 404 23 $grey
    Write-DeckLabel $values[$i] ($x+21) 453 44 $white
}
Write-DeckLabel 'PADRÃO DE CORES' 65 622 19 $grey
$colors='E35469','F6A552','EED663','63E5C4','559AF1','9A83E7','F3F7FF','192639'
for($i=0;$i -lt 8;$i++){ $g.FillRectangle((New-DeckBrush $colors[$i]),(68+143*$i),674,143,56) }
$g.Dispose()
$bits=$img.LockBits([Drawing.Rectangle]::new(0,0,1280,800),'ReadOnly','Format32bppArgb')
$bytes=[byte[]]::new(4096000)
[Runtime.InteropServices.Marshal]::Copy($bits.Scan0,$bytes,0,$bytes.Length)
$img.UnlockBits($bits)
$img.Dispose()
[IO.File]::WriteAllBytes("$PSScriptRoot\..\emulator\cache\screen.raw",$bytes)
