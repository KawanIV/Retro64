# Retro64 0.5.1

**Idealizador:** Kawan Machado  
**Objetivo:** desenvolver um emulador de Nintendo 64 de alto desempenho, com foco em computadores antigos e de baixo consumo, sem sacrificar intencionalmente a fidelidade da emulação.

O Retro64 é um projeto de otimização do Mupen64Plus-Next, utilizando o GLideN64 como renderizador e a interface Libretro. A versão original utilizada como referência é o commit `8623e490a8773fcb6c10f424cebbdb0ac44e88ea` do Mupen64Plus-Next. O código e os créditos do upstream são preservados.

## Modificações em relação ao emulador original

A lista abaixo reúne as alterações acumuladas até a versão atual, sem divisão por release. As alterações do núcleo correspondem aos patches da compilação padrão; ferramentas auxiliares e variantes opcionais estão identificadas separadamente.

### Recompilador dinâmico VR4300 (CPU)

1. Otimizada a busca de registradores MIPS mapeados nos registradores x86-64 através de comparações vetoriais SSE2, preservando as regras de prioridade e exclusão de registradores reservados.
2. Otimizada a busca de registradores comuns entre instruções, reduzindo o trabalho de análise durante a recompilação.
3. Reduzido o custo de seleção de vítimas nos alocadores de registradores de 32 bits, 64 bits e temporários, enumerando apenas os registradores MIPS efetivamente mapeados com máscaras de bits.
4. Implementado um pool limitado de até 512 nós de mapeamento já liberados pelo recompilador, reduzindo alocações e liberações repetitivas de memória. O pool é liberado no encerramento.
5. Compactada a emissão de instruções MOV de 64 bits com constantes representáveis em 32 bits, mantendo MOVABS quando necessário.
6. Otimizada a codificação de instruções ADD, AND, OR, XOR e CMP com imediato no acumulador EAX, reduzindo o tamanho do código nativo emitido quando aplicável.
7. Otimizada a geração das instruções SLT, SLTI, comparações de 64 bits e comparação com zero mediante SETcc/MOVZX, evitando carregamentos de constantes desnecessários.
8. Corrigida a emissão de prefixos REX em MOV de 64 bits e em cópias realizadas por soma imediata igual a zero.
9. Implementada emissão x86-64 nativa de DMULT, DMULTU, DDIV e DDIVU nos caminhos elegíveis, evitando chamadas a helpers e preservando HI/LO, operandos e registradores do recompilador. Incluídos tratamentos de divisão por zero e overflow extremo.
10. Reduzidas buscas e passagens desnecessárias de materialização de constantes durante a geração de código.
11. Implementada memoização das sequências de constantes por registrador host, reaproveitando a análise já realizada sem atravessar alvos de salto.
12. Corrigidos acessos inválidos ao mapa de constantes e deslocamentos indefinidos nas máscaras de registradores.
13. Eliminadas inserções duplicadas de endereço no hash de blocos recompilados.
14. Corrigida a atualização de entradas dirty já existentes nos dois slots do cache de links do JIT, preservando a invalidação e a verificação do código.

### Memória e acessos à RDRAM

15. Implementado acesso direto (fastmem) para loads elegíveis com endereço constante KSEG0: LB, LBU, LH, LHU, LW, LWU e LD.
16. Adicionadas guardas de alinhamento, intervalo de RDRAM, representabilidade do deslocamento RIP e validade dos destinos aos caminhos fastmem. Preservados o endianness do N64, a extensão de sinal e o fallback para endereços não elegíveis, TLB, MMIO e exceções.
17. Otimizada a tradução de LW/LWU com endereço dinâmico e TLB através do modo de endereçamento SIB do x86-64, combinando escala e leitura sem instrução de deslocamento separada.
18. Otimizado o DMA do SP com cópias contíguas via memcpy nas transferências alinhadas e dentro dos limites de DMEM, IMEM e RDRAM. Preservados os caminhos de wrap, skip, callbacks e eventos de conclusão.

### Processador de sinal RSP e áudio HLE

