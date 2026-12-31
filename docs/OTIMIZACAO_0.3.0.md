# Retro64 0.3.0 — Advanced Dynarec & Microcode Optimization

## Logs da 0.2.0 (sessão 150657)

Cinco pares válidos na métrica de temporização, não validados visualmente.
| Métrica mediana | Next | Retro64 0.2.0 |
|---|---:|---:|
| chamadas retro_run/s | 985,9106 | 1032,5600 |
| p95 duração retro_run (ms) | 1,26833 | 1,21513 |
| p99 duração retro_run (ms) | 1,84179 | 1,86234 |
| CPU segundos do processo | 15,351017 | 15,347334 |
| RSS máximo amostrado (KiB) | 324364 | 326160 |

Razão de medianas: +4,73% throughput. Mediana da diferença pareada: +1,46%.
Rodadas: +43,94%, +1,46%, +1,40%, +4,73%, -1,61%. Primeira rodada da referência
foi excepcionalmente lenta, portanto não tratar a razão de medianas como
prova de ganho universal. p95 melhorou 4,19%; p99 piorou 1,12%. Nenhuma
rejeição de áudio pelo callback do frontend (não mede underrun físico).
CPU segundos praticamente iguais e RSS mediano subiu 1796 KiB. Mantida
base 0.2.0 sem afirmar superioridade definitiva. 105 execuções históricas,
21 grupos, sete arquivos de origem; hashes e agregados no diretório benchmarks.

## Lista de mudanças novas

### A. Recompilador VR4300 (dynarec030)
- Busca de registrador e registro comum entre duas instruções via igualdade
  vetorial SSE2, máscara e ctz; mantém primeira correspondência, exclusão
  do ESP, faixa signed char e fallback escalar.
- Evita passes de carregamento de constantes quando nenhuma pode ser emitida.
- Evita duplicatas de endereço na atualização de hash de blocos, sem mudar
  as regras de validade, expiração ou encadeamento.
- Compacta MOV 64-bit com imediato zero-extendido ou sign-extendido de
  32 bits quando representável; mantém MOVABS para o restante.
- Corrige REX em MOV64 e cópia de 64 bits com soma imediata zero.
- Codifica CMP-EAX imediato com opcode de acumulador quando menor.
- Materializa SLT, SLTI, SLT64 e comparação maior que zero via SETcc/MOVZX,
  sem ler constantes de memória; preserva flags da comparação original.
- Fastmem LW: apenas endereço KSEG0 constante, alinhado, dentro da RDRAM
  alocada, destino vivo, sem TLB, cache JIT com mapeamento RW/RX idêntico,
  e destino RIP-relativo representável; demais situações caem no caminho
  existente. Não é fastmem por fault handler; não altera stores, MMIO,
  páginas, temporização ou verificação de código.
- Guarda contra shift por índice negativo e leitura de constmap[-1] na
  geração de certos acessos; valores desconhecidos não são usados como
  constantes.

### B. HLE (microcode030)
- Cache de 16 entradas com slot recente e substituição circular; não escreve
  além do limite. Chave inclui tamanho de código, tipo e modos HLE.
- Snapshot byte a byte da região que o detector normal pode ler (máximo
  1984 bytes) comparado em cada hit, com limite conservador de 4 MiB.
- Tarefas de áudio usam o detector ABI original em cada execução e tarefas
  não convencionais leem IMEM atual, evitando falsa identidade por endereço.
  Não altera os handlers existentes.
- Somas de identificação SSE2 com SAD e cauda escalar; equivalência exata
  em vez de mudar algoritmo de identificação.
- Lista de áudio consome pares de palavras completos; ignora palavra final
  incompleta em lista malformada. Não pré-carrega comandos futuros,
  preservando mudanças de memória provocadas por callbacks.

### C. RSP LLE (rspvec030)
- CXD4: seleção dos elementos vetoriais 2–7 com shuffles diretos de VR,
  evitando escritas temporárias na pilha e inserções escalares.
  Caminhos ARM e escalar inalterados.
