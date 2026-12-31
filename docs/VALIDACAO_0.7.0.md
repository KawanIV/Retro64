# Verificação local 0.7.0

- 53 testes de regressão: aprovados (`python -m unittest discover -s tests -v`).
- Emissor SSA x86-64: execução de código nativo em 1.600 regiões aleatórias
  de 32 instruções, cinco estados por região, comparados com referência
  escalar; comparação adicional de 100 estados com guard acertado/falhado.
- CFG: diamante, constantes divergentes, Phi de memória, entrada externa,
  dominadores, backedge e plano XMM/FPR sintéticos.
- Proxy: geração de checkpoints fixos em núcleo sintético, comparação igual
  e detecção de checkpoint diferente.
- Todos os patches cumulativos aplicados a 24 arquivos da árvore upstream
  de revisão fixada; compilação do objeto real new_dynarec.o nas variantes
  normal, eager e sem SSA. Proxy compartilhado compilado.
- Não foi possível linkar o núcleo completo neste executor, que não tem
  NASM nem cabeçalhos de desenvolvimento OpenGL. O Dockerfile do projeto
  fornece essas dependências no computador de compilação.
- Sem ROMs, frontend RetroArch ou execução de jogos neste executor.
  Compatibilidade por jogo e desempenho são pendentes. Os contadores
  novos de compilação não medem frequência de execução dinâmica.
