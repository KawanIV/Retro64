# Retro64 0.1.4 — Primeiras otimizações gráficas

Idealizador: Kawan Machado. Base: Mupen64Plus-Next,
commit 8623e490a8773fcb6c10f424cebbdb0ac44e88ea (código e créditos upstream preservados).
O RetroLinux permanece inalterado.

## Motivação
A mediana dos três testes internos 0.1.3 em Super Mario 64 indicou
5.081,61 ms em processamento de listas GLideN64 para 11.136,50 ms
em emu_slice (45,6%, tempo inclusivo), 675.807 consultas de textura e
99,9485% de acertos de cache de textura. Não há evidência para reduzir
fidelidade gráfica ou para reescrever o cache CRC neste momento. O
tempo de compilação JIT não representa o tempo de execução da CPU emulada.

## Alterações de código
Todos os patches estão em optimization/edits.json, protegidos por SHA-256
dos arquivos originais. Aplicados a uma exportação descartável via git archive.

1. **opengl_CachedFunctions.h/.cpp**: os oito estados usados rotineiramente por
   GLideN64 (blend, cull face, depth test, depth clamp, clip distance, dither,
   polygon offset e scissor) passam a ter armazenamento fixo por instância,
   sem uma consulta hash e sem alocação de nó no caminho normal.
   Estados desconhecidos conservam o mapa original. GLESX continua sem
   DEPTH_CLAMP. A rotina reset agora invalida os registros reais, corrigindo
   o laço original que resetava uma cópia; os estados restantes não mudam.
2. **opengl_CachedFunctions.h/.cpp**: a comparação de atributos de vértices
   ocorre inline; a rotina externa é chamada só se houver mudança. Ordem,
   índice e valores das chamadas glEnable/DisableVertexAttribArray preservados.
3. **opengl_TextureManipulationObjectFactory.cpp**: o SetTexParameters
   reutiliza o registro do cache obtido na primeira consulta do handle. Se
   ausente, insere apenas na primeira alteração e envia todos os campos
   originalmente solicitados nessa chamada. Mantém filtros, wrap, anisotropia,
   níveis mipmap, binds e regras GLES/IOS/EMSCRIPTEN. Não muda a política de
   invalidação na exclusão de textura.

Não removemos comandos gráficos, draw calls necessários, sincronizações,
framebuffer, shaders, efeitos, nem alteramos tradução MIPS ou HLE. Não
adicionamos exigências de ISA ao projeto upstream. A compatibilidade SSE2
do núcleo integral ainda exige auditoria e testes em CPU antiga.

## Compilar e verificar
Extraia na pasta ~/Projetos (o ZIP contém a pasta Retro64) e mescle com
o projeto existente. Não apague
upstream/, dist/, results/ nem .git. A primeira opção recompila baseline e
candidato no mesmo ambiente; a segunda reaproveita baseline já compilado:

```bash
cd ~/Projetos/Retro64
bash build.sh --target comparison --jobs 4 --offline
# alternativa, só o candidato:
# bash build.sh --target optimized --jobs 4 --offline
```

Se não houver imagem Docker ou fontes locais corretos, retire --offline.
O alvo next sozinho não sobrescreve mais retro64_libretro.so. O alvo all
compila Next, Parallel e as três variantes. Os nomes de núcleo Libretro
internos continuam os do upstream, para não alterar identificação/saves
nesta fase experimental.

```bash
sha256sum dist/mupen64plus_next_libretro.so dist/retro64_libretro.so
retroarch -L "$PWD/dist/retro64_libretro.so" "$HOME/Projetos/Super Mario 64 (USA).z64"
```

Os hashes dos núcleos devem ser distintos. Teste manualmente imagem, áudio,
controles e save states; não sobrescreva saves importantes durante testes.

## Benchmark A/B sem instrumentação interna (principal)
```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases next-internal-reference retro64-optimized --mode throughput --frames 18000 --warmup 1800 --repeat 5 --timeout 300
```
Cinco rodadas em ordem alternada, mesmos perfis gráficos e de RSP,
sem alterar a resolução ou desabilitar recursos dentro do candidato.
O modo throughput remove limitações externas quando possível; ciclos por
segundo não são FPS internos do jogo. O teste automático usa apenas boot e
atração, sem inputs. Valide também em gameplay real. O runner verifica hashes
e revisão do candidato, recusa alias antigo e inclui build-manifest.json
na pasta de resultados. Use a mesma imagem/toolchain, driver e alimentação.
Compare mediana, dispersão, tempo de CPU, p95/p99, RSS e áudio. Não trate
diferenças pequenas ou instáveis como ganho comprovado.

## Benchmark interno, opcional (para investigar gargalos)
```bash
bash build.sh --target optimized-instrumented --jobs 4 --offline
# Se não tem referência instrumentada 0.1.3:
# bash build.sh --target instrumented --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases retro64-instrumented retro64-optimized-instrumented --mode throughput --frames 18000 --warmup 1800 --repeat 3 --timeout 300
```
Aqui ambos os binários têm os mesmos hooks internos da 0.1.3. Não compare
tempos de um binário instrumentado com outro não instrumentado para atribuir
ganhos. Os tempos de estágios são inclusivos. A sobrecarga de medição pode
reduzir a sensibilidade. Envie as duas pastas results/<data-hora> em ZIP, sem
ROM; para falha de compilação envie dist/*_build.log e sources.lock.json.

## Validação nesta entrega
- Aplicação bem-sucedida sobre as preimages reais fornecidas pelo idealizador;
  patch combinado com a instrumentação 0.1.3, sem conflito; reaplicação recusada.
- 13 testes automatizados aprovados. Comparação de sequência de chamadas
  GL em 20.000 atualizações aleatórias de textura por configuração, com e sem
  mipmap, exclusão/rehash e plataforma Emscripten simulada; comparação de
  estados GL Desktop/GLESX, fallback, reset e atributos de vértices.
- Compilação dos objetos reais opengl_CachedFunctions,
  opengl_TextureManipulationObjectFactory, opengl_BufferedDrawer,
  opengl_UnbufferedDrawer e opengl_ContextImpl com flags upstream e cabeçalho
  gl.h auxiliar limitado ao glcorearb.h fornecido no fonte (sem driver OpenGL).
- O ambiente não tem NASM, Docker ou cabeçalhos GL completos; não foi possível
  linkar/rodar o núcleo integral. Os testes simulados não comprovam regressão
  visual inexistente nem ganho de desempenho do emulador.
- Avaliação de desempenho, compatibilidade do hardware antigo e eventual
  promoção ao RetroLinux dependem dos benchmarks reais e de sessões de jogo.
