# Retro64 0.6.0 — novo backend SSA e otimizações cumulativas

Idealizador: Kawan Machado. Base fixada em
`8623e490a8773fcb6c10f424cebbdb0ac44e88ea`. A revisão é gerada a partir de
manifestos com preimagem SHA-256, não por troca de configuração gráfica.

## Benchmark 0.5.0 recebido

Arquivo 20261231-163036-921837.zip, cinco repetições de 18.000 retro_run
e 1.800 de aquecimento. Dez execuções válidas na medição.

| Indicador (mediana) | Next | Retro64 0.5.0 | Variação |
|---|---:|---:|---:|
| retro_run/s | 1008,389 | 1071,359 | +6,24% |
| P95 ms | 1,226491 | 1,183507 | -3,50% |
| P99 ms | 1,843445 | 1,620198 | -12,11% |
| RSS KiB | 325532 | 325984 | +0,14% |

Quatro de cinco rodadas favoráveis; a primeira foi -0,20%.
A mediana pareada foi +6,97%. Não são FPS internos do jogo. Histórico 135
execuções, 134 válidas. Estes dados não medem 0.6.0.

## O que mudou

| Manifesto | Implementação |
|---|---|
| spill060 | Dentro dos buckets de distância/liveness existentes do alocador legado, prefere vítima limpa; considera as duas metades do GPR. |
| fusion060 | ADDU 32-bit em LEA base+índice quando destino distinto das entradas, sem tocar o caminho ADD/ADC que depende de flags. |
| dispatch060 | Move para início da lista limpa entradas genéricas acessadas, sem alterar ordem entre variantes do mesmo PC ou invalidadores. |
| tier060 | ParaLLEl-RSP: valida palavras IMEM completas em hits do hash, contabiliza entradas e recompila até 128 regiões candidatas após 64 despachos; funde LUI+ORI com destino igual, fora de delay slot e entrada de branch. |
| pipeline060 | PBO persistente com fence por slot, validação de solicitação prévia, drena slot antes de leitura e descarta histórico incompatível. Cópia síncrona lê o slot atual. |
| hot060 | CPU VR4300: promove até 64 entradas KSEG0 genéricas limpas observadas 64 vezes pelo dispatcher C; recompila sem invalidar ponteiros ativos à força; fusão ORI/XORI conservadora fora de alvos. |
| region060 | Janela experimental intermediária de quatro registradores extras em região linear, preservada como alvo de isolamento. |
| ssa060 | Substitui essa janela pelo novo IR SSA, DCE/CSE, folding, simplificações algébricas, fusão de imediatos, linear scan e spill em stack host. |

Correção cumulativa no manifesto readback050: chama ptrClientWaitSync diretamente
quando renderer não threaded, porque o wrapper wrClientWaitSync tem retorno void.
O alvo reference-050 incorpora essa correção de compilação; não é byte a byte
igual ao core medido. O gitlink de bootstrap gnulib não é utilizado pelo Makefile
libretro que compila os arquivos Lightning gerados já incluídos no upstream.

## Escopo exato de SSA e alocação

O novo IR representa valores GPR VR4300 de 64 bits; operações MIPS de 32 bits
fazem extensão de sinal. Cada definição cria versão SSA, CSE pode reutilizar
expressões equivalentes, DCE retém apenas valores necessários nas saídas.
Intervalos de vida são calculados sobre a região inteira. O linear scan usa
RAX, RCX, RDX, RBX, RBP, RSI, RDI, R8–R14 (14 GPRs); RSP reserva-se à pilha
e R15 é scratch. Spills são unidades de 8 bytes; os registradores host usados
são salvos/restaurados na fronteira. Não atravessa chamadas do host.

