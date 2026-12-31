# Retro64 0.7.2 — auditor diferencial e fronteira de constantes

## Investigação

Na validação 0.7.0, o modo normal teve 12/12 checkpoints de RAM iguais
à referência; eager teve 2/12, com divergência a partir de 600 chamadas
nas duas repetições. Sua média de velocidade aparente não é válida.
A versão 0.7.1 conteve a regressão igualando a seleção eager à normal.
A 0.7.2 restaura a seleção eager a partir de seis instruções.

Foi encontrado um defeito concreto no contrato com o dynarec legado:
get_final_value pode materializar antecipadamente a constante final da
cadeia, e o código legado pode omitir a atualização intermediária.
O SSA, ao devolver o registrador host com um valor intermediário, podia
violar essa premissa. Após o SSA, a nova rotina restaura a constante
esperada pelo legado, incluindo as duas metades do valor e o cache de
constantes do compilador. O teste sintético utiliza o cálculo legado real.
É uma hipótese plausível para a tela preta, não uma causa confirmada na ROM.

## Auditoria

- Entrada: snapshot dos 32 GPRs após a sincronização com o legado.
- Referência: semântica escalar independente das instruções inteiras
  elegíveis; executa as palavras originais sem consumir IR SSA.
- Candidato: código SSA nativo otimizado, sem reparar divergências.
- Saída: comparação dos 31 GPRs não nulos antes da restauração ao legado.
- Log: PC e tamanho da região, palavras VR4300, registradores antes,
  esperados e obtidos, último PC que escreve cada valor na referência.
  O último escritor não é necessariamente a primeira instrução errada.
- O trampoline preserva GPRs host, RFLAGS, estado x87/MMX/XMM e MXCSR.
- Há limite de regiões instrumentadas por unidade de compilação; regiões
  omitidas, operações não suportadas, ausência de execução ou divergência
  impedem qualificação positiva. Dumps detalhados de divergências são limitados.
- Rastreio de fronteiras de constantes registra valor intermediário e final.
- Não mede corretamente desempenho, não valida entrada vinda do legado
  nem COP0/COP1, memória, branches, GPU, RSP ou todo o estado do VR4300.

## Compilar e testar

Extraia os arquivos sobre o checkout existente, preservando upstream e dist.
Com Docker e fontes já disponíveis, compile:
```bash
bash build.sh --target ssa-eager --jobs 4 --offline
```
Se o core de referência não estiver disponível, compile também:
```bash
bash build.sh --target next --jobs 4 --offline
```
Em instalação nova sem cache, retire --offline. Para ambiente Linux nativo
já preparado, use bash build.sh --native com os mesmos parâmetros.

Primeiro execute o diagnóstico:
```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-ssa-eager \
  --validate-state --ssa-audit --state-interval 100 \
  --frames 1800 --warmup 0 --repeat 1 --out results/auditoria-072

python3 scripts/ssa_audit_report.py results/auditoria-072
```
A auditoria retorna erro caso haja divergências ou cobertura incompleta.
Envie a pasta inteira results/auditoria-072, incluindo validation.json e
ssa-audit-report.json, e informe se houve tela preta. Mesmo com erro,
execute o segundo comando para gerar o relatório.

Se o diagnóstico passar, repita sem auditoria, adicionando o modo normal:
```bash
bash build.sh --target optimized --jobs 4 --offline
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-optimized retro64-ssa-eager \
  --validate-state --state-interval 100 --frames 1800 \
  --warmup 0 --repeat 2 --out results/validacao-072
```
Confirme imagem e jogabilidade, pois hashes de RAM não bastam. Só então:
```bash
python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" \
  --cases next-internal-reference retro64-optimized retro64-ssa-eager \
  --validation-results results/validacao-072
```
Opcional: o alvo reference-071 produz retro64_071_libretro.so, caso
retro64-071, para comparar a política contida.

## Verificações locais

- 59 testes automatizados aprovados, incluindo o emissor nativo e
  100 execuções corretas mais 100 falhas induzidas detectadas pelo auditor,
  teste da cadeia de constantes e preservação de contexto x86-64.
- Aplicação cumulativa dos patches do upstream fixado; objeto real
  new_dynarec.o compilado com modo normal, eager e sem SSA.
- O núcleo integral e a ROM não foram executados neste ambiente
  (faltam NASM e cabeçalhos OpenGL). Compatibilidade e ganhos em jogos
  ainda dependem da validação no computador de Kawan.