19. Vetorizada a soma saturada de áudio de ponto fixo com SSE2 e AVX2, com seleção por capacidades da CPU nos caminhos AVX2 e fallback escalar.
20. Vetorizadas operações de mixagem Q15 e multiplicação Q4.4, preservando a saturação, a ordem de processamento, as caudas e o comportamento em sobreposições de memória.
21. Otimizado o interleave de amostras de áudio com SSE2, preservando a disposição de palavras na memória do N64.
22. Otimizadas as operações de limpeza e movimentação de DMEM com memset/memcpy nos intervalos elegíveis, mantendo a implementação original para sobreposições e cruzamentos de limites.
23. Otimizada a reamostragem de áudio HLE com produtos escalares de quatro amostras Q15 via SSE2, preservando fase, pitch, arredondamento, saturação e ordem das operações.
24. Implementado cache limitado de 16 entradas para identificação de microcódigos RSP HLE, com validação por conteúdo e configuração, em vez de confiar somente no endereço.
25. Otimizados os checksums de identificação de microcódigos através de SSE2 e reutilização de somas de prefixos.
26. Preservada a identificação dinâmica das ABIs de áudio e do conteúdo atual da IMEM; evitada a reutilização incorreta de identidades quando tarefas mudam de conteúdo.
27. Adicionada proteção contra listas de comandos de áudio malformadas, processando apenas pares completos de palavras e preservando a ordem de leitura em relação aos callbacks.

### RSP LLE (CXD4)

28. Otimizada a seleção de elementos de registradores vetoriais utilizando shuffles SSE2, reduzindo operações escalares e escritas temporárias na pilha.
29. Vetorizada a expansão das flags VCO, VCC e VCE com SSE2, preservando os bits e a disposição original dos registradores vetoriais.
30. Vetorizada a operação de merge de elementos de 16 bits com SSE2, preservando a aritmética modular e o alias dos operandos.

Essas alterações estão presentes no código CXD4, mas só beneficiam os caminhos que o executam; o perfil de benchmark padrão usa RSP HLE.

### Renderização gráfica (GLideN64 / RDP)

31. Substituídas consultas ao mapa de estados OpenGL conhecidos por armazenamento direto de oito estados frequentes: blend, cull face, depth test, depth clamp, clip distance, dithering, polygon offset e scissor.
32. Corrigido o reset do cache de estados OpenGL para invalidar os registros efetivos, em vez de apenas cópias temporárias.
33. Implementada comparação inline dos estados dos atributos de vértices, chamando a rotina de atualização externa apenas quando necessário.
34. Reduzidas consultas redundantes ao cache de parâmetros de textura, reaproveitando o registro encontrado inicialmente e evitando inserções repetidas. Preservadas as regras de filtros, wrap, anisotropia, mipmapping e binds.
35. Otimizado o cálculo CRC32 com slicing-by-4, mantendo o polinômio, seed e resultados originais, sem alterar as chaves XXH3 ou o CRC de paletas.
36. Implementado cache gráfico limitado de 16 identidades de microcódigo, validado pela comparação do conteúdo do código e dados. Hits reaproveitam metadados de identificação, não o resultado de Display Lists.
37. Otimizada a busca do microcódigo atual e sua promoção na lista de registros, preservando o despacho em uso e atualizando variantes Rej/fast3DPersp quando necessário.
38. Adicionadas verificações de limites ao parser de microcódigo gráfico, ao identificador de versão e à leitura antecipada de comandos.
39. Vetorizadas transferências de textura para TMEM através de SSE2, incluindo inversão de bytes (UnswapCopyWrap) e interleave de palavras (DWordInterleaveWrap), com fallback para wrap, alias, caudas e transferências não elegíveis.
40. Otimizada a cópia do framebuffer de cor quando os strides coincidem, substituindo cópias por linha por uma transferência contígua.
41. Otimizada a sincronização do readback persistente síncrono não-threaded utilizando fences OpenGL, preservando glFinish como fallback e mantendo o caminho assíncrono original.
42. Especializada a conversão do framebuffer de RGBA8888 para RGBA5551 (16 bits), retirando do laço por pixel as consultas invariantes de configuração e selecionando a rotina de dithering uma vez por cópia.
43. Otimizados os caminhos de conversão sem dithering, Bayer, Magic Square e Blue Noise, incluindo a seleção do plano de ruído antes do laço. Preservados thresholds, clipping, alpha, correção específica de Paper Mario, alinhamento e ordem de escrita na RDRAM.

Não foram introduzidos frameskip, redução de resolução, remoção de efeitos, desativação de dithering ou redução intencional da qualidade gráfica para produzir números de desempenho maiores.

### Compilação, infraestrutura e ferramentas

