# 0.5.1 — candidato RGBA16 (2027-01-01)

- Base histórica 0.5.0 Recovery R1, sem integrar SSA experimental da 0.8.
- Especialização da conversão RGBA5551 por cópia, preservando todos os modos de dithering, hack Paper Mario, alpha e layout de RDRAM.
- Testes locais do usuário: 3.840 casos de equivalência sem diferença; 120/120 checkpoints RAM da candidata iguais à referência Next.
- 12 comparações pareadas: média de throughput +2,33%, mediana dos deltas pareados +3,75%; candidata mais rápida em 10/12. Duas rodadas com latência elevada; ganho médio ainda a confirmar.
- Validação visual e compatibilidade multijogo pendentes. Não é promoção definitiva de estabilidade.
- Build padrão comparison-051 gera Next, 0.5.0 e a candidata separadamente. Manifestos das versões históricas e ferramentas de diagnóstico preservados.

# Recovery R1 — base 0.5.0

- Restaurada a pilha exata de 18 grupos e flags históricas da 0.5.0.
- Preservadas variantes 0.6/0.7.2/0.8 e auditoria das versões compatíveis.
- A/A explícito, ordem aleatória balanceada, input neutro, relatório pareado, seis ablações leave-one-out e comando único de recuperação.
- Nenhuma alteração de algoritmo de emulação; sem ganho novo alegado.

## 0.8.0 — candidato experimental
- SSA nativo multibloco em caminhos de queda sequencial que atravessam alvos de salto.
- Intervalos GPR globais por versões SSA, usos Phi nas arestas e cores como preferências da alocação nativa; 14 GPRs disponíveis.
- Coalescência de operandos e saídas, eliminação seletiva de recargas legadas, CSE com operandos comutativos normalizados.
- Invariantes de laço priorizam guardas; aliases aritméticos comprovadamente sem overflow ampliam a cobertura.
- Reutilização guardada de LW adjacentes por versão de memória/endereço; MOV.S e MOV.D normais finitos usando XMM/SSE2 e ponteiros FR.
- Auditor diferencial ampliado com contadores de traces, memória e FPU e relatórios de falhas; referência 0.7.2 normal/eager preservada.
- Escopo limitado: CFG arbitrário nativo, Phi resolvido por cópias em desvios, LICM geral, COP1 aritmético/conversões e TLB/MMIO no SSA ainda não completos.

## 0.7.2
- Restauração do mínimo de seis instruções para eager.
- Correção da fronteira SSA/legado para cadeias de constantes pré-materializadas.
- Auditor diferencial escalar/nativo opcional, com preservação do contexto host.
- Relatório de divergência por região, palavras VR4300, registradores e último escritor de referência.
- Validação falha se houver divergência, auditoria sem execução ou cobertura incompleta.
- Referência 0.7.1 preservada como alvo separado; sem confirmação em ROM até o teste local.

## 0.7.1
- Contenção da regressão eager: política de regiões igual ao normal.
- Rastreio opcional de regiões SSA e contador de regiões curtas adiadas.
- Qualificação de desempenho por identidade exata e checkpoints de RAM.
- Rodadas de validação retornam erro em caso de divergência.
- Correção a confirmar em jogo real; a causa fundamental das regiões curtas permanece em investigação.

## 0.7.0
- CFG limitado com dominadores, Phi, laços naturais e versões de memória.
- Especialização guardada de SSA inteiro e LW, com caminho original em caso de falha.
- Shift variável VR4300, imediatos ALU, janelas de 32 instruções e seleção inicial/hot.
- Planejamento de intervalos FPR/XMM, sem emissão COP1 experimental.
- Validação de RAM por checkpoint e comparação opcional de PNGs.
- Backend multibloco nativo completo, LICM e confirmação em jogos continuam pendentes.

# Changelog
## 0.6.0 — alocador SSA, hot tiers e pipeline GPU — 2026-12-31

- Novo backend SSA de regiões VR4300 com 14 GPRs host, linear scan, spills em pilha, CSE, DCE, propagação/fusão de constantes e operações inteiras 32/64 bits.
- Promoção CPU limitada a blocos KSEG0 genéricos observados pelo dispatcher; variante eager e fallback sem SSA.
- JIT RSP ParaLLEl habilitado no candidato, recompilação quente e comparação de IMEM exata.
- Seleção de vítimas limpas, fusão ADDU com LEA, cache clean MRU e pipeline persistente com proteção por slot.
- PGO automatizado para ROMs locais; perfil HLE ou RSP; histórico 135 execuções, 134 válidas.
- 50 testes Python/C/C++ e integração nativa real do RSP; build integral e jogos ainda a validar.

## 0.5.0 — JIT nativo, memória e RSP — 2026-12-31
- JIT: emissão x86-64 de DMULT/DMULTU/DDIV/DDIVU, incluindo casos extremos e preservação dos registradores legados.
- TLB: combina escala de offset e leitura de LW/LWU dinâmicos, mantendo testes e stubs.
- Compilador: memoização de runs de constantes e correção do deslocamento de máscara superior.
- Cache JIT: atualização de entradas dirty existentes em ambos os slots.
- RSP CXD4: merge vetorial SSE2 modular; fallback escalar.
- GLideN64: cópia contígua de framebuffer e fence no readback síncrono não-threaded com fallback.
- 43 testes aprovados, seis grupos novos isoláveis; 125 execuções históricas (124 válidas).
- Benchmark real e build integral pendentes; não há reescrita global do alocador ou novo JIT do RSP.

