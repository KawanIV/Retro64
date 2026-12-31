# Retro64 0.8.0 — SSA global experimental

## Base confirmada

Na 0.7.2, o usuário confirmou que a tela preta desapareceu. A auditoria do
Super Mario 64 registrou 407.087 verificações sem divergência; validação
sem instrumentação passou em 72/72 checkpoints. Medianas das cinco rodadas
de velocidade: Next 1053,23; normal 1055,54; eager 1052,67 chamadas/s.
As três variantes foram equivalentes na prática. Os 3.300 FPS com tela
preta da versão anterior eram inválidos.

## Alterações nativas

- CFG e versões SSA por GPR, dependências de memória e FPR; usos de Phi
  registrados nas arestas de entrada. Liveness iterativa, intervalos globais
  e cores calculadas em todo o CFG limitado a 128 instruções. A alocação
  dentro do trace utiliza essas cores como preferências, resolvendo conflitos
  e spills em uma passagem linear scan. RSP é a pilha, R15 é scratch:
  14 GPRs x86-64 restantes disponíveis. O alocador pode coalescer o
  operando esquerdo quando sua última utilização é a operação atual.
- Emissão multibloco real para caminhos de queda sequencial por alvos de
  saltos: um único DAG SSA cobre até 32 instruções puras, com CSE/DCE
  entre blocos. Até dois traces por unidade, entradas alternativas
  compiladas separadamente para preservar o linker original. Nenhum
  desvio ou delay slot é elidido; eventos, ciclo e interrupções continuam
  no backend legado. O fast path reentra antes do preâmbulo legado.
- Saída SSA coalescida com o GPR baixo esperado pelo legado: elimina o
  push/pop/reload quando o valor final já está alocado naquele host.
  A parte de 64 bits é armazenada canonicamente antes da normalização
  de 32 bits. Valores baixos não escritos, ainda sujos e com mapeamento
  idêntico podem manter o host original. A correção da cadeia de constantes
  de 0.7.2 permanece depois da saída.
- Normalização comutativa para CSE e absorção lógica, análise conservadora
  de registros invariantes em laços naturais para priorizar guardas.
  **Não é LICM completo:** não move código pelos backedges ou checkpoints.
- ADD/SUB/DADD/DSUB e ADDI/DADDI: apenas formas comprovadamente sem
  overflow (operando zero, subtração de valores iguais ou imediato zero).
  Formas que podem causar exceção permanecem no recompilador legado.
- Memory SSA: reutilização de LW adjacente com versão idêntica de memória
  e base, mesmo offset, registrador anterior ainda mapeado, sem entrada
  alternativa/delay slot. O guard original exige endereço KSEG0 alinhado
  e válido na RDRAM; a leitura comum continua em caso de miss.
- FPU: emissão SSE2 de MOV.S/MOV.D para encodings normais finitos, com
  ponteiros dinâmicos de FR e teste CU1 original. A cor do plano FPR
  escolhe XMM0..15 quando disponível; o estado XMM é preservado. Zero,
  subnormais, NaN, infinito e outras instruções mantêm o caminho anterior.
  **Não há residência global de FPRs:** o plano guia a emissão do MOV,
  mas aritmética, conversões e exceções COP1 continuam no legado.

## Auditor diferencial

A verificação escalar independente dos GPRs da 0.7.2 continua ativa em
modo diagnóstico. O auditor registra também traces executados (tag na
região auditada), leituras LW reutilizadas (comparação com leitura atual
da RDRAM) e MOV COP1 (snapshot e comparação bit a bit via ponteiros
dinâmicos). Divergências não são reparadas silenciosamente. A auditoria
não cobre toda a CPU, memória, GPU ou RSP. A instrumentação SysV é
limitada a regiões elegíveis; cobertura zero significa não testado.
O relatório mantém separadamente contadores de compilação e execução.

## Compilar

Mescle o ZIP na pasta Retro64 existente. Preserve upstream e dist.
A referência 0.7.2 é um alvo separado, sem o patch 0.8.0.

```bash
bash build.sh --target reference-072-eager --jobs 4 --offline
bash build.sh --target optimized --jobs 4 --offline
bash build.sh --target ssa-eager --jobs 4 --offline
```

Caso não tenha o Next original, compile também:
```bash
bash build.sh --target next --jobs 4 --offline
```

Se o cache Docker/fontes não existir, retire --offline. Em Linux nativo
preparado, use bash build.sh --native. O ambiente de execução direta
aceita RETRO64_SSA_GLOBAL=0 para diagnóstico manual; o benchmark limpa
esse ambiente para garantir a política do manifesto. Não é necessário
desativar as otimizações para validar.

### 1. Auditoria antes de comparar desempenho

```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-optimized retro64-ssa-eager \
  --validate-state --ssa-audit --state-interval 100 \
  --frames 1800 --warmup 0 --repeat 1 --out results/auditoria-080

python3 scripts/ssa_audit_report.py results/auditoria-080
```

Mesmo se o primeiro comando retornar erro, execute o segundo.
Envie os logs e confirme a imagem. Observe no JSON:
global_traces, global_blocks, global_direct_results, global_coalesced,
global_memory_reuse, global_fp_native; ssa_audit_trace_checked,
ssa_audit_memory_checked, ssa_audit_fp_checked. Traces compilados não são
equivalentes a traces executados. Zero execução não valida o caminho novo.

### 2. Validação sem auditoria

Se não houver divergência no teste anterior:
```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-072-eager retro64-optimized retro64-ssa-eager \
  --validate-state --state-interval 100 --frames 1800 \
  --warmup 0 --repeat 2 --out results/validacao-080
```

### 3. Benchmark de velocidade após validação

```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-072-eager retro64-optimized retro64-ssa-eager \
  --validation-results results/validacao-080 --out results/desempenho-080
```

A validação de RAM exige a mesma ROM, perfis e hashes; não comprova
identidade visual nem o estado completo. Uma rodada com 18.000 chamadas
de validação (intervalos de 300) e outras ROMs deve preceder a adoção
como estável.

## Verificação local e pendências

66 testes automatizados aprovados. O alocador e o emissor foram exercitados por código de máquina em testes
sintéticos: 8.000 execuções aleatórias inteiras com spills, transferência
direta de saídas e coalescência; 2.000 execuções de dois pontos de entrada
de um trace; 2.000 MOVs SSE2 normais e a rota excepcional de zero;
100 verificações nativas corretas e 100 falhas induzidas reconhecidas.
Os testes simulam entradas alternativas, não substituem um teste em ROM.
Testes de dominadores/Phi/invariantes, não interferência de cores, prova
de reutilização de memória e parser dos relatórios também constam do pacote.

O objeto real new_dynarec.o é compilado com flags normal, eager e sem SSA.
O núcleo completo e a ROM não foram executados no ambiente de implementação.
Sem ganhos de desempenho prometidos antes dos seus resultados.
