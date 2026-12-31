# Retro64 0.7.0 — infraestrutura CFG/SSA e cobertura do VR4300

## Motivação
No teste 0.6.0 o modo normal recompilou 64 unidades e não emitiu regiões SSA.
O eager emitiu 30 regiões, 319 instruções estáticas e usou 12 GPRs distintos.
Nesta versão, o modo normal também tenta regiões elegíveis na primeira
compilação; promoção posterior é reservada a candidatos de 6–7 instruções.
Não há promessa de ganho antes de benchmark real.

## Implementado
- CFG intraprocedural por unidade do dynarec (até 128 instruções), nós por
  instrução e arestas para saltos, delay slots e branch-likely. Entradas
  exportadas recebem raiz virtual; branch em delay slot e unidades maiores
  não recebem a análise global. Instruções opacas são barreiras.
- Dominadores por ponto fixo, reconhecimento de backedges e laços naturais.
  Blocos em laços podem aceitar janela de seis instruções sem esperar promoção.
- IDs SSA de definições e Phi nas junções, incluindo versão de memória.
  Propagação conservadora de constantes. A informação de constantes só chega
  ao emissor como especialização com guard e fallback (até quatro por unidade).
- Emissão GPR nativa: seis shifts variáveis SLLV/SRLV/SRAV/DSLLV/DSRLV/DSRAV,
  alocação de até 14 GPRs, preservação de RCX e deslocamentos de spill,
  instruções ALU com imediatos x86 encodáveis (8/32 bits), eliminação de
  materialização de constantes consumidas por essas instruções.
- Janelas lineares até 32 instruções e IR de até 256 valores; mínimo normal
  8, mínimo 6 em laços ou modo quente/eager. As restrições de fronteira
  existentes (mapeamento de registradores, alvos, duas instruções anteriores)
  continuam a existir para preservar a semântica do backend legado.
- Memória: especialização de LW com endereço constante inferido pelo CFG,
  guard de endereço efetivo e fallback para o load legado. Somente KSEG0
  alinhado dentro da RDRAM, sem TLB, MMIO nem delay slot, e deslocamento RIP
  validado. Não move, elimina nem combina acessos; stores e exceções ficam
  no caminho original. O ramo legado também cobre falha do guard.
- Planejamento de alocação de classe XMM para valores FPR por IDs SSA e
  intervalos globais, com pares de FPR conservadores para FR=0. Contadores
  descrevem o planejamento, **não registradores XMM usados pelo código guest**.
  Não habilita instruções FP nativas novas.
- Validação separada: hash FNV-1a 64-bit da RAM de sistema em checkpoints
  determinísticos por chamada retro_run; não exporta RAM nem altera saves.
  Comparador exige sequência completa e referência repetível. PNGs de
  screenshots capturados pelo usuário podem ser comparados pixel a pixel
  (sem redimensionamento, para os frames capturados).

## Limites explícitos
O emissor ainda sincroniza registradores na fronteira de cada região e mantém
o linker, as branches e o tratamento de exceções do dynarec legado. O CFG/SSA
global transporta fatos e versões, mas não é um backend nativo multibloco
com Phi lowering, cópias paralelas e registradores persistentes nas arestas.
Natural-loop detection e seleção de regiões não equivalem a LICM completo,
unrolling ou vectorização. O plano FPR/XMM ainda não emite operações COP1;
faltam modelagem FR/FCSR, arredondamento, NaNs/denormals e exceções precisas.
O VR4300 ainda usa fallback para operações de overflow, HI/LO, COP0/COP1,
saltos, TLB, LL/SC, memória não coberta e demais instruções não suportadas.
A análise CFG é limitada para evitar custo de compilação excessivo.
O ganho em jogos, imagens, áudio, controles e save states deve ser validado
em hardware real; igualdade de hash da RAM não prova equivalência total.

## Comandos
Na pasta Retro64, com as fontes e imagem Docker já instaladas:
```bash
bash build.sh --target optimized --jobs 4 --offline
bash build.sh --target ssa-eager --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-optimized retro64-ssa-eager
```

Opcional: comparação contra o 0.6.0 eager (mesma combinação de patches original):
```bash
bash build.sh --target reference-060-eager --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases retro64-060-eager retro64-optimized retro64-ssa-eager
```

Rodada de correção (não use os Hz desta rodada para comparar desempenho):
```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-optimized retro64-ssa-eager \
  --validate-state --state-interval 300 --frames 1800 --warmup 0 --repeat 2 \
  --out results/validacao-070
python3 scripts/validate.py results/validacao-070
```
Se os hashes da referência variarem entre repetições, o script informa
baseline_nondeterministic. Se forem diferentes, não declare regressão
confirmada sem verificar entradas, tempo de periféricos, renderer, etc.
Não toque nos controles durante a rodada. Capture frames das versões
em condições/instantes idênticos para a validação visual; use nomes
iguais nos diretórios e instale Pillow (python3-pil) se necessário:
```bash
python3 scripts/validate.py results/validacao-070 \
  --reference-png captures/next --candidate-png captures/retro64
```
Apenas os screenshots fornecidos são comparados. Os demais jogos da matriz
continuam pendentes até testes individuais.

Os logs `Retro64 CFG:`, `Retro64 FP plan:` e `Retro64 Memory SSA:`
são coletados em result.json pelo benchmark. São contagens de compilação,
não de execuções dinâmicas ou acertos de guards. Se o frontend não chamar
cleanup, os contadores podem estar ausentes.
