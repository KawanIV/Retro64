# Retro64 0.5.0 — alterações e validação

Idealizador: Kawan Machado. Base cumulativa 0.4.0 sobre Mupen64Plus-Next
fixado em `8623e490a8773fcb6c10f424cebbdb0ac44e88ea`. Os novos
manifestos são patches de código-fonte verificáveis por SHA-256; não consistem
em redução de configuração gráfica. O ZIP não contém ROM ou núcleo compilado.

## Mudanças implementadas

| Grupo | Alteração | Invariante |
|---|---|---|
| native050 | DMULT/DMULTU/DDIV/DDIVU em x86-64; montagem dos operandos 64 bits usando R8/R9, R10/R11 para salvar RAX/RDX e R15 reservado | HI/LO, rs/rt, PC e RAX/RDX preservados conforme helper anterior; divisor zero e INT64_MIN/-1 não provocam exceção do host. O caminho upstream para operando registrador zero permanece. |
| dynmem050 | LW/LWU dinâmico com TLB: SIB escala 4 elimina shift separado | Teste de sinal da entrada TLB, branch de exceção, stub, zero-extension e outras larguras preservados. |
| const050 | Memoização sob demanda de uma faixa constante por registrador host | Não atravessa branch target nem muda a lógica de fusão existente. Máscara superior usa índice módulo 64 em vez de shift indefinido. |
| cache050 | Atualiza slots dirty já presentes, inclusive slot 1 | Endereços de destino, invalidadores e verificação de blocos não alterados. |
| rsp050 | Merge CXD4 vetorizado com SSE2 (_mm_sub/mullo/add_epi16) | Aritmética modular de 16 bits, alias completo das entradas, fallback escalar. |
| readback050 | Cópia inteira quando stride coincide; fence na leitura persistente síncrona sem wrapper threaded | Espera pelo fence; glFinish em falha, timeout, falta de funções ou wrapper threaded. Caminho assíncrono original preservado. |

A geração nativa de MULDIV64 pode ser desativada na compilação com
`RETRO64_DISABLE_NATIVE_MULDIV64` para diagnóstico; a implementação antiga continua
presente. Flags INTERPRET_MULT64/INTERPRET_DIV64 também selecionam o caminho antigo.
Não se promete ganho de velocidade em todo jogo ou GPU. O RSP padrão do perfil
de benchmark continua HLE, portanto o ganho específico do CXD4 exige teste LLE.

## Frentes ainda não concluídas

- O alocador global ainda tem HOST_REGS=8. O código usa quatro registradores
  voláteis adicionais apenas dentro da sequência de multiplicação/divisão.
- A memoização acelera a fusão de constantes existente; não implementa um
  otimizador de fusão arbitrária de instruções ou SSA.
- Recompilação adaptativa em camadas e seleção automática de hot blocks não
  foram implementadas; cache de blocos e PGO opcional continuam disponíveis.
- Não há novo JIT especializado do RSP ou reconhecimento de rotinas específicas
  por jogo. O gitlink opcional gnulib do ParaLLEl-RSP não tem URL no snapshot;
  o build padrão mantém HAVE_PARALLEL_RSP=0. A implementação requer fonte
  completa e testes de microcódigo e temporização.
- A sincronização GPU foi alterada apenas no caminho persistente síncrono,
  não foi adicionada uma pipeline assíncrona nova.

## Validação

- 43 testes automatizados aprovados (seis novos).
- Teste de emissão nativa executou 80.800 combinações das quatro instruções
  em memória executável, comparando HI/LO com aritmética de referência e
  verificando PC e scratch. O teste usa emissores auxiliares equivalentes de
  teste; não é execução completa do núcleo.
- Testes de SIB executam loads gerados, incluindo base RBP e offsets negativos.
- Testes de memoização com blocos e consultas aleatórios; teste SSE2 de merge
  e alias; testes de estados do fence com mocks e cópia com stride/clipping.
- Manifestos aplicados sobre a revisão exata para o candidato, instrumentado,
  referência 0.4 e cada grupo isolado.
- Arquivos de tradução new_dynarec.c, rsp.c (CXD4), ColorBufferReader.cpp e
  opengl_ColorBufferReaderWithBufferStorage.cpp compilados separadamente
  usando os flags de build e cabeçalho GL mínimo para checagem de sintaxe.
- Build completo e renderização/compatibilidade real NÃO verificados neste
  ambiente (faltam cabeçalhos GL do sistema e NASM). Não foi gerado .so.
- Nenhum resultado de desempenho da 0.5.0 foi inventado.

## Último benchmark registrado (0.4.0)

Arquivo 20261231-160447-860260.zip; 5 rodadas por núcleo,
18.000 retro_run/execução, 1.800 aquecimento, 10/10 válidas. Medianas:

| Métrica | Next | Retro64 0.4 |
|---|---:|---:|
| Chamadas retro_run/s | 1028,82 | 1056,44 |
| P95 (ms) | 1,2212 | 1,1662 |
| P99 (ms) | 1,8472 | 1,7642 |
| RSS (KiB) | 326036 | 325172 |

Diferença de mediana +2,68% em throughput; não são FPS internos do jogo.
Houve uma rodada com diferença negativa. O hardware de desenvolvimento
é rápido e não representa automaticamente Celeron/Atom. Histórico preservado
em benchmarks/history.csv e history.json (125 execuções, 124 válidas).

## Teste principal

```bash
cd ~/Projetos/Retro64
bash build.sh --target comparison --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64"
```

Só compara Next e 0.5.0. O encerramento automático do runner permanece.
Para diagnóstico opcional: `bash build.sh --target isolation --jobs 4 --offline`.
Apenas quando houver regressão, escolher casos explicitamente com
`--cases retro64-040 retro64-native050 retro64-dynmem050 retro64-const050 retro64-cache050 retro64-rsp050 retro64-readback050 retro64-optimized`.
