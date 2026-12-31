# Retro64 0.1.5 — Geometria SIMD e seleção de shaders

Projeto de Kawan Machado. Base upstream Mupen64Plus-Next
8623e490a8773fcb6c10f424cebbdb0ac44e88ea, GLideN64, Linux x86-64/Libretro.
Mantém o RetroLinux independente, sem substituir seus núcleos.

## Evidência anterior

0.1.4, Super Mario 64 no Ubuntu Intel Core 7 240H:
mediana 970,81 -> 1.022,97 ciclos/s (+5,37%);
média 976,10 -> 988,89 (+1,31%); 4/5 rodadas favoráveis;
CPU 15,20 -> 14,85 s; P95 de ciclo piorou 7,32%.
A 0.1.4 permanece experimental, não há garantia de melhoria em hardware antigo.

## Grupo geometria (optimization/geometry.json)

- 3DMath.cpp: matriz 4x4 SSE2 calcula quatro componentes de cada vez e
  reutiliza linhas da matriz. Suporta ponteiros alinhados a float, sem exigir
  alinhamento de 16 bytes. Se a saída sobrepuser algum dos operandos, conserva
  o comportamento escalar original, inclusive a ordem de escrita.
  No GCC x86-64, o primeiro uso faz uma autoverificação de 64 matrizes
  determinísticas por igualdade binária contra a versão escalar. Se falhar,
  usa sempre o escalar. Outros compiladores/arquiteturas usam escalar.
- gSP.cpp: transformação XYZW em paralelo com SSE2 e pré-carregamento
  das quatro linhas; escreve somente os quatro campos de posição e conserva
  atributos, normals, cor e UV. O caminho escalar e NEON é mantido.
- Clipping: quatro comparações XY em SIMD e movemask com a disposição de bits
  original; a comparação W < 0,01 e as regras de clipping são preservadas.
- Só guarda a posição original quando a iluminação a consome (incluindo
  Zelda MM, F3DEX3; o caminho Conker usa as próprias rotinas).
- F3DEX3 transforma a posição no espaço de iluminação apenas quando encontra
  a primeira luz pontual; preserva a ordem de todas as contribuições.

Nenhum uso de AVX, FMA, aproximação de recíproco, frameskip ou redução de
resolução foi adicionado. O upstream já usa -ffast-math em Linux. O teste
numérico verifica o compilador disponível; a autoverificação de matriz não
é prova para todas as combinações, e o arredondamento de vértices pode variar
em outros compiladores ou quando a função é integrada (inlined) sob fast-math.
É necessário validar visualmente, especialmente iluminação e clipping.
Não há promessa de igualdade bit-a-bit entre builds, nem de suporte SSE2
do núcleo inteiro antes de auditar o upstream.

## Grupo shaders (optimization/shader.json)

- CombinerInfo mantém 64 entradas diretas, aproximadamente 1 KiB em x86-64.
  Índice hashado, conferência da chave completa (64 bits), fallback para o
  mapa ordenado original em colisão ou ausência.
- Mapa continua proprietário lógico dos programas e fonte de serialização.
  Cache armazena só ponteiros não proprietários; invalida antes de init/destroy.
  Se a compilação canonicalizar chave, armazena somente a chave inserida real.
- Operadores de comparação de CombinerKey passam a ser inline.
  Mantém atualização de uniforms, compilação, efeitos, seleção por flags,
  shaders especiais e cache em disco. Nenhum shader foi simplificado.

## Build e comparação principal

Extraia o ZIP em ~/Projetos (contém pasta Retro64) mantendo .git, upstream/,
dist/ e results/. No Linux:

```bash
cd ~/Projetos/Retro64
bash build.sh --target comparison --jobs 4 --offline
```

Retire --offline se a imagem Docker ou os checkouts locais não existirem.
O alvo comparison compila Next, 0.1.4 e 0.1.5. Compile só o candidato com
--target optimized se quiser testar rapidamente. As fontes upstream serão
validadas por SHA-256 e exportadas por git archive em árvores temporárias.
Os hashes de todos os patches e o compilador ficam no manifesto.

```bash
retroarch -L "$PWD/dist/retro64_libretro.so" "$HOME/Projetos/Super Mario 64 (USA).z64"
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases next-internal-reference retro64-014 retro64-optimized --mode throughput --frames 18000 --warmup 1800 --repeat 5 --timeout 300
```

Há 15 execuções em ordem rotativa, mesma ROM, perfil e frontend. São ciclos
retro_run/s, não FPS do jogo. Compare mediana, média, rodada a rodada, P95/P99,
CPU, memória, áudio, e verifique visualmente em gameplay. Se possível use
também Zelda, GoldenEye, Perfect Dark e F-Zero X com ROMs próprias. Não envie
ROMs; compacte results/<data-hora>.

## Comparação isolada (recomendável se houver regressão)

```bash
bash build.sh --target isolation --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases retro64-014 retro64-geometry retro64-shader retro64-optimized --mode throughput --frames 18000 --warmup 1800 --repeat 5 --timeout 300
```

- retro64-014: só as mudanças 0.1.4
- retro64-geometry: 0.1.4 + geometria
- retro64-shader: 0.1.4 + shaders
- retro64-optimized: 0.1.4 + ambos os grupos
Cada grupo pode ser compilado separadamente com --target geometry ou shader.
O manifesto confere combinação exata de patches e hashes; aliases antigos,
binários idênticos numa comparação e compiladores registrados diferentes são recusados.

## Diagnóstico interno (opcional)

```bash
bash build.sh --target diagnostics --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases retro64-014-instrumented retro64-optimized-instrumented --mode throughput --frames 18000 --warmup 1800 --repeat 3 --timeout 300
```

As duas variantes instrumentadas usam os mesmos hooks 0.1.3 (tempos inclusivos).
Não compare binário instrumentado contra não instrumentado para declarar ganhos.
O release não adiciona instrumentação por vértice ou por shader ao hot path.

## Validação local

- Aplicação das preimages originais 0.1.4, geometria, shaders e instrumentação
  sem conflitos; recompilação de gSP.cpp, 3DMath.cpp, Combiner.cpp,
  CombinerKey.cpp, GraphicsDrawer.cpp, CachedFunctions e TextureManipulation
  com flags reais do upstream, GCC 14, cabeçalho GL auxiliar.
- 19 testes automatizados aprovados. Testes C++: 30 mil matrizes e casos de alias (por configuração); 20 mil
  vetores/grupos de vértices com preservação dos atributos, limites de clipping,
  comparação binária em builds estrito e fast-math no ambiente local e fallback
  sem SSE2; simulação de 10 mil sequências de iluminação e de 100 mil seleções de shaders (colisões, canonicalização,
  reinicialização, ponteiros e estados); testes anteriores de OpenGL e Libretro.
- Microbenchmark sintético opcional (requer g++ local):
  python3 scripts/micro_matrix.py
  Mede somente a função de multiplicação 4x4 incluindo checksum, não emulação.
  Em quatro rodadas alternadas locais, medianas 21,71 ns -> 13,12 ns (-39,55%).
  Não extrapolar esse ganho para FPS ou para o núcleo.
- O ambiente não possui Docker, NASM e cabeçalhos GL completos. O núcleo
  integral não foi linkado nem executado por mim. Nenhuma ROM foi usada
  aqui; confirmação de melhoria e ausência de regressões exige os testes do
  usuário, inclusive em PCs antigos.
