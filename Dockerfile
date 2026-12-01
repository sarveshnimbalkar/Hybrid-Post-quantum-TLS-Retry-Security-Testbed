FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e
ARG OPENSSL_VERSION=3.5.5
ARG OPENSSL_SHA256=b28c91532a8b65a1f983b4c28b7488174e4a01008e29ce8e69bd789f28bc2a89
ARG CURL_VERSION=8.20.0
ARG CURL_SHA256=63fe2dc148ba0ceae89922ef838f7e5c946272c2e78b7c59fab4b79d3ce2b896
# OpenSSL digest: official release .sha256; curl digest: SHA256 of official archive.
# https://github.com/openssl/openssl/releases/download/openssl-3.5.5/openssl-3.5.5.tar.gz.sha256
# https://curl.se/download/curl-8.20.0.tar.xz
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential perl python3 make ca-certificates wget xz-utils pkg-config \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /tmp/build
RUN wget -q https://github.com/openssl/openssl/releases/download/openssl-${OPENSSL_VERSION}/openssl-${OPENSSL_VERSION}.tar.gz \
    && echo "${OPENSSL_SHA256}  openssl-${OPENSSL_VERSION}.tar.gz" | sha256sum -c - \
    && tar xf openssl-${OPENSSL_VERSION}.tar.gz \
    && cd openssl-${OPENSSL_VERSION} \
    && ./config --prefix=/opt/pqc --libdir=lib shared \
    && make -j2 && make install_sw install_ssldirs \
    && test -r /opt/pqc/ssl/openssl.cnf
ENV PATH="/opt/pqc/bin:${PATH}" LD_LIBRARY_PATH="/opt/pqc/lib"
RUN wget -q https://curl.se/download/curl-${CURL_VERSION}.tar.xz \
    && echo "${CURL_SHA256}  curl-${CURL_VERSION}.tar.xz" | sha256sum -c - \
    && tar xf curl-${CURL_VERSION}.tar.xz && cd curl-${CURL_VERSION} \
    && ./configure --prefix=/opt/pqc --with-openssl=/opt/pqc --without-libpsl \
    && make -j2 && make install \
    && openssl version && curl --version \
    && curl --version | head -1 | grep "OpenSSL/${OPENSSL_VERSION}" \
    && rm -rf /tmp/build
RUN python3 -c "import ssl; print(ssl.OPENSSL_VERSION); assert ssl.OPENSSL_VERSION_INFO >= (3, 5)" \
    && openssl req -x509 -newkey rsa:2048 -noenc -keyout /tmp/probe-key.pem \
       -out /tmp/probe.pem -days 1 -subj /CN=build-probe \
    && rm /tmp/probe-key.pem /tmp/probe.pem
ENV PQC_CURL=/opt/pqc/bin/curl PQC_OPENSSL=/opt/pqc/bin/openssl
WORKDIR /workspace
COPY . .
RUN useradd --create-home runner && chown -R runner:runner /workspace
USER runner
CMD ["python3", "scripts/check_suite.py"]
