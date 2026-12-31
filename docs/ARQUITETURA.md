# Arquitetura e plano técnico

## Decisão de arquitetura ADR-001 — candidato Mupen64Plus-Next

A escolha é provisória: Mupen64Plus-Next utiliza GLideN64 por padrão e acompanha
a evolução do núcleo Mupen64Plus; ParaLLEl-N64 mantém renderizadores legados úteis
em GPUs antigas. Comparar ambos e escolher por evidência antes de incorporar
componentes de um em outro. A compatibilidade e custo de um eventual port dos
renderizadores legados ainda não foram estudados no código-fonte real.

## Infraestrutura do 0.1.1

- scripts/build.py: checkout versionado, compilação, logs, checagem de ELF64 e
  exportações Libretro, hashes. Preserva fontes originais e submódulos.
- profiler/: proxy C que carrega um núcleo Libretro por dlopen e encaminha as
  funções da API. Cronometra retro_run, callbacks de áudio/vídeo e intervalo de
  início a início, sem modificar o comportamento pretendido do núcleo.
- scripts/benchmark.py: executa RetroArch com perfis de teste isolados e
  extrai resumos de medições de tempo, atividade, memória e callbacks.
- tests/: núcleo e frontend sintéticos.
- .github/workflows/: teste automático e compilação upstream manual, quando
  importado em um repositório GitHub. Nenhum repositório remoto foi criado.

## Arquitetura alvo (a validar no upstream)

ROM -> tradução MIPS VR4300/interpreter/JIT -> memória e dispositivos
-> RSP (HLE/LLE) -> RDP / renderizador -> frontend Libretro

Prioridades após baseline:
1. Medir tempos internos CPU/JIT, RSP, RDP, textura e sincronizações. Avaliar
   perfil de hardware, driver e gargalos reais.
2. Otimizar renderizador com base em contadores. Manter a fidelidade e criar
   regressões visuais; avaliar caminhos legados sem depender de Vulkan.
3. Auditar dynarec para reduzir trabalhos redundantes, preservando TLB,
   interrupções, exceções, auto-modificação de código e semântica MIPS.
4. Auditar localidade, SIMD com dispatch e fallback SSE2; medir PGO e LTO
   separadamente. Não usar -march=native em builds distribuídos.
5. Testar threading apenas com evidência em dual-core, além de latência de áudio.
6. Autocalibração conforme resultados validados por jogo/hardware; integrar
   como opção experimental no RetroLinux, mantendo os núcleos anteriores.

## Referências oficiais consultadas

- https://docs.libretro.com/library/mupen64plus/
- https://docs.libretro.com/library/parallel_n64/
- https://github.com/libretro/mupen64plus-libretro-nx/blob/develop/Makefile
- https://github.com/libretro/parallel-n64/blob/master/Makefile
- https://github.com/libretro/libretro-super/blob/master/recipes/linux/cores-linux-x64-generic

## Decisão ADR-002 — candidato experimental 0.1.4

Os benchmarks 0.1.3 em Super Mario 64 mostram cerca de 45,6% do tempo
interno em GLideN64 display lists (tempo inclusivo). Próximo passo:
reduzir overhead de estados e texturas, sem desabilitar efeitos.
A variante candidata é construída da revisão Next fixada com
optimization/edits.json; a referência permanece sem patches.
A promoção ao RetroLinux permanece dependente de testes A/B e compatibilidade.

## Decisão ADR-003 — geometria e shaders na 0.1.5

A avaliação 0.1.4 indicou +5,37% na mediana e apenas +1,31% na média
de ciclos/s, quatro de cinco rodadas favoráveis, com variabilidade e P95 pior.
As mudanças ficam provisórias. Os patches geometry.json e shader.json são
independentes e partem do mesmo commit, com a 0.1.4 sempre presente nos
candidatos. A referência 0.1.4 recompilada separadamente permite atribuir
ganhos incrementais e rejeitar uma família sem perder a outra.
