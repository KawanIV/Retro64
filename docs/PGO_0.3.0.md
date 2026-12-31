# PGO experimental, GCC nativo
Procedimento opcional, separado do teste normal. Requer Ubuntu x86-64
com dependências de desenvolvimento, GCC/G++, NASM, bibliotecas GL
(conforme Dockerfile), Git e Python. Use mesmo compilador em todas as
etapas e mantenha caminho absoluto do projeto. Não rode dentro de Docker.

1. Compile referência/candidato normal nativamente:
   bash build.sh --native --target comparison --jobs 4 --offline
2. Gere núcleo de treinamento:
   python3 scripts/pgo.py generate --jobs 4 --offline
3. Jogue usando ROM local autorizada:
   retroarch -L "$PWD/dist/retro64_pgo_train_libretro.so" "../Super Mario 64 (USA).z64"
   Execute gameplay variado, idealmente múltiplos jogos, e feche RetroArch
   normalmente após cada sessão. Arquivos .gcda são gravados em
   upstream/retro64-pgo-work/profiles. Versão de treinamento é lenta.
4. Compile com perfis:
   python3 scripts/pgo.py use --jobs 4 --offline
5. Compare sob demanda:
   python3 scripts/benchmark.py "../Super Mario 64 (USA).z64" --cases next-internal-reference retro64-pgo

Perfil não pode ser reutilizado quando compilador, caminho ou patches
mudam. Renomeie a pasta de treinamento para preservar perfis antigos
antes de iniciar outro ciclo. Código não coberto no treinamento pode
emitir warnings de perfil ausente. O script mantém os binários normal
e otimizado PGO distintos e grava manifesto de perfil/hash.
Fluxo GCC testado em programa mínimo; build PGO integral e ganho
real do núcleo ainda não verificados.
