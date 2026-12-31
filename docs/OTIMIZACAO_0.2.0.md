# Retro64 0.2.0 — candidato experimental

## Decisões a partir dos logs de 31/12/2026

A sessão 144559 tem 32 execuções de isolamento, 31 válidas na métrica
de temporização e uma inválida (0.1.4, rodada 6: 23.582 chamadas em vez de
18.000; não corrigimos o resultado artificialmente). Medianas válidas:

| Variante | n válido | retro_run/s |
|---|---:|---:|
| 0.1.4 | 7 | 1032,279 |
| Geometria | 8 | 1016,500 |
| Shaders | 8 | 1009,478 |
| 0.1.5 combinada | 8 | 1001,655 |

Não se trata de FPS interno do jogo nem de prova de regressão universal.
São medidas do cenário boot/attract, sujeitas a variação térmica, GPU,
driver e frontend. A 0.1.4 é base provisória, não versão vencedora definitiva.
O histórico reúne seis arquivos disponibilizados, 95 execuções e 19 grupos.
Não substitui comparação no mesmo hardware, perfil e sessão. Registra hash
de core, perfil e arquivo de origem. Não inclui ROMs nem traces brutos.

## Alterações reais no núcleo
- Audio HLE `alist.c`: soma saturada, mix Q15 e multiplicação Q4.4 SIMD;
  SSE2 base, AVX2 GCC com teste de capacidades em execução; cauda escalar;
  sobreposições parciais seguem a ordem original. Interleave SSE2 conserva
  a ordem de palavras do armazenamento little-endian. Clear usa memset por
  trechos alinhados da DMEM com wrap de 4 KiB; move usa memcpy apenas se
  ambos os intervalos alinhados não se sobrepõem nem atravessam a DMEM.
- JIT `new_dynarec.c`: pool limitado de 512 nós de lista já liberados;
  reinicialização dos campos pela rotina original; não guarda código
  recompilado extra, não altera política de invalidação nem memória guest.
  Libera o pool no cleanup. Não é um novo recompilador.
- GLideN64 `CRC_OPT.cpp`: CRC32 estrito slicing-by-4; 3 KiB adicionais
  de tabela, mesmo polinômio e seed; não muda XXH3 ou CRC de paletas.
- GL: mantém cache de estados/parâmetros de textura e fast path 0.1.4.
  Geometria SIMD e cache frontal de combiner 0.1.5 continuam opcionais.
- Compilação: alvo `optimized-lto` usa HAVE_LTCG=1 upstream. A comparação
  habitual continua sem LTO para manter uma referência comparável.
- Rust: utilitário std-only informa ISA/núcleos, mediana por caso,
  variação pareada e recomendação consultiva. Não altera opções. Requer
  pelo menos três pares válidos, 25% de folga e ausência de rejeição
  de amostras para recomendar Equilibrado provisoriamente. Não substitui
  teste em tempo real. Sem FFI e sem novas dependências do núcleo.
- Benchmark: dois cores, cinco repetições, 18000 retro_run, warmup 1800,
  ordem rotativa, erro explícito para contagem incorreta. Frontend
  recebe RETRO_ENVIRONMENT_SHUTDOWN após a chamada exata; --max-frames
  permanece como limite de segurança, e divergências continuam falhas.
- Correção do aplicador: todas as preimages SHA-256 são validadas contra
  a árvore original; alterações de grupos no mesmo arquivo são aplicadas
  em memória, com anchors únicos, antes da escrita.
- Testes: 23 testes Python/C/C++, incluindo histórico de variantes,
  simulação de frontend, operações de áudio escalar/SSE2/AVX2 quando
  suportado, limites de pool, CRC e combinação de patches.

## Validação e limites
Os três arquivos de código alterados foram compilados separadamente com
flags extraídas do Makefile da revisão fixada. Os patches 0.1.4, novos e
instrumentação foram aplicados juntos em cópia da fonte fornecida, sem
conflitos. Os testes sintéticos foram executados com GCC/G++.
Não foram realizados link completo, execução de ROM, validação em
RetroLinux, teste em GPU antiga, teste Rust (toolchain ausente), teste LTO
integral ou benchmark de performance do 0.2.0. Não há afirmação de ganho
mensurado da versão nova. PGO, mudanças profundas do compilador MIPS,
RDP/software, autocalibração automática e paralelismo ficam para validação
específica; não foram implementados nesta entrega.

## Testes recomendados
1. Compile target comparison e execute o benchmark padrão.
2. Faça teste visual, áudio e controles em gameplay real, incluindo
   salvar/retomar e jogos com microcódigos distintos.
3. Execute no PC antigo de referência do RetroLinux, além do Core 7 240H.
4. Se houver regressão, compile e teste os alvos de isolamento, apenas
   então. Para atribuição interna, use diagnostics com os casos
   retro64-instrumented e retro64-optimized-instrumented.
