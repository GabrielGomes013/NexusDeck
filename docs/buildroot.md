# NexusDeck em Linux ARM no QEMU

O projeto usa um kernel Linux 6.12.120 com sufixo -nexusdeck e um sistema de arquivos Buildroot 2026.11 com BusyBox 1.38.0. O alvo é a placa virtual virt, com arquitetura ARM de 32 bits, processador Cortex-A7, 1 GiB de RAM e tela de 1280 × 800. O kernel inclui os drivers VirtIO de vídeo e entrada. Não há módulos externos, rede ou acesso ao tablet físico.

## Como funciona

O QEMU carrega o kernel e o sistema de arquivos compactado em memória. O processo inicial /nexus-init monta os sistemas virtuais, confere tamanho, profundidade e largura de linha do framebuffer e localiza o dispositivo multitoque pelo nome. O programa touch lê os eventos. Como não há console de vídeo no kernel, ele aplica explicitamente o modo de 1280 × 800 antes de mapear o framebuffer.

No modo Windows, o leitor meter recebe os valores pela UART virtual. O agente Python lê quatro métricas do Windows e envia apenas números ao painel. Ele não precisa de acesso à internet. As consultas são feitas ao tocar nos botões. Fechar a janela encerra a emulação e descarta o estado temporário da sessão.

O modo [Controles](controles.md) inicia o programa ARM /controls. Ele lê toques e respostas da UART e consulta o áudio durante a inatividade. A tela usa o fundo controls.raw.

A versão completa usa o kernel e o sistema de arquivos em emulator/cache gerados pela compilação.

| Arquivo | Conteúdo |
|---|---|
| nexus-zImage | Kernel ARM do NexusDeck |
| buildroot.gz | Sistema de arquivos CPIO compactado, painéis, controles, leitor de métricas e scripts de inicialização |
| kernel.config e buildroot.config | Configurações efetivamente usadas na compilação |

## Testes

Execute um por vez na pasta NexusDeck. Com --buildroot, o emulador usa os dois arquivos acima diretamente. O modo antigo, sem essa opção, continua disponível para comparação com o kernel Debian.

~~~powershell
python emulator/touch.py --buildroot
python emulator/touch.py --buildroot --reverse
python emulator/touch.py --buildroot --repeat
python emulator/touch.py --buildroot --windows
python emulator/touch.py --buildroot --windows --manual --check-window
python tests/test_controls.py
python emulator/touch.py --buildroot --controls
python emulator/touch.py --buildroot --controls --manual --check-window
~~~

Os registros e as capturas da imagem completa ficam em tests/buildroot. O teste Windows verifica as quatro confirmações recebidas e compara os algarismos no framebuffer com os dados enviados. O teste de repetição mede 100 toques com pausas artificiais. Não é um teste de latência ou de estabilidade por várias horas.

## Reconstrução no Windows

Na primeira execução, abra o PowerShell 7 na raiz do projeto. Os três fundos precisam ser gerados antes da compilação. Confira o resultado de cada comando antes de executar o seguinte.

~~~powershell
./scripts/lab.ps1
./interface/panel.ps1
./interface/panel.ps1 -WindowsPanel
./interface/panel.ps1 -Controls
python buildroot/download.py
python buildroot/compile.py
~~~

Com o cache e os fundos já preparados, basta rodar python buildroot/compile.py após alterar o código ARM. Se mudar um fundo, gere-o novamente antes de recompilar.

Para a mídia no Windows, confira as [dependências do agente](controles.md). Os downloads usam uma lista de hashes em buildroot/inputs.json. Os espelhos podem retirar versões antigas. O teste estático de lab.ps1 usa componentes Debian que não fazem parte da imagem ARM final.

A VM de compilação Alpine x86-64 usa 2,4 GB de memória configurada, duas CPUs virtuais e disco QCOW2 expansível de até 12 GiB. O executável do QEMU usa emulação por software e a compilação pode demorar mais de uma hora nesta máquina. A VM usa os utilitários do Alpine para depmod e fakeroot e a versão do patchelf modificada pelo Buildroot. A cadeia cruzada externa é a Bootlin ARMv7 EABIHF musl 2026.08-1. O compilador pré-construído gera o kernel, o BusyBox e os programas ARM a partir do código-fonte. A cadeia de compilação em si não é recompilada.

Acompanhe o arquivo emulator/cache/full.log. O marcador NEXUS_BUILD_OK indica que a VM exportou as imagens. O bloco logo após RESUME mostra o final da rodada anterior. O processo Python encerra depois de copiar os arquivos para o Windows. Não rode duas compilações no mesmo disco.

Para pedir pausa, use New-Item -ItemType File -Path emulator/cache/pause.request em outro terminal na pasta NexusDeck e espere NEXUS_PAUSED e Power down. Para continuar sem alterações de entrada, execute python buildroot/compile.py --reuse-input. Esse modo pressupõe que o disco virtual e o arquivo input.tar ainda existam.

## Limite da validação

Esta imagem é destinada ao QEMU. O controlador de toque real, a tela, o Wi-Fi, a alimentação e os componentes da placa do Multilaser continuam sem validação. Não há procedimento de instalação ou gravação no tablet neste projeto.
