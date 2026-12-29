# NexusDeck

O NexusDeck transforma uma tela de toque em um painel de controle para o Windows. O protótipo roda Linux ARMv7 no QEMU. O mouse simula o toque e o agente local executa os comandos no computador.

![NexusDeck com o microfone silenciado e a saída HDMI selecionada no teste simulado](tests/buildroot/audio-controls.png)

*A captura mostra dispositivos simulados. As duas barras vermelhas indicam comandos de mídia indisponíveis durante o teste.*

## Primeiros passos

O repositório contém o código-fonte. Para testar o agente sem iniciar o Linux nem acionar controles reais, use Python de 64 bits no Windows e execute na raiz do projeto

~~~powershell
python tests/test_controls.py
~~~

Para usar a tela, siga o [guia de compilação do Buildroot](docs/buildroot.md#reconstrução-no-windows). A primeira compilação baixa dependências e pode levar mais de uma hora. A versão testada usa Windows 10, PowerShell 7, Python 3.14, QEMU, Linux 6.12.120 e Buildroot 2026.11. Os comandos de mídia também exigem os [pacotes WinRT](docs/controles.md#instalação-da-mídia-em-uma-nova-cópia).

Depois de preparar a imagem, abra um dos lançadores na pasta do projeto. Pressione **Esc** para sair.

| Como abrir | O que faz |
|---|---|
| Controles NexusDeck.cmd | Silencia o microfone, troca a saída, ajusta o volume, controla a mídia e abre três aplicativos |
| NexusDeck Windows.cmd | Consulta memória, disco, processadores e tempo ligado |
| Abrir NexusDeck.cmd | Simula toques sem executar ações no computador |

O microfone, a saída de áudio, o volume e o indicador de mudo acompanham mudanças feitas no próprio Windows. Veja o [guia dos controles](docs/controles.md) para entender os avisos e executar os testes.

## Estado do protótipo

A máquina virtual Cortex-A7 usa tela de 1280 × 800 e uma conexão serial local, sem rede. O agente aceita apenas ações predefinidas. Consulte a [comunicação com o Windows](docs/windows.md) e o [registro de testes com dispositivos simulados](tests/buildroot/controls.txt).

A troca de saída foi testada com alto-falantes e HDMI. O mudo do microfone foi testado por simulação e ainda precisa de validação com uma entrada física. Cada saída mantém seu próprio volume.

O projeto ainda não oferece uma imagem instalável em tablets físicos.
