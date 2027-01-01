# Retro64 0.5.1 — candidato, não release
Documento técnico da variante RGBA16; a edição completa 0.5.1 inclui Recovery R1 e ferramentas Ablacao GL.
Não substitui dist/, upstream/, ROMs ou resultados. Preserve a base 0.5.0.
Extraia os arquivos dentro da pasta Retro64 já utilizada, mesclando scripts/ e optimization/.
O novo core é dist/retro64_fbconv_libretro.so; retro64_libretro.so permanece como referência.

## Evidência
hotspots.txt: 6,34% das amostras CPU user-space em ColorBufferToRDRAM::_RGBAtoRGBA16.
Converter especializado por cópia: seleção de dithering e hack fora do laço de pixels;
mantém os mesmos valores de thresholds, clipping, RGBA5551 e alinhamento/escrita de RDRAM.
O writer original permanece inalterado; somente candidato RGBA16 usa o novo writer.
Não altera dynarec, SSA, RSP ou configurações de qualidade.
Teste local isolado com código extraído do manifesto e tabela BlueNoise real:
3840 casos idênticos, incluindo zonas sentinela. Média de três medições de 300
cópias de 320x240 em cada modo: sem dithering 65,42 -> 37,68 ms;
Bayer 98,69 -> 64,83 ms; Magic 111,80 -> 71,18 ms;
BlueNoise 121,32 -> 84,59 ms. Medida isolada, não FPS.
Aplicação da pilha completa de patches verificada no snapshot upstream.
Compilação e execução integral confirmadas pelo teste local do usuário; 120/120 checkpoints de RAM iguais à referência. Validação visual ainda pendente.

## Executar (na pasta Retro64)
```bash
python3 scripts/profile_fbconv.py "$HOME/Projetos/Super Mario 64 (USA).z64" --jobs 4
```
O script compila somente candidate-fbconv com o checkout já disponível, verifica
o teste isolado, valida RAM em 18000 chamadas (intervalo 300, dois repeats),
e somente se passar compara 12 pares com ordem balanceada.
Pode usar --skip-build após compilação bem-sucedida. Se uma etapa falhar,
as seguintes não são executadas. Envie o ZIP indicado ao final.
Nenhum sudo necessário. Não use os demais aplicativos durante as medições.
Não promover por diferença pequena sem avaliar ruído e compatibilidade visual.

Commit sugerido: perf(graphics): especializar conversão RGBA5551 por cópia de framebuffer
