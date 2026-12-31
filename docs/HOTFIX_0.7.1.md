# Retro64 0.7.1 — contenção da regressão SSA eager

## Evidência dos logs 0.7.0 (Super Mario 64)
- Next (mediana): 1015,7 chamadas/s. Retro64 normal: 1058,3 chamadas/s.
- Eager: 3781,7 chamadas/s, tela preta relatada pelo usuário; inválido.
- Normal: 12/12 checkpoints de RAM iguais ao Next, duas repetições.
- Eager: 2/12 iguais, divergência a partir do checkpoint 600 nas duas repetições.
- A variante normal compilou 33 regiões/339 instruções; eager 36/324.
- Ambas informaram 18 especializações de LW, zero regiões de constantes
  guardadas. Nenhum contador prova execução dinâmica da região.
- O desempenho eager deve ser descartado, mesmo com processo concluído.

## Ajuste
A única diferença de código identificada pelo símbolo RETRO64_SSA_EAGER
na versão 0.7.0 era o limite mínimo incondicional de seis instruções.
O 0.7.1 torna os dois alvos equivalentes quanto à política do dynarec:
mínimo oito na primeira compilação, seis quando quente ou em laço.
A variante SSA permanece ativa. Mantemos 32 instruções por janela, shifts
variáveis, CFG, Phi, dominadores, planejamento FPR e os demais recursos.
O alvo ssa-eager permanece por compatibilidade de comandos, não por ganho
distinto. Não se afirma que a causa fundamental da corrupção de estado
nas regiões curtas tenha sido corrigida; o hotfix remove a condição de
seleção que diferenciava os dois modos. Revalidação em ROM é necessária.

## Validação antes do benchmark
Preserve upstream e dist. Recompile os candidatos para atualizar hashes:
```bash
bash build.sh --target optimized --jobs 4 --offline
bash build.sh --target ssa-eager --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-optimized retro64-ssa-eager \
  --validate-state --state-interval 100 --frames 1800 --warmup 0 --repeat 2 \
  --out results/validacao-071
```
O benchmark agora cria validation.json automaticamente, devolve erro se os
checkpoints divergirem, e não inclui linhas de calibração para rodadas de
validação. Para o benchmark de velocidade, use a validação nova:
```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-optimized \
  --validation-results results/validacao-071
```
O novo parâmetro exige hashes correspondentes de ROM, proxy, binários e
perfis, além de checkpoints correspondentes; não certifica imagens.
Se a tela preta persistir, rode a validação com RETRO64_SSA_TRACE=1
(gera PCs, tamanhos e palavras das regiões recompiladas nos logs).

## Verificações realizadas
- 55 testes Python/C/C++ aprovados, incluindo a política de regiões sob as
  duas opções de compilação e qualificação que recusa a variante divergente.
- Aplicação cumulativa de patches a 24 arquivos do upstream fixado.
- Compilação do objeto real new_dynarec.o normal, eager e sem SSA.
- Pré-processamento do dynarec normal e eager produziu bytes idênticos.
- Verificador novo executado sobre os dois logs reais fornecidos:
  aceita Next e normal, recusa eager.
- Não há teste com ROM executado no ambiente de implementação; sem
  NASM/cabeçalhos OpenGL para linkar o núcleo completo. Não se afirma
  compatibilidade integral ou root-cause confirmada.
