FROM adoptopenjdk/openjdk8:jre@sha256:2d943fcec354e23e5e51d1d21c58c36c32c6a5cee6b68e91e3097c89cd91b6d0

RUN apt-get update &&  \
    apt-get install -y --no-install-recommends zip unzip git && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /opt

RUN curl -L https://nlp.stanford.edu/software/stanford-corenlp-4.5.8.zip -o corenlp.zip
RUN unzip corenlp.zip && rm corenlp.zip \
    && echo "d6162f498c30fb6c2484adb78da2cbaac85711e7d0be991a62f88cc8bb54abb1  stanford-corenlp-4.5.8/stanford-corenlp-4.5.8.jar" | sha256sum -c -

WORKDIR /opt/stanford-corenlp-4.5.8

COPY wrapper/ .

