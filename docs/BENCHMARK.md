# Metodologia de medição 0.1.1

## Métricas e definições

| Campo | Definição |
|---|---|
| retro_run_hz | chamadas retro_run por segundo entre inícios pós-aquecimento |
| nominal_core_hz | taxa nominal inicial informada pelo core via retro_get_system_av_info |
| estimated_speed_percent | 100 × retro_run_hz / nominal_core_hz; aproximação, não FPS interno |
| run_ms_mean/p50/p95/p99 | tempo de parede dentro de retro_run, incluindo callbacks síncronos |
| interval_ms_mean/p95/p99 | intervalo entre dois inícios consecutivos, inclui frontend, sincronização e probe |
| video_nonnull_callbacks / video_null_callbacks | callbacks com dados/framebuffer e sem dados; não garantem quadros internos diferentes ou apresentados |
| audio_frames_requested/accepted | amostras estéreo encaminhadas e aceitas via callbacks; não medem underruns audíveis |
| process_cpu_seconds | CPU user+system do processo filho e filhos recolhidos, incluindo startup/encerramento |
| process_cpu_percent_one_core | CPU / tempo de parede × 100; pode exceder 100% por multithreading |
| process_peak_rss_sample_kib | maior VmHWM observado por amostragem; limite inferior se o pico final não foi coletado |
| wall_seconds | tempo de parede do programa completo; inclui inicialização/encerramento e resolução da amostragem |

O tempo dentro de retro_run não atribui isoladamente GPU, JIT, RSP ou RDP.
Chamadas de GPU são frequentemente assíncronas. A taxa nominal pode mudar por
comandos de ambiente dinâmicos; esta versão captura a taxa via consulta AV, não
todos os comandos. Taxas de apresentação e FPS internos do jogo exigem
instrumentação específica futuramente. Callbacks fora do intervalo de retro_run
não são contados com garantia exata. O perfilador acrescenta overhead de relógio,
contadores atômicos, formatação e escrita de CSV; a comparação usa o mesmo proxy.
O caminho do core percebido pelo frontend é o do proxy, o que pode alterar
procura de assets/perfis; os testes reais precisam validar isso.
O proxy ainda não é certificado para todos os núcleos e drivers.

## Protocolo

- Mesmo hardware, RetroArch, ROM (SHA-256), resolução solicitada, driver, controle,
  perfil térmico e alimentação. Registrar hash do núcleo.
- Rodadas com ordem rotativa; três repetições no mínimo. Comparar a mediana dos
  resultados e os percentis, não somente o melhor valor.
- O baseline inicial roda sequência de boot/attract sem entrada automatizada.
  Não representa todas as situações de gameplay; depois incluir replays de
  entrada, casos por jogo, cenas representativas e testes prolongados.
- Modo realtime: VSync e áudio síncrono; capacidade suficiente tende a 100%.
- Modo throughput: pede VSync e áudio não sincronizados, mas pode continuar
  limitado por frontend/driver. Nunca tratar resultado como garantia de FPS.
- O programa rejeita arquivos incompletos ou contagem de runs diferente da
  solicitada. Resultado válido de medição ainda exige revisão visual e de áudio.
- Conferir opções aplicadas em logs e menu de opções de núcleo; nomes/valores
  podem variar conforme a revisão. Renderizadores distintos também têm
  diferenças de precisão. Não interpretar speedup isolado como otimização.
- Não usar frameskip, overclock emulado ou resolução reduzida silenciosamente
  para inflar ganhos. 320x240 é uma configuração comparativa explícita.

## Critério preliminar de aceitação de cada patch

- Sem regressões conhecidas nas ROMs/casos testados, testes sintéticos aprovados.
- Mediana e p95/p99 devem indicar benefício real nas máquinas alvo, sem piora
  material de precisão, compatibilidade, áudio e memória.
- Em caso de baixa variabilidade, ganhos pequenos podem ser ruído; repetir com
  mais amostras e cenas. Nenhum limiar universal de aprovação foi definido ainda.
- Manter opção de rollback e registrar commit, hardware, ROM, perfil e logs.

## Hotfix 0.3.0 — encerramento automático

O proxy agora descarrega o trace e grava `profile-complete.txt` após a
última chamada solicitada, antes de pedir o shutdown Libretro. Caso o
frontend ainda esteja aberto após 1 segundo da detecção do marcador,
o runner envia SIGTERM apenas ao grupo de processos que criou; SIGKILL
após 5 segundos é reservado para casos de travamento e considerado falha.
Não é necessário fechar o menu manualmente. O fallback não altera o
número alvo de chamadas nem corta o CSV. Chamadas extras invalidam a
rodada. A falta de marcador também invalida a rodada.

Recompile somente o proxy: `bash build.sh --native --target profiler --offline`.
Os núcleos Next e Retro64 existentes permanecem intactos.

Campos: `completion_confirmed`, `shutdown` (frontend_exit, runner_stop,
runner_sigkill) e `shutdown_tail_seconds_sampled` (aproximado, quando
observado). O código de saída original permanece no JSON. O SIGTERM
solicitado pelo runner só pode ser aceito quando o marcador e todo o
trace forem válidos, incluindo métricas internas quando exigidas.
Métricas do processo inteiro incluem inicialização e encerramento;
a velocidade e os percentis usam apenas o trace pós-aquecimento.

### Resultado recebido em 20261231-154450-908281.zip
10/10 traces completos, 18.000 chamadas cada, 1.800 de aquecimento.
A saída do processo ocorreu após fechamento manual relatado pelo usuário.
Por isso o histórico armazena as métricas de latência/velocidade do trace
e omite a porcentagem de CPU do processo inteiro nessas novas entradas.
Medianas Next / Retro64: 981,38 / 962,05 chamadas/s; p95 1,256 / 1,242 ms;
p99 2,069 / 1,981 ms. Diferença mediana pareada de velocidade: -1,97%.
Alta dispersão entre repetições, sem evidência de ganho geral.
Ainda não há validação visual nem perfil interno neste lote.
