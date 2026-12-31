# Retro64 0.8.0 — SSA multibloco e alocação global experimental

**Idealizador:** Kawan Machado  
**Objetivo:** núcleo Libretro especializado em computadores antigos, desenvolvido
em paralelo ao RetroLinux.

## Atualização 0.8.0

Implementa caminhos nativos SSA multibloco de queda sequencial com entradas
alternativas preservadas, alocação GPR guiada por versões SSA e intervalos
globais, coalescência de operandos e saídas, especialização de invariantes
de laço, reutilização guardada de LW e movimentos MOV.S/MOV.D com SSE2.
Mantém o auditor diferencial da 0.7.2, estendido a essas novas operações.
O backend ainda não emite SSA arbitrário sobre desvios/backedges, nem
aloca FPRs residentes por todos os blocos. Consulte
[escopo, testes e comandos](docs/OTIMIZACAO_0.8.0.md).
O candidato exige validação em ROM antes de uso como versão estável.

## Histórico 0.7.2

O eager volta a selecionar regiões inteiras a partir de seis instruções,
sem desativar as otimizações do SSA. Corrigida a restauração de constantes
pré-materializadas na passagem do backend SSA para o dynarec legado.
Um auditor diferencial opcional compara o código nativo com uma implementação
escalar independente e registra divergências por região, sem corrigi-las
silenciosamente. Consulte [diagnóstico, comandos e escopo](docs/OTIMIZACAO_0.7.2.md).
Validação posterior do usuário: tela preta desapareceu; 407.087 verificações
de região sem divergência, e 72 checkpoints de RAM iguais em duas variantes
e duas repetições. Escopo: Super Mario 64, não compatibilidade integral.

## Histórico 0.7.1

A versão 0.7.1 contém a regressão do modo eager observada em Super Mario 64:
a política de seleção volta a ser a mesma que passou nos checkpoints de RAM
do modo normal 0.7.0. O alvo eager continua disponível como alias de
compatibilidade do dynarec; não há mais mínimo incondicional de seis
instruções. Consulte [hotfix, validação e comandos](docs/HOTFIX_0.7.1.md).
Validação em ROM continua necessária.

## Histórico 0.7.0

A versão 0.7.0 adiciona análise global CFG, dominadores, Phi, laços naturais,
especialização SSA e de endereços de leitura com guard/fallback. A janela SSA
aumentou de 24 para 32 instruções e aceita shifts variáveis; no modo normal
regiões elegíveis já são usadas na primeira compilação. O planejador XMM/FPR
ainda não emite código COP1. O backend nativo continua regional, com linker
legado. Consulte [escopo, limitações e validação](docs/OTIMIZACAO_0.7.0.md).

```bash
bash build.sh --target optimized --jobs 4 --offline
bash build.sh --target ssa-eager --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases next-internal-reference retro64-optimized retro64-ssa-eager
```

## Histórico 0.6.0

Versão cumulativa sobre 0.5.0: alocador linear scan global no novo backend SSA,
com 14 GPRs x86-64 disponíveis, representações de 32 e 64 bits, propagação de
constantes, CSE, DCE, fusão e spills em pilha. A emissão SSA é usada em regiões
lineares certificadas do VR4300; demais instruções e fluxos usam o dynarec
existente. O candidato pode promover blocos observados repetidamente pelo
dispatcher; há também RSP ParaLLEl com recompilação em dois níveis e chave exata
por IMEM, redução de spills no backend legado, cache de blocos adaptativo e
pipeline de readback com fences por slot. HLE permanece o perfil padrão.
As mudanças não reduzem resolução, precisão gráfica ou FPS lógico.

Extraia o ZIP em ~/Projetos mesclando com a pasta Retro64 existente.
Preserve upstream/, dist/, results/ e .git. Com a imagem Docker e fontes
já instalados, execute:

```bash
cd ~/Projetos/Retro64
bash build.sh --target comparison --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64"
```

Somente Next e Retro64 atual são compilados e comparados por padrão.
Se o Next de referência já estiver compilado com o mesmo ambiente,
`bash build.sh --target optimized --jobs 4 --offline` recompila só o candidato e o proxy.
São cinco rodadas alternadas, com 18.000 chamadas retro_run por execução,
1.800 de aquecimento e perfil idêntico em throughput. O proxy grava o marcador de conclusão e solicita
encerramento na chamada exata; se o frontend ficar no menu, o runner o encerra.
Contagens divergentes continuam inválidas.
Se a imagem ou fontes não existirem, retire --offline.
Pasta de logs: results/<data-hora>/ (compacte somente a última).

