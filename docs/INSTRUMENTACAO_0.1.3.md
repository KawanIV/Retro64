# Retro64 0.1.3 — Instrumentação interna

Revisão exata do Mupen64Plus-Next: 8623e490a8773fcb6c10f424cebbdb0ac44e88ea.
O ZIP de código-fonte fornecido pelo usuário tem esse commit no comentário Git
archive. Os 12 arquivos modificados são validados por SHA-256 antes da aplicação.

## Compilar sobre a instalação existente

Extraia o ZIP desta versão sobre a pasta Retro64 existente. Preserve upstream/,
dist/, results/ e ROMs (não inclusos no pacote). O lock fornecido fixa os mesmos
commits do benchmark. Não atualize upstream durante esta fase.

```bash
bash build.sh --target instrumented --jobs 4
```

O alvo compila uma cópia temporária do commit (via git archive), aplica os hooks
e produz dist/retro64_instrumented_libretro.so. Não edita upstream/next nem
sobrescreve retro64_libretro.so ou mupen64plus_next_libretro.so. Se precisar de
todos os núcleos, execute bash build.sh --jobs 4. O ambiente Docker 0.1.1 é
reutilizado de propósito; não há necessidade de instalar dependências no host.

## Benchmark no Ubuntu

```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases next-internal-reference retro64-instrumented --mode throughput --frames 18000 --warmup 1800 --repeat 3 --timeout 300
```

Para captar compilação JIT durante o boot (sem excluir o início):
```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases retro64-instrumented --mode throughput --frames 1800 --warmup 0 --repeat 1
```

Envie as novas pastas results/<data-hora> compactadas. Não envie ROMs.
O script configura RETRO64_INTERNAL_PROFILE_OUT e RETRO64_INTERNAL_WARMUP,
só para o núcleo instrumentado. O JSON interno é gerado quando deinit termina.
O benchmark verifica contagem de chamadas e inclui métricas no summary.csv.
O perfil explícito desativa o renderizador threaded, valor padrão da revisão.
As medições ainda exigem validação de imagem/áudio e opções efetivas.

## Como interpretar internal.json

- emu_slice: tempo de parede dentro de co_switch(game_thread), inclui execução
  de código nativo/JIT, dispositivos e operações gráficas. **Não** é CPU MIPS pura.
- jit_compile: invocações de new_recompile_block e duração de compilação.
  Conta tentativas, inclusive retornos sem bloco compilado.
- rsp_graphics, rsp_audio, rsp_other: tempo dentro de rsp.doRspCycles para cada
  tipo de tarefa. O HLE gráfico pode chamar GLideN64 dentro da mesma categoria.
- gl_display_list: processamento de display lists pelo GLideN64, incluindo
  geometria e etapas de comando gráfico HLE.
- gl_rdp_list: processamento de listas RDP diretas pelo GLideN64.
- gl_vi: VI_UpdateScreen, apresentação e trabalho associado no lado do host.
- texture_update, texture_crc: atualização de texturas e cálculo da chave CRC.
- color_readback: tempo de parede das rotinas de leitura do framebuffer de cor,
  incluindo espera síncrona onde presente; não é tempo de GPU exclusivo.
- texture_current_hit, texture_lru_hit, texture_miss: ramos reais do cache
  normal. Não incluem todos os caminhos especiais (framebuffer/background).
- total_ns é duração acumulada. max_ns é máximo observado, calls é quantidade.
  Esses tempos são inclusivos, sobrepõem-se e **não devem ser somados**.
  Um valor zero significa nenhuma chamada observada, não garantia de
  inexistência de custo em outros caminhos.
- Os relógios monotônicos e contadores atômicos introduzem overhead. Compare
  referências sem instrumentação para avaliar o impacto. Não usar os números
  instrumentados para declarar ganhos de otimização.
- O perfil inicia após o warmup em unidades de retro_run. Para a configuração
  não-threaded avaliada, a corrotina volta na interrupção VI. Não estender
  análises a modo multithread sem validar fronteiras e concorrência.

## O que não mudou

O núcleo normal continua idêntico ao baseline, sem delegar frameskip, alterar
precisão, cache, instruções MIPS ou resolução. Não há otimização funcional
ainda. Esta versão estabelece dados de gargalos antes de selecionar patches.
A próxima versão deve comparar cada patch com os binários originais e os
benchmarks em hardware antigo.

## Validação local

- Patch aplicado aos 12 arquivos da revisão fornecida; nenhum fonte upstream
  original foi alterado.
- Make dry-run comprovou a inclusão de retro64_metrics.c e seu objeto no link.
- Compilação real, com flags do upstream, dos objetos de métricas, RSP core,
  JIT, GLideN64 RSP, RDP, VI, TextureCache e EGLImage.
- Testes C/C++ de contadores, retorno antecipado, warmup, chamadas encadeadas,
  contrato JSON, revisão e testes anteriores: 9 aprovados.
- O ambiente não possui Docker, NASM e cabeçalhos GL. A compilação completa e
  link/execução do emulador instrumentado ainda precisam rodar no Ubuntu do
  usuário. As unidades libretro.c e três leitores OpenGL pararam na falta de
  GL/gl.h, que não é erro de instrumentação confirmado.
