FROM debian:trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ cmake ninja-build \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY CMakeLists.txt *.cpp *.hpp *.ipp ./
RUN cmake -S . -B /build -G Ninja \
    && cmake --build /build

CMD ["/build/simple_lang_example"]