Alvos adicionais, nunca obrigatórios para atualização:
- `isolation`: 0.5.0 (com correção de assinatura GL), oito grupos 0.6.0 e candidato.
- `reference-060-eager`: recompila a variante eager 0.6.0.
- `ssa-eager`: ativa as regiões SSA já na compilação inicial, para validar cobertura.
- `safe-cpu`: mesmas otimizações restantes, sem promoção SSA/CPU.
- `adaptive-cpu`: mesmo backend adaptativo do candidato principal, nome separado.
- `rsp-comparison`: referência ParaLLEl-RSP e candidato com JIT RSP em dois níveis.
- `legacy-isolation`: 0.1.4, geometria, shaders e 0.1.5 completo.
- `diagnostics`: Next e Retro64 atual com instrumentação interna.
- `optimized-lto`: candidato atual com LTO experimental.
- `parallel`: ParaLLEl-N64, apenas se quiser comparação adicional.
- PGO experimental (nativo, GCC): veja [procedimento](docs/PGO_0.3.0.md).
- Rust opcional: `bash scripts/build-rust.sh`, seguido de
  `dist/retro64-calibrate results/<data-hora>/calibration.tsv`.

Veja [as alterações e validação](docs/OTIMIZACAO_0.6.0.md) e
[o mapa da arquitetura N64](docs/ARQUITETURA_OTIMIZACOES_N64.md).
O histórico agregado de 135 execuções (134 válidas) está em benchmarks/history.csv.
Não há ROMs, binários ou árvores upstream completas no ZIP.


### Validar o novo compilador explicitamente

```bash
bash build.sh --target ssa-eager --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases retro64-optimized retro64-ssa-eager
```

O log `Retro64 SSA:` informa hot_recompiles, regions, instructions, spills e
hostmask. Máscara 0x7fef indica uso de todos os 14 registradores alocáveis.
O modo adaptativo pode não selecionar regiões em todos os jogos. O modo eager
aumenta as oportunidades, não garante ganho: há custo de sincronizar os GPRs com
o backend legado.

```bash
bash build.sh --target rsp-comparison --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases next-rsp-reference retro64-rsp
python3 scripts/test-rsp-jit.py --offline
```

O último comando testa código RSP realmente gerado a partir de IMEM sintética.
Nenhuma ROM é necessária nesse teste. A comparação LLE usa o mesmo perfil
ParaLLEl-RSP nos dois núcleos. Comparações HLE e LLE não são equivalentes.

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

Esta versão inclui `sources.lock.json` com as revisões exatas validadas.
Guarde esse arquivo em controle de versão. O script não atualiza a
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

### Saídas esperadas em dist/ (conforme o alvo compilado com sucesso)

| Arquivo | Função |
|---|---|
| mupen64plus_next_libretro.so | baseline principal |
| parallel_n64_libretro.so | baseline alternativo |
| retro64_libretro.so | candidato 0.7.1 (sem instrumentação interna) |
| retro64_014_libretro.so | referência 0.1.4 recompilada |
| retro64_geometry_libretro.so | 0.1.4 + somente geometria (legacy-isolation) |
| retro64_shader_libretro.so | 0.1.4 + somente shaders (legacy-isolation) |
| retro64_profiler_libretro.so | proxy Libretro para medições |
| retro64_instrumented_libretro.so | referência diagnóstica sem otimizações |
| retro64_014_instrumented_libretro.so | referência 0.1.4 instrumentada |
| retro64_optimized_instrumented_libretro.so | candidato 0.6.0 instrumentado |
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

O padrão executa cinco rodadas em ordem rotativa:
1. Mupen64Plus-Next + GLideN64.
2. Retro64 0.6.0 + GLideN64.

ParaLLEl-N64 permanece disponível como referência opcional, com os alvos e casos explícitos.

São solicitadas resolução de 320x240, HLE RSP e recompilação dinâmica; opções
podem variar conforme a revisão e o driver. Não há alteração forçada das regras
de VI ou FPS dos jogos. Os perfis são referências, não prometem fidelidade igual.
Confirme os renderizadores efetivos e a correção visual pelos logs e pelo jogo.

Para teste rápido:
```bash
python3 scripts/benchmark.py "/caminho/jogo.z64" --frames 600 --warmup 100 --repeat 1
```

Para teste de capacidade (modo padrão), com sincronização de VSync/áudio desabilitada:
```bash
python3 scripts/benchmark.py "/caminho/jogo.z64" --mode throughput
```
Esse modo solicita menor limitação externa, mas frontend, compositor e driver
podem continuar limitando a velocidade. Não use como configuração normal de jogo. Para verificar tempo real, use `--mode realtime --frames 3600 --warmup 300 --repeat 2`.

Para testar somente Next contra Retro64 com opções gráficas idênticas:
```bash
python3 scripts/benchmark.py "/caminho/jogo.z64" --cases next-internal-reference retro64-optimized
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
- calibration.tsv: entrada para análise Rust opcional.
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

Após compilar, comparar o candidato com a referência sem instrumentação e
validar gráficos, áudio, saves e estabilidade no hardware alvo. Só incorporar
as mudanças ao RetroLinux se a comparação mostrar benefícios sem regressões.
Não substituir nenhum núcleo existente do RetroLinux sem validação.

Veja docs/ARQUITETURA.md e docs/BENCHMARK.md.
