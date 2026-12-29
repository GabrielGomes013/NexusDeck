$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\.."
try {
    & .\interface\panel.ps1 -WindowsPanel
    $env:ZIG_GLOBAL_CACHE_DIR="$PWD\emulator\cache\zig-global"
    $env:ZIG_LOCAL_CACHE_DIR="$PWD\emulator\cache\zig-local"
    & .\emulator\cache\compiler\ziglang\zig.exe cc -target arm-linux-musleabihf -mcpu=cortex_a7 -Os -s -static -ffreestanding -fomit-frame-pointer -fno-stack-protector -nostdlib '-Wl,-e,_start' embedded-linux/meter.c -o emulator/cache/meter
    if($LASTEXITCODE){throw 'Erro de compilação do leitor serial'}
} finally {Pop-Location}
