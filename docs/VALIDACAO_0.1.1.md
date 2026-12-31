# Validação da fundação experimental

Data: 31/12/2026. Ambiente de desenvolvimento Linux x86-64.

## Testes realizados

- Compilação do perfilador C com GCC, -Wall -Wextra -Werror, SSE2 de base.
- Checagem de objeto ELF64 compartilhado x86-64 e exportações Libretro.
- test_percentile: aprovado.
- test_incomplete_trace: aprovado.
- test_proxy_forwarding_and_trace: aprovado (núcleo sintético, 12 runs;
  callbacks de vídeo e áudio, serialização, restauração e contadores).
- test_benchmark_cli_synthetic: aprovado (frontend e núcleo sintéticos,
  execução CLI, validação, CSV/JSON, preservação do arquivo de entrada).
- Verificação de sintaxe bash e byte-compilação Python: aprovadas.

## Limitações

A consulta Git remota falhou com erro de cadeia TLS no ambiente de execução.
Não foi desabilitada a validação de certificados. Docker e RetroArch não
estavam instalados no ambiente. Logo, build dos emuladores reais, execução do
Docker/PowerShell, perfilador com RetroArch real, GPU, áudio real e compatibilidade
de jogos ainda não foram verificados. Não há números de desempenho real.

Os binários compilados para validar o perfilador neste ambiente não são incluídos
no ZIP, evitando problemas de glibc. Compile a partir do código fornecido.
