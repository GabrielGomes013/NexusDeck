# Leituras do Windows no NexusDeck

Para volume, mídia e aplicativos, use o [painel de controles](controles.md).

Abra **NexusDeck Windows.cmd** para iniciar o painel com a imagem completa do Buildroot. Aguarde a janela e clique em uma área. O valor mostrado é o da última consulta. Clique novamente para atualizá-lo. Pressione Esc para sair.

| Botão | O que mede |
|---|---|
| Memória em uso | Porcentagem de memória física ocupada no Windows |
| Disco livre | Porcentagem livre na unidade do Windows |
| CPUs lógicas | Número de processadores lógicos detectados no computador |
| Tempo ligado | Horas inteiras desde a inicialização do Windows, limitadas a 9.999 |

Uma medição com a máquina de compilação em execução inclui a memória usada por ela. Não é o consumo isolado do painel.

## Comunicação

O QEMU liga a UART virtual do Linux a um canal local do Windows com nome aleatório por execução. Não há porta de rede, servidor web, comando de shell remoto nem conexão com o tablet. O nome aleatório reduz colisões, mas não constitui autenticação para uso em rede. O canal termina com o emulador.

O programa ARM lê eventos evdev. A cada mudança de estado a VM emite uma linha FRAME. O agente em desktop-agent/windows.py valida o formato, compara os quatro estados com os anteriores e consulta apenas as métricas que mudaram. Os valores numéricos voltam ao Linux em mensagens ND1. O leitor em embedded-linux/meter.c desenha os algarismos no framebuffer e responde com ACK. A resposta contém o mesmo índice e o mesmo valor. As métricas usam GlobalMemoryStatusEx, shutil.disk_usage, os.cpu_count e GetTickCount64.

## Verificação

A partir da pasta NexusDeck, execute uma rodada por vez. O laboratório já preparado permite a execução direta.

~~~powershell
python emulator/touch.py --buildroot --windows
python emulator/touch.py --buildroot --windows --manual --check-window
python emulator/touch.py --buildroot --windows --manual
~~~

O primeiro teste simula um toque em cada área, espera as quatro confirmações e inspeciona o desenho dos algarismos na captura do QEMU. O segundo abre a interface oculta, simula um clique do mouse, verifica o retorno e fecha a VM. O terceiro abre a janela para uso manual. A execução gera o registro em tests/buildroot/windows.txt.

Para reconstruir os componentes do laboratório inicial, execute scripts/lab.ps1, scripts/touch.ps1 e scripts/meter.ps1 nessa ordem. O modo de laboratório usa o kernel Debian e a estrutura do Buildroot. A opção --buildroot exige o kernel e o sistema de arquivos compilados pelo Buildroot.
