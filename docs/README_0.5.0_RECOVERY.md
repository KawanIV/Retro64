# Retro64 0.5.0 — Recovery R1

**Idealizador:** Kawan Machado  
**Objetivo:** emulação Nintendo 64 eficiente em PCs antigos, Linux x86-64, Libretro.

## O que esta entrega faz
Recupera exatamente a combinação de código e flags da 0.5.0 avaliada em 31/12/2026, sem portar otimizações posteriores. Os 18 grupos e a camada gráfica inicial foram conferidos por SHA-256 contra o manifesto histórico em benchmarks/historical-050-manifest.json. A versão do binário continua 0.5.0; Recovery R1 identifica a infraestrutura, não uma nova alegação de velocidade.

O validador diferencial RAM, auditor SSA (apenas versões compatíveis), proxy Libretro e ferramentas de medição continuam disponíveis. As versões 0.6.0, 0.7.2 e 0.8.0 não foram apagadas. A 0.8 é explicitamente experimental. Nenhum ajuste de resolução, framebuffer, RSP, áudio ou qualidade para aumentar o número de chamadas.

## Primeiro teste — comando único
Extraia em uma **pasta nova**, não sobre a 0.8.0. Em Ubuntu com RetroArch e dependências de compilação existentes:

```bash
cd Retro64
python3 scripts/recover.py "$HOME/Projetos/Super Mario 64 (USA).z64" --jobs 4
```

O script compila Next, 0.5.0, 0.6.0 e 0.7.2; verifica RAM durante 18.000 chamadas com 60 checkpoints, duas repetições; mede A/A (20 pares) e só depois mede A/B (20 rodadas com 4 casos). As duas fases de velocidade são sem auditoria e com input neutro. A primeira divergência ou falha na validação impede avançar. Não use o computador durante os testes, não mude o driver/perfil nem conecte outro monitor. Pode demorar dezenas de minutos. O ZIP em results/recovery-*.zip contém os resultados, não a ROM ou saves. Envie esse único ZIP para análise.

Caso a fonte Next já esteja presente na pasta upstream/next no commit indicado, use --offline. Se os quatro cores já estiverem compilados nesta mesma pasta, use --skip-build (os hashes ainda serão verificados).

Dependências Ubuntu: git, build-essential, pkg-config, python3, nasm, yasm, binutils, libgl1-mesa-dev, libegl1-mesa-dev, libgles-dev, libx11-dev, libxext-dev, libpng-dev, zlib1g-dev, libzstd-dev, libfreetype6-dev, libxxhash-dev, libvulkan-dev, libsdl2-dev, retroarch. Docker alternativamente: bash build.sh --target recovery --jobs 4, seguido do script --skip-build no host Linux com RetroArch.

## Compilar somente a versão recuperada
```bash
bash build.sh --native --target comparison --jobs 4
retroarch -L dist/retro64_libretro.so "$HOME/Projetos/Super Mario 64 (USA).z64"
```
A compilação padrão agora é 0.5.0. O core real é dist/retro64_libretro.so; não use o proxy diretamente para jogar.

## Sequência depois do primeiro benchmark
Não executar as ablações antes de vermos o primeiro resultado. Os seguintes alvos são ferramentas preparadas, não novas otimizações:
- reference-060: pilha 0.6.0 com flags históricas.
- reference-072 / reference-072-eager: 0.7.2.
- experimental-080 / ssa-eager: 0.8.0 experimental.
- diagnostics: referência instrumentada e 0.5.0 instrumentada, separado do teste de velocidade.
- recovery-ablation: seis builds 0.5 retirando UMA das alterações native050, dynmem050, const050, cache050, rsp050, readback050. Os seis conjuntos aplicaram sem conflito ao snapshot upstream. Não certifica execução nem ganho.

Cada comparação pode ser feita com as mesmas flags de 0.5 e uma alteração omitida, por exemplo:
```bash
bash build.sh --native --target without-native050 --jobs 4
python3 scripts/benchmark.py "$HOME/Projetos/Super Mario 64 (USA).z64" --cases next-internal-reference retro64-optimized retro64-without-native050 --validate-state --neutral-input --frames 18000 --warmup 1800 --state-interval 300 --repeat 2 --out results/ablation-native-validation
python3 scripts/benchmark.py "$HOME/Projetos/Super Mario 64 (USA).z64" --cases retro64-optimized retro64-without-native050 --validation-results results/ablation-native-validation --neutral-input --frames 18000 --warmup 1800 --repeat 20 --order-seed 5060 --out results/ablation-native-speed
```
A diferença da pilha completa versus a pilha sem o grupo é o efeito marginal naquele contexto, não o efeito isolado universal.

## Interpretação
O relatório usa mediana de diferenças pareadas, IC95% bootstrap e percentil 95 do delta absoluto A/A como limiar empírico de ruído. Ganho complexo: mediana >=2%, acima do ruído e IC inferior >0. Reporta p99 do tempo da chamada. Throughput retro_run/s não é FPS de imagens distintas. Testes são boot/attract sem input, uma ROM/máquina. O validador compara RAM, não compatibilidade integral. Validação visual, gameplay, áudio e PCs antigos ainda precisam ser qualificados. Nenhuma nova promoção automática.

Histórico completo pré-recuperação: docs/README_0.8.0_HISTORICO.md e CHANGELOG.md. Documentação antiga é histórica; não usar comandos que assumem a 0.8 como padrão.
