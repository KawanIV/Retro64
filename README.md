# Retro64 0.1.1 — Fundação experimental

**Idealizador:** Kawan Machado  
**Objetivo:** núcleo Libretro especializado em computadores antigos, desenvolvido
em paralelo ao RetroLinux.

## Estado real desta entrega

- A infraestrutura e o perfilador C foram implementados e testados contra um
  núcleo sintético de teste. Nenhuma ROM é necessária para esses testes.
- O Mupen64Plus-Next é o candidato principal. O ParaLLEl-N64 é a referência
  alternativa para drivers e GPUs legados.
- GitHub não estava acessível pela interface de compilação durante a preparação.
  Não foi possível baixar, compilar ou executar os dois emuladores reais aqui.
- O ZIP contém a infraestrutura original, não os fontes upstream, não inclui ROMs
  nem um núcleo N64 funcional pré-compilado.
- A primeira compilação local gera `retro64_libretro.so` como cópia byte a byte
  do Mupen64Plus-Next. Isso é proposital: ainda não existe uma melhoria no
  emulador em si. O nome interno continua Mupen64Plus-Next.
- O perfilador de diagnóstico não é o emulador. Não o selecione diretamente
  para jogar nem o instale como núcleo padrão do RetroLinux.

## 1. Compilar no Windows com Docker Desktop

Extraia o ZIP. Abra PowerShell na pasta `Retro64`. Docker Desktop deve estar
usando contêineres Linux e o computador precisa estar conectado à internet
na primeira compilação.

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Por padrão são usados dois jobs para evitar excesso de memória. Para ajustar:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Jobs 4
```

Em Linux:
```bash
bash build.sh
```

Linux com compilador, Python 3.11+, git, NASM e dependências de desenvolvimento
já instaladas (consulte docker/Dockerfile):
```bash
bash build.sh --native --jobs 2
```

A primeira compilação cria `sources.lock.json` com hashes Git dos commits e
submódulos. Guarde esse arquivo em controle de versão. O script não atualiza a
base automaticamente. Não desabilita verificação TLS. Após a compilação completa,
a imagem e fontes locais permitem recompilar offline:
```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Offline
```
```bash
bash build.sh --offline
```

O lock torna as revisões repetíveis; a imagem Debian bookworm e os pacotes APT
ainda não estão fixados por digest/snapshot. Não há garantia de builds
bit-a-bit reproduzíveis entre ambientes diferentes. Guarde também os logs e manifesto.

### Saídas esperadas em dist/ (depois de uma compilação bem-sucedida)

| Arquivo | Função |
|---|---|
| mupen64plus_next_libretro.so | baseline principal |
| parallel_n64_libretro.so | baseline alternativo |
| retro64_libretro.so | candidato inicial, idêntico à baseline Next |
| retro64_profiler_libretro.so | proxy Libretro para medições |
| build-manifest.json | hashes SHA-256, commits, compilador e opções |
| next_build.log / parallel_build.log | logs completos |

A compilação inicial é x86-64/Linux, sem os renderizadores Vulkan ParaLLEl-RDP.
Os flags do upstream são preservados: o perfilador usa SSE2 de base, mas a
compatibilidade SSE2 dos emuladores/JIT precisa ser auditada no código e testada
em CPU antiga. Não há suporte Windows nativo nesta fase; Windows é host do Docker.
O host Linux de destino precisa ser compatível com as bibliotecas do Debian
bookworm; use compilação nativa se houver incompatibilidade de GLIBC.

## 2. Executar o benchmark no hardware real

Copie a pasta inteira, incluindo dist/, para o computador RetroLinux/Linux
com RetroArch e Python 3.11+. Execute em uma sessão gráfica, sem outros jogos,
com alimentação/temperatura estáveis. Não desative os drivers de áudio/vídeo.
Feche outras instâncias do RetroArch. Use ROMs legalmente obtidas, em formato
.z64, .n64 ou .v64. O script utiliza uma cópia temporária e não distribui ROMs.

```bash
python3 scripts/benchmark.py "/caminho/para/jogo.z64"
```

O padrão executa três rodadas em ordem rotativa:
1. Mupen64Plus-Next + GLideN64.
2. ParaLLEl-N64 + Glide64.
3. ParaLLEl-N64 + Rice.

São solicitadas resolução de 320x240, HLE RSP e recompilação dinâmica; opções
podem variar conforme a revisão e o driver. Não há alteração forçada das regras
de VI ou FPS dos jogos. Os perfis são referências, não prometem fidelidade igual.
Confirme os renderizadores efetivos e a correção visual pelos logs e pelo jogo.

Para teste rápido:
```bash
python3 scripts/benchmark.py "/caminho/jogo.z64" --frames 600 --warmup 100 --repeat 1
```

Para teste de capacidade com sincronização de VSync/áudio desabilitada:
```bash
python3 scripts/benchmark.py "/caminho/jogo.z64" --mode throughput
```
Esse modo solicita menor limitação externa, mas frontend, compositor e driver
podem continuar limitando a velocidade. Não use como configuração normal de jogo.

Para testar somente Next contra Retro64 (iguais nesta versão):
```bash
python3 scripts/benchmark.py "/caminho/jogo.z64" --cases next retro64
```

Se o driver de vídeo padrão "gl" não funcionar, tente `--video-driver glcore`
(se suportado pelo hardware), registrando qual driver foi usado. Pode indicar
um executável RetroArch específico por `--retroarch /caminho/retroarch`.
O RetroArch deve oferecer a opção CLI `--max-frames`. Uma diferença de contagem
é reportada como falha/incompatibilidade de medição, não resultado de desempenho.

### O que me enviar após testar

A pasta `results/<data-hora>/` contém:
- metadata.json: CPU, flags, RAM, GPU/driver quando ferramentas estão instaladas,
  versão RetroArch, hash da ROM e do profiler.
- summary.csv: resultados individuais de cada repetição.
- results.json: mesmos resultados estruturados.
- trace.csv, requested-core-options.opt, requested-retroarch.cfg, retroarch.log
  e result.json por execução.

Compacte somente a pasta de resultados e, se houve falha na compilação, envie
dist/*_build.log e sources.lock.json. Não é necessário mandar seus jogos.
Os logs podem conter nomes de arquivos e caminhos locais; revise antes de compartilhar.

## 3. Validar a infraestrutura sem ROM

```bash
python3 -m unittest discover -s tests -v
bash build.sh --native --target profiler
```

Os testes criam um núcleo e frontend fictícios exclusivamente para testar o ABI,
callbacks, serialização, coleta de métricas e falhas de dados. Seus tempos
artificiais **não são benchmarks de Nintendo 64**.

## 4. Próximo trabalho

Após compilar e coletar as medições no hardware alvo, validar o perfilador com
emuladores reais, aprender quais renderizadores são mais eficazes por jogo,
instrumentar JIT/RSP/RDP dentro do código-fonte e iniciar otimizações mensuráveis.
Não substituir nenhum núcleo existente do RetroLinux sem validação.

Veja docs/ARQUITETURA.md e docs/BENCHMARK.md.