- Perfil padrão continua HLE. Essa mudança é relevante quando usuário
  seleciona RSP CXD4/LLE em configuração que o suporta.

### D. GLideN64 (display030)
- Cache limitado a 16 identidades de microcódigo com comparação exata de
  4096 bytes de código e 2048 bytes de dados alinhados, quando dentro da
  RDRAM. Hits reutilizam metadados, não resultados gráficos.
- Busca corrente rápida e promoção por splice de lista; nunca expulsa
  registro de despacho ativo. Alterações de conteúdo no mesmo endereço
  são verificadas na fronteira de tarefas, via gSPLoadUcodeEx existente.
  Mantém comportamento legado para dados não alinhados nessa fronteira.
- Atualiza dispatch se variante Rej/fast3DPersp muda mesmo com tipo igual.
- Protege limites de texto do identificador, ausência de delimitador,
  buscas de versão em strings e leitura antecipada do próximo comando.
- Não é cache de Display Lists compiladas. Não reutiliza resultados de
  vértices, matrizes ou estados gráficos.

### E. Profiling e compilação
- Na compilação diagnóstica, internal.json inclui jit_observation:
  consultas amostradas 1/32 em get_addr_ht, recompilações observadas por
  endereço e colisões descartadas. Não mede todas as execuções de
  blocos, pois saltos nativos podem não passar pelo helper.
- PGO nativo experimental com etapas separadas e área estável, usando GCC.
  Binário normal nunca substituído. LTO opcional mantido.
- Build comparativo inclui quatro grupos novos. Isolamento explícito
  usa 0.2.0 como referência. Manifesto/hash exige os patches aplicáveis.
- Rust: calibrador consultivo da 0.2.0 permanece; não foi movido ao JIT.

## Evidências e limites
- 29 testes automatizados Python/C/C++ aprovados (23 anteriores + 6 novos).
  Novos: mapas de registradores diferenciais e exclusão do ESP; execução
  de código x86-64 gerado e comparação com referência, incl. sinais,
  alias e extremos; guardas de fastmem; seleção vetorial CXD4; cache HLE,
  checksum e mutação de código; cache gráfico com mutação/evicção.
  Teste de métricas ampliado para perfil JIT.
- Patches 0.1.4 + 0.2.0 + 0.3.0 + instrumentação aplicados em conjunto
  em 23 arquivos com SHA-256/anchors originais.
- Unidades de tradução GBI.cpp, RSP.cpp, CRC_OPT.cpp, new_dynarec.c,
  alist.c, hle.c, plugin.c e CXD4 rsp.c compiladas individualmente com
  flags do Makefile; emitter x64 e su.c incluídos textualmente.
  Header de compatibilidade local GL/gl.h usado devido à ausência
  das dependências gráficas do sistema (não distribuído).
- Fluxo de flags GCC PGO exercitado em programa sintético; núcleo PGO
  não compilado integralmente. Rust não compilado neste ambiente.
- Não houve link integral, execução de ROM, benchmark da 0.3.0 ou
  validação no PC antigo. Uso experimental.

## Não implementado nesta versão
Recompilador multinível com hot-block recompilation ativa (há coleta
de observações, não seleção automática de hot blocks), nova IR, fusão
generalizada de instruções MIPS, redesign completo da alocação de
registradores (apenas aceleração de busca), fastmem por page faults,
cache nativo persistente, compilação assíncrona de blocos, recompilador
próprio RSP, compilação de Display Lists, dispatch HLE/LLE automático por
microcódigo. O upstream possui HleForwardTask retornando -1 nesta revisão;
não prometemos fallback automático. O seletor de RSP existente permanece.
Essas alterações exigem execução diferencial de ROM/homebrew autorizado
e verificação de DMA, TLB, delay slots, interrupções e exceções.