44. Implementado sistema de compilação reproduzível com revisões Git fixadas de Mupen64Plus-Next e ParaLLEl-N64, mantendo o segundo como referência alternativa.
45. Implementado sistema de patches de código-fonte ancorados por SHA-256, com validação dos arquivos originais e dos pontos únicos de alteração antes de aplicar os patches em uma árvore temporária. O checkout upstream permanece intacto.
46. Criados scripts de compilação para Linux x86-64 nativo e ambientes Docker em Linux/Windows (PowerShell), com suporte a compilação offline após a preparação das dependências e fontes.
47. Corrigido o tratamento de gitlinks opcionais sem URL do ParaLLEl-RSP desativado, preservando a verificação dos submódulos obrigatórios.
48. Adicionados alvos de compilação separados para os núcleos originais, o Retro64, as variantes instrumentadas e os grupos de otimização isoláveis.
49. Adicionado suporte opcional à otimização de link (LTO/LTCG) pela toolchain, mantendo-a fora da comparação padrão.
50. Implementado fluxo opcional GCC Profile-Guided Optimization (PGO), separando geração, treinamento com ROMs locais e uso do perfil. O binário padrão não é sobrescrito.
51. Desenvolvido utilitário em Rust para identificar capacidades do hardware e analisar resultados de medição, com recomendações consultivas de configuração; não altera automaticamente o emulador nem substitui código do JIT.
52. Adicionada integração contínua (GitHub Actions), com testes automatizados, compilação das ferramentas e fluxo opcional de compilação dos núcleos.
53. Criada documentação técnica, matriz de compatibilidade, histórico de modificações e documentação de licenças e atribuição ao upstream.

### Profiling, benchmark e validação

54. Desenvolvido proxy Libretro em C para medir chamadas reais de emulação, sem modificar a lógica dos núcleos.
55. Implementado benchmark comparativo com perfis equivalentes, aquecimento, número definido de chamadas, repetições e ordem balanceada ou aleatória com seed.
56. Implementado encerramento automático do RetroArch após o número exato de chamadas, com timeout, verificação de conclusão e registro de execuções inválidas.
57. Adicionadas métricas de throughput, duração das chamadas, média, percentis de latência, CPU, uso amostrado de memória, callbacks de vídeo e aceitação de áudio pelo frontend, além de registro das características do hardware.
58. Criada instrumentação interna opcional do JIT, RSP de áudio e gráficos, Display Lists, RDP, VI, atualização de texturas, CRC e readback do framebuffer.
59. Adicionadas métricas de acertos e falhas de cache de textura, consultas amostradas ao hash do JIT e recompilações observadas por endereço.
60. Separadas as medições instrumentadas das medições de desempenho normal, evitando atribuir o overhead do diagnóstico às otimizações.
61. Implementado validador diferencial da RAM emulada por hashes em checkpoints de chamadas fixos, com comparação à referência e ao longo de repetições.
62. Adicionada comparação opcional de imagens PNG correspondentes para validação visual; a ausência de capturas não é interpretada como aprovação visual.
63. Implementada qualificação prévia do benchmark pela identidade exata da ROM, binários, proxy, revisão, flags de build, perfil e patches. A divergência de estado impede o teste de desempenho qualificado.
64. Adicionado controle A/A com dois rótulos para o mesmo binário, estimando a variabilidade das medições antes de interpretar diferenças A/B.
65. Implementada análise de diferenças pareadas, intervalos de confiança bootstrap e limiar empírico de ruído nas comparações de recuperação.
66. Implementadas ablações dos grupos de otimização e diagnóstico isolado do cache de estados OpenGL para investigar regressões e atribuir efeitos a alterações específicas.
67. Adicionados testes automatizados Python/C/C++ para equivalência, aritmética nativa, memória, caches, SIMD, flags, emissão de código e comportamento do frontend. A rotina RGBA16 foi testada em 3.840 combinações, incluindo regiões de proteção.
68. Automatizada a recuperação da pilha de otimizações da base histórica de referência e das ferramentas diferenciais, preservando variantes históricas.
69. Automatizado o fluxo de compilação, teste isolado RGBA16, comparação de RAM, benchmark pareado e compactação dos logs, interrompendo o fluxo caso uma validação falhe.

### Otimizações implementadas, mas opcionais

