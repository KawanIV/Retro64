# Arquitetura N64 e oportunidades de otimização Retro64

A prioridade é preservar o contrato observado pelos jogos, não simular
cada componente de uma forma genérica ou reduzir qualidade às cegas.

| Componente | Particularidade relevante | Aplicação 0.2.0 / investigação |
|---|---|---|
| NEC VR4300 | ISA MIPS III, registradores de 64 bits, delay slots e exceções precisas | Mantém tradução e temporização existentes; reduz alocações do JIT. Investigar eliminação de extensões redundantes, especialização de acessos e encadeamento de blocos com invalidação correta. |
| RDRAM | Memória compartilhada por CPU/RCP, 4 MiB ou 8 MiB em consoles expandidos | Não assumir independência de regiões DMA; medir custo de byte-swapping e acessos a memória. |
| RSP | Processamento escalar/vetorial, DMEM/IMEM de 4 KiB cada | Explora áudio em ponto fixo, saturação, processamento por blocos e layout com byte-swapping. |
| RDP | Rasterização, combiner, TMEM, z-buffer e blend específicos | Cache de estados GL e CRC estrito; não remove readbacks ou framebuffer effects por padrão. |
| VI | Interface de vídeo, atualização nominal distinta do quadro interno | Não confundir retro_run, callback de vídeo e FPS interno. |
| AI / PI / SI / SP | Registradores, DMA, interrupções e sincronização | Não alterar prazos ficticiamente; avaliar buffers somente com testes de sincronismo. |

## Como jogos eram programados e o que investigar
- Muitos jogos usam display lists e microcódigos gráficos/áudio recorrentes
  (famílias F3D/F3DEX/F3DEX2 e variantes), mas existem microcódigos próprios.
  HLE pode reconhecer operações em alto nível, reduzindo trabalho do host.
  Não assumir que todos os jogos usam a mesma versão ou semântica. Classificar
  por microcódigo identificado, preservar fallback e validar casos incomuns.
- A DMEM é pequena; tarefas de áudio trabalham em lotes com aritmética
  de ponto fixo. Isso permite SIMD exato, se for preservada ordem,
  arredondamento, saturação e sobreposição de buffers. Esta oportunidade
  foi aplicada no 0.2.0, não apenas proposta.
- Jogos reutilizam display lists, estados e objetos. Reduzir chamadas
  redundantes é promissor quando a identidade do objeto, estado e
  invalidação são conhecidos. Não reutilizar resultados de texturas
  apenas por endereço; conteúdo, formato, paleta e alterações importam.
- Jogos usam framebuffer para efeitos, e alguns leem dados de volta pela
  CPU. A dessincronização do RDP, DMA e thread de renderização pode
  quebrar a lógica. Priorizar otimizações de readback medidas e por jogo.
- Código MIPS frequentemente usa padrões de 32 bits mesmo com GPRs de 64.
  Uma análise de fluxo pode eliminar extensões redundantes, mas deve
  considerar operações de 64 bits, exceções, delay slots e código
  automodificável. Comparar interpreter/dynarec com homebrew autorizado.
- O FPS interno de muitos jogos é inferior à taxa de atualização de VI.
  Ganho deve reduzir o custo de manter 100% da velocidade, não elevar
  arbitrariamente o FPS lógico ou introduzir frameskip.

## Hipóteses ainda não implementadas
Cache semântico de microcódigo baseado em identidade e invalidação; bloco
JIT com análise de liveness/constantes e fastmem protegido; SIMD de kernels
LLE, cache de TMEM, tarefas assíncronas com dependências demonstradas,
PGO por conjunto de jogos, caminhos especializados por GPU. Nenhuma
hipótese é tratada como ganho comprovado. 
