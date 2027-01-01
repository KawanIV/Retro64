# Retro64 0.5.0 Recovery — ablação de estados OpenGL
Sobreposição de diagnóstico para Recovery R1. Extraia os arquivos na pasta Retro64 atualmente utilizada, substituindo scripts/build.py e scripts/benchmark.py. Não substitui dist/, upstream/ ou resultados existentes. Não há alteração nos arquivos de otimização nem no core padrão.
 
Executar:
```bash
python3 scripts/profile_gl_state.py "$HOME/Projetos/Super Mario 64 (USA).z64" --jobs 4
```
Compila somente without-gl-state-instrumented (offline, requer checkout Next já existente) e usa o 0.5 instrumentado previamente compilado. Quatro pares em ordem balanceada. Validação RAM a cada 300 chamadas, 18000 chamadas por execução, 1800 de aquecimento, input neutro. Coleta opcional de telemetria de frequência/temperatura e /proc/stat a cada 2s. O ZIP é produzido mesmo em caso de falha, incluindo logs. Não contém ROM.
 
A comparação remove exclusivamente optimization/edits.json (grupo original de cache de estados GL). A aplicação ao snapshot fixado confirmou diferença byte a byte em apenas opengl_CachedFunctions.cpp/.h e opengl_TextureManipulationObjectFactory.cpp. Todos os 18 grupos posteriores, flags históricas e instrumentação são idênticos. Novos testes da pilha e validação do manifesto passaram; testes de recuperação passaram. Não houve compilação integral do novo core neste ambiente. A comparação RAM e timers instrumentados são diagnósticas, não um benchmark final, e a RAM não valida pixels.
 
Evidência do perfil enviado: mediana Next 7085,406 ms, Retro64 6578,862 ms de RSP gráfico; diferença -7,15%. Três pares mostram reduções 11,44%, 7,15%, 1,98%. 7425 display lists em cada teste. Hipótese: parte pode vir da camada inicial GL, a ablação verifica efeito marginal sem tocar demais grupos. Não afirma ganho novo ou causa comprovada.
