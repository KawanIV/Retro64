FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates git build-essential pkg-config python3 nasm yasm binutils \
    libgl1-mesa-dev libegl1-mesa-dev libgles-dev libx11-dev libxext-dev \
    libpng-dev zlib1g-dev libzstd-dev libfreetype6-dev libxxhash-dev libvulkan-dev \
    libsdl2-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /project