Decodificação/lowering atualmente abrange ADDU/SUBU, DADDU/DSUBU, ADDIU/DADDIU,
AND/OR/XOR/NOR, ANDI/ORI/XORI, LUI, SLT/SLTU/SLTI/SLTIU, shifts imediatos
SLL/SRL/SRA e DSLL/DSRL/DSRA incluindo variantes 32; NOP e destino zero
sem efeitos. Overflow das instruções não trapping é modular. O novo caminho
só entra em regiões lineares certificadas, de 8 a 24 instruções, sem target
intermediário, exceção síncrona ou alteração de mapeamentos especiais.
Faz writeback na entrada e reconstrói mapa legado na saída.

**Limite importante:** não é ainda um SSA de CFG integral para toda a ISA VR4300.
Branches, delay slots, stores/loads, TLB, COP0/COP1, traps, MULT/DIV, HI/LO,
shifts variáveis, operações com overflow trapping e outros opcodes continuam
no backend consolidado. O alocador é global dentro da região SSA, não
substitui o HOST_REGS=8 do backend legado. Ainda não há phi/renomeação global
entre basic blocks ou alocação global através de chamadas/exceções.
O hot tier CPU observa despachos C, não todos os saltos nativos encadeados.
Não afirmar que todas as regiões serão selecionadas ou que haverá ganho de
desempenho: o custo de transição do backend pode exceder ganhos em regiões
curtas. Variante eager é experimental para medir cobertura sem esperar promoção.

RSP: a segunda compilação é específica do conteúdo do microcódigo, não do nome
ou ID do jogo. Falha de cache continua compilando o código normal; sem
otimizações específicas de títulos presumidas. HLE continua por padrão.

## Validação

- 50 testes automatizados sem ROM aprovados, incluindo compilação e execução
  de código de máquina em 1.600 regiões de 24 instruções, cinco estados cada
  (8.000 execuções); pressão de 24 saídas ocupou máscara 0x7fef e gerou spills.
  Valores dos 32 GPRs foram comparados com referência independente.
- Teste real do JIT ParaLLEl-RSP compilado e linkado com todos os objetos
  Lightning/RSP; executou código sintético frio/quente, confirmou mudança de
  ponteiro de código após promoção, troca e restauração IMEM e delay slots.
- Aplicação de patches cumulativa, instrumentação, eager, safe e todos os
  grupos isolados verificada por preimagem. Unidades de tradução CPU (incluindo
  eager), RSP e GPU compiladas; GPU com cabeçalho GL mínimo de verificação.
- Não foi possível validar build integral neste ambiente (NASM e headers GL
  completos ausentes). Nenhum binário do núcleo é entregue. Compatibilidade,
  savestates, sincronização real de GPU e desempenho em jogos precisam ser
  testados. A correção do wrapper GL foi encontrada em checagem de compilação.
- Não foi executado PGO em jogos neste ambiente; o script train automatiza
  treinamento com ROMs locais, saída normal e verificação de .gcda.

## Testes recomendados

```bash
bash build.sh --target comparison --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64"
bash build.sh --target ssa-eager --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases retro64-optimized retro64-ssa-eager
```

Observe `Retro64 SSA: hot_recompiles=... regions=... instructions=... spills=... hostmask=...`
no log (e em result.json quando presente). Ausência de log não significa zero.

```bash
bash build.sh --target safe-cpu --jobs 4 --offline
bash build.sh --target rsp-comparison --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases next-rsp-reference retro64-rsp
python3 scripts/test-rsp-jit.py --offline
```

Safe-cpu é fallback sem tier CPU/SSA. LLE usa o perfil ParaLLEl-RSP em
ambos os núcleos; HLE continua padrão de comparação principal.

PGO, nativo Linux:
```bash
python3 scripts/pgo.py generate --offline
python3 scripts/pgo.py train --rom "/caminho/jogo.z64" --frames 18000 --offline
python3 scripts/pgo.py use --offline
python3 scripts/benchmark.py "/caminho/jogo.z64" --cases retro64-optimized retro64-pgo
```
Repita --rom para treino multi-jogo; --rsp treina LLE. Não altera ROM/saves.
