# Controles do Windows

Na pasta NexusDeck, abra **Controles NexusDeck.cmd**. Aguarde a janela e o valor do volume aparecerem. O painel inicia com uma leitura de áudio. Clique e solte no mesmo botão para agir. Arrastar para fora, voltar e soltar cancela o toque. Pressione **Esc** para fechar.

| Botão | Ação |
|---|---|
| Microfone | Alterna o mudo do microfone padrão do Windows. Mostra ATIVO, MUDO ou AUSENTE |
| Trocar saída | Passa à próxima saída de som ativa. Mostra a posição, o total de saídas e o nome da atual |
| Volume − e Volume + | Diminuem ou aumentam o volume da saída multimídia padrão em cinco pontos percentuais, entre 0 e 100 |
| Silenciar | Liga ou desliga o mudo da saída. O quadrado vermelho no alto indica mudo ligado |
| Anterior, Reproduzir / Pausar e Próxima | Enviam o comando à sessão de mídia selecionada pelo Windows |
| Calculadora, Bloco de Notas e Explorador | Abrem o programa escolhido. O mesmo atalho só pode ser acionado uma vez por segundo |

O botão **Microfone** altera o mudo da entrada de áudio padrão para multimídia. O NexusDeck não grava som. ATIVO significa que o mudo dessa entrada está desligado. Um programa pode usar outra entrada ou manter o próprio mudo. AUSENTE indica que o Windows não entregou uma entrada padrão utilizável. Ao conectar um microfone, aguarde a atualização do painel antes de tocar.

**Trocar saída** percorre os dispositivos ativos em ordem de nome e volta ao primeiro após o último. Com apenas um dispositivo, a saída permanece igual e o painel indica Indisponível. O agente altera as funções de sistema e multimídia e não solicita alteração da saída de chamadas. Programas com saída própria podem continuar no mesmo dispositivo. Cada saída mantém o próprio volume. Confira o volume do destino antes de retomar a reprodução, principalmente ao usar fones.

**Quando o volume muda fora do painel**, a nova leitura aparece automaticamente. Em repouso, o Linux consulta o Windows a cada segundo. O Windows só responde se o estado mudar. A atualização mantém os indicadores da última ação. Três traços no campo do volume indicam que o Windows não forneceu uma leitura. A saída volta a ser consultada automaticamente.

## Como entender os avisos

- **Concluído** indica que o Windows aceitou o pedido. Para um aplicativo, isso confirma que o processo foi iniciado.
- **Sem sessão de mídia** indica que o Windows não encontrou um reprodutor ativo. Inicie uma música ou vídeo em um aplicativo compatível e tente de novo.
- **Indisponível** pode indicar uma função que o reprodutor não oferece, uma entrada ou saída ausente, falta de uma segunda saída, um clique repetido ou dependências de mídia ausentes.
- **Falha no Windows** indica erro ao executar o pedido. Confira a janela de terminal do lançador.

## Instalação da mídia em uma nova cópia

Para instalar as dependências do agente com CPython 3.14 de 64 bits no Windows, execute na pasta NexusDeck

~~~powershell
python -m pip install --only-binary=:all: --require-hashes --target emulator/cache/winrt_deps -r desktop-agent/requirements-winrt.txt
~~~

Os hashes correspondem aos pacotes usados nesta máquina. Outras versões do Python podem exigir outro conjunto de pacotes. O volume e o mudo usam Core Audio. A troca de saída depende da interface IPolicyConfig disponível no Windows testado. Os três atalhos usam caminhos definidos em desktop-agent/controls.py.

## Testes sem alterar o computador

~~~powershell
python tests/test_controls.py
python emulator/touch.py --buildroot --controls
python emulator/touch.py --buildroot --controls --manual --check-window
~~~

O primeiro comando testa o agente com objetos simulados. O segundo inicia Linux ARM, simula as ações do Windows, verifica toques, cancelamentos e pixels da tela e executa 100 toques alternados de volume. O terceiro verifica a janela oculta com ações simuladas. A captura [audio-controls.png](../tests/buildroot/audio-controls.png) mostra a troca de saída e o microfone em mudo com dispositivos simulados. Os artefatos do segundo ficam em [controls.txt](../tests/buildroot/controls.txt) e [controls.png](../tests/buildroot/controls.png). As barras vermelhas da captura representam situações de erro simuladas.

## Comunicação local

O QEMU liga a UART do Linux a um canal local do Windows. A rede da máquina virtual está desativada. Cada ação exige uma liberação recente do mouse no botão correspondente. A mensagem N2T contém a sequência e o número da ação. O Windows devolve N2R e o Linux confirma o desenho com N2A. A ação 9 só consulta o áudio durante a inicialização.

Em repouso, N2Q consulta o volume e o mudo. N2V leva alterações ao painel e N2S confirma a atualização. Essas consultas não usam a fila de cliques e não acionam aplicativos. O código 999 representa uma leitura de áudio indisponível. O registro local omite as consultas periódicas sem alteração.

A ponte usa M para o microfone e O para a saída. O Windows enumera as saídas ativas localmente. A máquina virtual não envia caminhos nem identificadores de dispositivos. O agente envia N2D com o estado do mudo de entrada e o nome abreviado da saída. O ARM confirma com N2K. A atualização em repouso também detecta conexão, desconexão e mudanças feitas nas configurações do Windows.
