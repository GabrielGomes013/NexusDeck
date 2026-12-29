$ErrorActionPreference='Stop'
$cache=Join-Path $PSScriptRoot '..\emulator\cache'
New-Item -ItemType Directory -Force $cache | Out-Null
function Get-DeckDependency($file,$url,$digest) {
    if (!(Test-Path -LiteralPath $file)) {
        python -c "import sys,urllib.request as u; u.urlretrieve(sys.argv[1],sys.argv[2])" $url "$file.part"
        if ($LASTEXITCODE) {throw "Falha ao baixar $file"}
        Move-Item -LiteralPath "$file.part" -Destination $file
    }
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $digest) {throw "SHA256 diferente em $file"}
}
Push-Location $cache
try {
    $zip='https://github.com/ip7z/7zip/releases/download/26.06'
    $deb='https://deb.debian.org/debian/pool/main'
    Get-DeckDependency 7zr.exe "$zip/7zr.exe" E80DB2DAD715A6C5ADABE292D31ED54E11F4E9B99CA349827B50573B175891BC
    Get-DeckDependency full.exe "$zip/7z2606-x64.exe" 9B697F65ECC2D9B0152F5EE96D72DDE522A7827690349D9307935DACF40F42EC
    Get-DeckDependency busy.deb "$deb/b/busybox/busybox-static_1.37.0-6+b9_armhf.deb" 8B35210E08D559ECC0DDB660DD96F6F9694F69EB27F1DC608F5EEDA56D94509E
    Get-DeckDependency linux.deb "$deb/l/linux/linux-image-6.12.117+deb13-armmp_6.12.117-1_armhf.deb" 5EAA6E3941A84C91E9327FA28C63CE39B18834481D1247295E2715AD60FE70EA
    Get-DeckDependency qemu.exe 'https://qemu.weilnetz.de/w64/qemu-w64-setup-20261218.exe' 43314F79211C787B33CBEE2647FD7DADEB95D805643C34613279663177A1E64A
    .\7zr.exe x full.exe -oextract -y | Out-Null
    if ($LASTEXITCODE) {throw '7-Zip'}
    .\extract\7z.exe x qemu.exe -oqemu -y '*.dll' 'qemu-system-arm.exe' | Out-Null
    if ($LASTEXITCODE) {throw 'QEMU'}
    & "$PSScriptRoot\..\interface\pattern.ps1"
    python "$PSScriptRoot\..\emulator\run.py"
    if ($LASTEXITCODE) {throw 'Falha no teste ARM'}
} finally {Pop-Location}
