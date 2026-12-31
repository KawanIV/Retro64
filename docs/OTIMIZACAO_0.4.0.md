# Retro64 0.4.0 — otimizações do código-fonte

A versão 0.4.0 usa patches ancorados na revisão exata de Mupen64Plus-Next
(8623e490a8773fcb6c10f424cebbdb0ac44e88ea), cumulativos com as versões 0.1.4,
0.2.0 e 0.3.0. Cada arquivo original é verificado por SHA-256, todos os
anchors devem ser únicos e a preparação é validada antes de gravar a árvore.
Não é apenas redução de qualidade gráfica. Nenhuma opção de perfil foi
reduzida. As implementações novas são experimentais.

## 1. alloc040: recompilador x86-64
- A fase de escolha de vítimas nos três alocadores (32 bits, 64 bits e
  temporário) enumera somente os registradores MIPS realmente presentes nos
  slots host. Usa máscara de 64 bits e ctz. Preserva ordem crescente,
  prioridade de upper/lower, preferências, liveness e restrições de ciclos.
  Não altera a política de spill nem promete menor quantidade de spills.
- Emissor usa opcodes do acumulador EAX para ADD/AND/OR/XOR com imediato
  longo, incluindo ADD com flags. Código emitido fica um byte menor nesses
  casos. Instruções curtas e outros registradores continuam iguais.

## 2. fastmem040: acesso direto à RDRAM
- Amplia o fast path LW da 0.3.0 para LB/LBU/LH/LHU/LWU e LD. Para os
  loads de byte e meia palavra aplica XOR 3/2 da representação da RDRAM;
  LD lê as palavras alta e baixa segundo a ordem existente. LWU zera a
  palavra superior.
- Somente endereço constante KSEG0, alinhamento natural, tamanho de RDRAM
  disponível, destinos vivos, sem TLB e JIT RW/RX com mapeamento igual.
  Valida deslocamento RIP para cada instrução. Preserva fallback para
  MMIO, KSEG1, valores desconhecidos, desalinhamento e memória fora da faixa.
- Não muda stores, invalidação de código automodificável, exceções e
  temporização. Não é fastmem de fault handler.

## 3. rspaudio040: reamostragem de áudio HLE
- Dot product de quatro amostras Q15 com PMADDWD SSE2 para posição par e
  dentro do buffer. Shuffle respeita a ordem de halfwords do N64, e o
  deslocamento aritmético e saturação continuam idênticos.
- LUT original tem máximo de 34.117 na soma dos módulos das quatro
  constantes; portanto a soma de produtos cabe em int32.
- Mantém ordem de leitura, escrita, pitch, fase e fallback escalar. Não
  antecipa amostras futuras, incluindo casos de overlap.

## 4. ucode040: identificação, DMA e RSP LLE
- Identificação normal de microcódigos reaproveita somas dos prefixos
  de 256/1488 bytes em vez de recalcular as regiões. Mantém as assinaturas,
  prioridade de detecção, callbacks e não acessa bytes extras nos hits
  antecipados. Inclui caminhos JPEG, RE2 e HVQM.
- DMA SP usa memcpy por linha quando ambos os endereços e comprimento
  são alinhados e o intervalo não cruza limite DMEM/IMEM de 4 KiB ou
  RDRAM; a representação word-swapped é idêntica nos dois lados. Skip,
  wrap, callbacks de framebuffer, registradores e evento de conclusão
  continuam iguais. Casos complexos usam o laço anterior.
- CXD4: set_VCO, set_VCC e set_VCE convertem bits em oito lanes 0/1 usando
  SSE2. Mantém layout e flags individuais; fallback escalar original.

## 5. tmem040: transferências RDP/GLideN64
- UnswapCopyWrap converte quatro palavras de 32 bits por iteração SSE2,
  com troca de bytes e halfwords, somente em intervalos contíguos e
  sem sobreposição; máscara irregular, wrap, caudas e alias mantêm
  caminho anterior. A cópia pode voltar ao escalar ao atingir o limite.
- DWordInterleaveWrap usa shuffle 128 bits para trocar dois pares de
  palavras por iteração, preservando a máscara de TMEM e fallback.
- Não elimina transferências necessárias, framebuffer, shaders ou
  efeitos gráficos.

## 6. Benchmark
- Hotfix 0.3.0 incorporado, só dois núcleos por padrão.
- 115 execuções históricas agregadas; 10 novas na 0.3.0. Mediana da
  diferença pareada -1,97%, p95/p99 ligeiramente melhores. Sem inferir
  ganhos desta 0.4.0 a partir de medições da versão anterior.
- Alvo opcional isolation: referência 0.3.0, cinco grupos e candidato.
  Alvos PGO/LTO e instrumentação mantidos; não são requisitos do teste.

## 7. Validação e limitações
- 37 testes automatizados aprovados (29 anteriores e 8 novos).
- Testes novos: ordem de vítimas (200 mil mapas), ALU x86 gerada com flags,
  fastmem/endian/limites, conversão TMEM com wrap e alias, dot product
  fixed-point, detecção por prefixos, DMA alinhado e todas as 65.536
  combinações de flags CXD4.
- Seis unidades de tradução alteradas compiladas separadamente com flags
  do upstream. A árvore completa de patches e instrumentação foi aplicada
  conjuntamente para verificar anchors. Testes não substituem jogos reais.
- O ambiente atual não possui todas as dependências de linkagem, incluindo
  NASM e headers OpenGL; o build integral foi tentado e falhou em
  GL/gl.h ausente. Não foi produzido core completo executável aqui.
- Em aberto: recompilação adaptativa em múltiplos tiers, novo IR com
  fusão de instruções MIPS e eliminação global de spills, fastmem de
  endereços dinâmicos/TLB, nova implementação de JIT RSP, especializações
  por jogo, assincronia de renderização, redução de readbacks e medição
  PGO/LTO em hardware antigo. Não foram implementadas nesta versão.

## Build e benchmark
```bash
cd ~/Projetos/Retro64
bash build.sh --target comparison --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64"
```
Se já existe referência Next correta, use alvo optimized para evitar
recompilá-la. Retire --offline se não houver fontes/imagem locais.
Em Ubuntu com dependências de compilação instaladas, acrescente --native.
