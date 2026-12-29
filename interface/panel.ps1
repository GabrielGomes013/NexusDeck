param([switch]$WindowsPanel,[switch]$Controls)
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
if($Controls){
    Write-DeckLabel 'VOLUME' 731 72 21 $grey
    Write-DeckLabel '%' 978 68 27 $grey
    Write-DeckLabel 'MUDO' 1091 70 23 $grey
    $g.FillRectangle((New-DeckBrush '192639'),64,122,368,62)
    $g.FillRectangle((New-DeckBrush '192639'),448,122,752,62)
    Write-DeckLabel 'Microfone' 84 133 25 $white
    Write-DeckLabel 'Trocar saída' 468 133 25 $white
    $items='Volume −','Silenciar','Volume +','Anterior','Reproduzir / Pausar','Próxima','Calculadora','Bloco de Notas','Explorador'
    for($i=0;$i -lt 9;$i++){
        $x=64+($i%3)*384
        $y=196+[math]::Floor($i/3)*176
        $g.FillRectangle((New-DeckBrush '192639'),$x,$y,368,160)
        Write-DeckLabel ('0'+($i+1)) ($x+24) ($y+16) 21 $mint
        Write-DeckLabel $items[$i] ($x+23) ($y+66) 30 $white
    }
    $status='Concluído','Sem sessão de mídia','Indisponível','Falha no Windows'
    for($i=0;$i -lt 4;$i++){Write-DeckLabel $status[$i] (92+$i*288) 742 20 $grey}
} else {
if($WindowsPanel){
    Write-DeckLabel 'WINDOWS    /    SERIAL LOCAL' 870 68 21 $mint
    Write-DeckLabel 'Toque em uma área para consultar o computador.' 65 145 29 $grey
    $items='Memória em uso (%)','Disco livre (%)','CPUs lógicas','Tempo ligado (h)'
} else {
Write-DeckLabel 'ARMv7     /     TESTE DE TOQUE' 875 68 21 $mint
Write-DeckLabel 'Toque para alternar o estado de cada área.' 65 145 29 $grey
$items='Mídia','Projetos','Servidor','Atalhos'
}
for($i=0;$i -lt 4;$i++){
    $x=64+($i%2)*576
    $y=224+[math]::Floor($i/2)*240
    $g.FillRectangle((New-DeckBrush '192639'),$x,$y,552,216)
    Write-DeckLabel ('0'+($i+1)) ($x+32) ($y+29) 26 $mint
    if($WindowsPanel){
        Write-DeckLabel $items[$i] ($x+30) ($y+108) 28 $white
    } else { Write-DeckLabel $items[$i] ($x+30) ($y+93) 50 $white }
}
if($WindowsPanel){Write-DeckLabel 'Leitura sob demanda    /    Os valores mostram a última consulta.' 64 738 21 $grey}
else {Write-DeckLabel 'Simulação local    •    Nenhum comando é enviado ao computador' 64 738 21 $grey}
}
$g.Dispose()
$bits=$img.LockBits([Drawing.Rectangle]::new(0,0,1280,800),'ReadOnly','Format32bppArgb')
$bytes=[byte[]]::new(4096000)
[Runtime.InteropServices.Marshal]::Copy($bits.Scan0,$bytes,0,$bytes.Length)
$img.UnlockBits($bits)
$img.Dispose()
$out=if($Controls){'controls.raw'}elseif($WindowsPanel){'windows.raw'}else{'panel.raw'}
[IO.File]::WriteAllBytes("$PSScriptRoot\..\emulator\cache\$out",$bytes)
