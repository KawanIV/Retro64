CC ?= gcc
OUT ?= ../dist/retro64_profiler_libretro.so
.PHONY: all
all:
	mkdir -p "$(dir $(OUT))"
	$(CC) -std=c11 -O2 -march=x86-64 -mtune=generic -fPIC -shared -Wall -Wextra -Werror -Wl,--no-undefined retro64_profiler.c -o "$(OUT)" -ldl
