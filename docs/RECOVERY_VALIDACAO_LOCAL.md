# Verificação da entrega Recovery R1
- SHA-256 dos 18 grupos de patches e da camada gráfica inicial: todos idênticos ao manifesto original da 0.5.0.
- Flags de compilação e hash do perfil histórico: idênticos.
- Pilhas de comparação 0.6.0 e 0.7.2 conferidas contra seus logs históricos.
- Aplicação ao snapshot Next fixado: 0.5, 0.5 instrumentada, 0.6, 0.7.2 e as seis ablações leave-one-out sem conflitos.
- Compilação do proxy Libretro: concluída.
- Suite de testes unitários/sintéticos: 69 testes passaram; teste adicional do relatório completo com dados sintéticos passou.
- Compilação integral da 0.5 no ambiente desta análise: tentativa bloqueada pela ausência do cabeçalho de desenvolvimento GL/gl.h. Não foi produzido novo binário do core e não houve emulação de ROM neste ambiente.
- Não há alegação de ganho de velocidade, compatibilidade visual ou aprovação da release. O benchmark no hardware real continua necessário.
