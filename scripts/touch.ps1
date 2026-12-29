param([switch]$Manual)
$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\.."
try {
    python scripts/prepare.py
    if($LASTEXITCODE){throw 'Dependencias'}
    & .\interface\panel.ps1
    $env:ZIG_GLOBAL_CACHE_DIR="$PWD\emulator\cache\zig-global"
    $env:ZIG_LOCAL_CACHE_DIR="$PWD\emulator\cache\zig-local"
    & .\emulator\cache\compiler\ziglang\zig.exe cc -target arm-linux-musleabihf -mcpu=cortex_a7 -Os -s -static -ffreestanding -fomit-frame-pointer -fno-stack-protector -nostdlib '-Wl,-e,_start' embedded-linux/touch.c -o emulator/cache/touch
    if($LASTEXITCODE){throw 'Erro ao compilar'}
    if($Manual){python emulator/touch.py --manual} else {python emulator/touch.py}
    if($LASTEXITCODE){throw 'Erro ao testar'}
} finally {Pop-Location}