## 0.4.0 — VR4300, RSP e TMEM — 2026-12-31
- JIT: máscara de vítimas mapeadas no alocador; imediatos compactos de acumulador.
- Fastmem x86-64: LB/LBU/LH/LHU/LW/LWU/LD constantes com guardas e fallback.
- RSP HLE: reamostragem SSE2 bit-exata e somas de identificação sobre prefixos reaproveitados.
- DMA SP: memcpy de segmentos alinhados e contíguos, com callbacks e eventos preservados.
- CXD4 LLE: expansão de flags VCO/VCC/VCE com SSE2.
- TMEM: inversão de bytes e interleave de palavras em blocos SSE2.
- Hotfix de encerramento automático, histórico de 115 execuções e novos testes diferenciais.
- Desempenho integral e compatibilidade com jogos aguardam benchmark real.

## 0.3.0 — Advanced Dynarec & Microcode Optimization — 2026-12-31
- SSE2 para busca de registradores, constantes e cache de links.
- Emissão x86-64 compacta, SETcc/MOVZX e fastmem LW constante protegido.
- Cache HLE limitado e validado por conteúdo, seleção viva de áudio/IMEM, checksum SSE2.
- RSP CXD4: roteamento SIMD direto dos elementos vetoriais.
- GLideN64: cache limitado de snapshots de microcódigo e proteção do parser.
- Perfil diagnóstico de consultas JIT, recompilações e treinamento GCC PGO opcional.
- 105 execuções históricas, comparação padrão de dois núcleos.
- 29 testes automatizados aprovados; build integral e jogos pendentes.

## 0.2.0 — Otimização integrada experimental — 2026-12-31
- RSP HLE: SIMD SSE2/AVX2 em áudio de ponto fixo; transferências alinhadas e fallback escalar.
- JIT x86-64: pool limitado de 512 nós de mapeamento liberados.
- GLideN64: CRC32 estrito slicing-by-4, sem alterar chaves XXH3.
- Preserva a base 0.1.4; grupos antigos disponíveis sob demanda.
- Build LTO opcional e utilitário Rust de análise/autocalibração consultiva.
- Benchmark de dois núcleos, limite exato de chamadas, histórico agregado de 95 execuções.
- 23 testes automatizados aprovados; três unidades de tradução modificadas compiladas separadamente.
- Build integral, Rust e desempenho em hardware real ainda pendentes.

## 0.1.5 — Geometria SIMD e cache de shaders — 2026-12-31
- Multiplicação de matrizes 4x4 SSE2 com fallback para alias, ISA e autoverificação numérica.
- Transformação SIMD de vértices e vetores, clipping por máscara SSE2.
- Evita copiar posições que a iluminação não consome e evita transformar posições sem luz pontual F3DEX3.
- Cache frontal de 64 entradas para combiners, chaves completas e invalidação de ciclo de vida.
- Comparações de chaves inline; mapa ordenado e compilação de shaders mantidos.
- Mantém a referência 0.1.4 e adiciona builds por grupo, combinados e instrumentados.
- Verificação de hashes de todos os patches e teste sintético isolado de matriz.
- Desempenho e compatibilidade do emulador integral aguardam validação em hardware real.

## 0.1.4 — Primeiras otimizações gráficas — 2026-12-31
- GLideN64: acesso direto aos oito estados GL conhecidos, com fallback para outros estados.
- GLideN64: fast path inline de atributos de vértice; preserva atualização quando muda.
- GLideN64: reutiliza o registro de parâmetros de textura, sem mudar binds e filtros.
- Mantém referências originais; adiciona candidato normal e variante instrumentada otimizada.
- Comparação A/B com mesmos perfis, verificação de hashes e manifesto anexado aos logs.
- 13 testes automatizados aprovados, incluindo equivalência de chamadas GL simuladas.
- Desempenho e fidelidade do núcleo completo pendentes de validação em hardware real.

## 0.1.3 — Instrumentação interna — 2026-12-31
- Fixa as revisões usadas nos benchmarks 0.1.2.
- Adiciona variante diagnóstica com medição JIT, RSP, GLideN64, VI, texturas e readback.
- Mantém o baseline e o núcleo Retro64 normal inalterados.
- Exporta internal.json, resume métricas no CSV e valida os contadores após warmup.
- Adiciona testes C/C++ e aplica hooks somente sobre preimages SHA-256 exatas.
- Compilação parcial validada; build completo e execução pendentes no hardware real.

## 0.1.2 — Correção de submódulos
- Ignora somente gitlinks do ParaLLEl-RSP desativado; preserva as dependências obrigatórias.
- Build e 32 execuções de benchmark confirmadas pelo idealizador no Ubuntu.

## 0.1.1 — Fundação experimental — 2026-12-31
- Decisão provisória: Mupen64Plus-Next como candidato; ParaLLEl-N64 como referência.
- Bootstrap Git com trava de revisão, scripts Docker Linux/Windows, logs e hashes.
- Perfilador Libretro nativo em C e benchmark comparativo de três renderizadores.
- Diagnóstico de hardware, matriz de compatibilidade, CI e testes sintéticos.
- Ainda não foram compilados/testados os núcleos reais neste ambiente; sem
  alterações nos algoritmos de emulação e sem resultado de ganho de desempenho.