70. Desenvolvida multiplicação de matrizes 4x4 com SSE2, com fallback em caso de alias e autoverificação numérica.
71. Desenvolvida transformação SIMD de vértices XYZW, clipping vetorial por máscara e eliminação de cópias e transformações de posição desnecessárias nos caminhos de iluminação elegíveis.
72. Desenvolvido cache frontal de 64 entradas para combiners de shaders, com validação da chave completa, invalidação e fallback ao mapa original.

Os itens 70 a 72 são variantes históricas isoladas (`geometry`, `shader` e `reference-015`), mantidas para testes; não estão habilitados no núcleo 0.5.1 padrão. LTO, PGO e instrumentação também possuem alvos próprios. O SSA global experimental das versões posteriores à base recuperada não integra a pilha padrão.

## Resultados e validação atual

Teste em Super Mario 64 (USA), com input neutro, no computador de desenvolvimento:

| Indicador | Resultado |
|---|---:|
| Equivalência isolada da conversão RGBA16 | 3.840/3.840 |
| Checkpoints de RAM da candidata iguais à referência Next | 120/120 |
| Comparações de throughput favoráveis à candidata | 10/12 |
| Aumento da velocidade média frente à base 0.5.0 | +2,33% |
| Mediana dos deltas pareados frente à base 0.5.0 | +3,75% |

Os resultados acima comparam especificamente a otimização RGBA16 com a base Retro64 0.5.0, e **não** representam o ganho acumulado frente ao Mupen64Plus-Next original. As duas rodadas lentas foram mantidas. O ganho médio ainda precisa de confirmação, e a validação visual, de áudio em gameplay, multijogo e em computadores antigos permanece pendente. Throughput mede chamadas `retro_run` por segundo, não imagens distintas renderizadas.

Os manifestos em [optimization/](optimization/), o histórico em [CHANGELOG.md](CHANGELOG.md) e a evidência em [benchmarks/fbconv-051-validation.json](benchmarks/fbconv-051-validation.json) registram a implementação e os testes. O projeto é experimental: não possui ainda um alocador global x86-64 completo, SSA global de produção, fastmem irrestrito ou um novo JIT próprio de RSP.

## Compilar e jogar

No Linux, com as dependências nativas instaladas:

```bash
bash build.sh --native --jobs 4
retroarch -L dist/retro64_fbconv_libretro.so "$HOME/Projetos/Super Mario 64 (USA).z64"
```

A compilação padrão (`comparison-051`) gera o Mupen64Plus-Next original, a base Retro64 0.5.0 e a candidata Retro64 0.5.1. Para compilar somente a candidata, caso as fontes upstream já estejam disponíveis:

```bash
bash build.sh --native --target candidate-fbconv --jobs 4 --offline
```

Omita `--offline` se for necessário baixar as fontes fixadas em `sources.lock.json`. Para Docker, omita `--native`.

| Binário | Finalidade |
|---|---|
| `dist/retro64_fbconv_libretro.so` | Retro64 0.5.1 — núcleo candidato para jogar |
| `dist/retro64_libretro.so` | Retro64 0.5.0 — referência histórica |
| `dist/retro64_profiler_libretro.so` | Proxy de benchmark e validação; não é o núcleo de jogo |

Dependências Ubuntu: git, build-essential, pkg-config, python3, nasm, yasm, binutils, libgl1-mesa-dev, libegl1-mesa-dev, libgles-dev, libx11-dev, libxext-dev, libpng-dev, zlib1g-dev, libzstd-dev, libfreetype6-dev, libxxhash-dev, libvulkan-dev, libsdl2-dev e retroarch.

## Executar os testes de desempenho

```bash
python3 scripts/profile_fbconv.py "$HOME/Projetos/Super Mario 64 (USA).z64" --jobs 4
```

Caso os núcleos já estejam compilados, acrescente `--skip-build`. O script valida as equivalências, verifica a RAM e executa os 12 pares de benchmarking somente após aprovação das etapas anteriores, gerando um ZIP em `results/`.

Para executar a suíte automatizada:

```bash
python3 -m unittest discover -s tests -v
```

## Documentação e licença

- [CHANGELOG.md](CHANGELOG.md): histórico de alterações por versão.
- [docs/](docs/): detalhes técnicos, arquitetura e validação.
- [README-FBCONV-051.md](README-FBCONV-051.md): documentação da conversão gráfica.
- [COPYING](COPYING) e [LICENSE-NOTICE.md](LICENSE-NOTICE.md): licenciamento e atribuições.

O projeto não distribui ROMs de jogos. Use suas próprias ROMs obtidas de forma autorizada.
