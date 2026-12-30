FROM python:3.9.25-trixie@sha256:da5aee29682d12a6649f51c8d6f15b87deb3e6c524b923c41d0cb3304d07c913

# CPU wheel by default: KGpipe starts the container without GPU access and the
# wrapper only runs TF-IDF matching. For the CUDA build of torch use
# --build-arg TORCH_VERSION=2.8.0
ARG TORCH_VERSION=2.8.0+cpu
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
# nltk/nltk_data commit and checksum of the stopwords corpus.
ARG NLTK_DATA_COMMIT=550b6625bcef1f2abff2ff770a5a0d272c9c6b2a
ARG NLTK_STOPWORDS_SHA256=48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b

WORKDIR /app

COPY requirements.lock /app/requirements.lock
# The cache mount is not part of the image. It keeps finished downloads if a
# build fails on a slow network.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --timeout 120 --retries 10 --extra-index-url "${TORCH_INDEX_URL}" \
      "torch==${TORCH_VERSION}" -r requirements.lock \
    && pip check

# pyJedAI needs the NLTK stopwords to clean the input. They are part of the
# image so that matching needs no network access.
RUN set -eu; \
    dir=/usr/local/share/nltk_data/corpora; \
    mkdir -p "$dir"; \
    python -c "import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])" \
      "https://raw.githubusercontent.com/nltk/nltk_data/${NLTK_DATA_COMMIT}/packages/corpora/stopwords.zip" \
      "$dir/stopwords.zip"; \
    echo "${NLTK_STOPWORDS_SHA256}  $dir/stopwords.zip" | sha256sum -c -; \
    python -m zipfile -e "$dir/stopwords.zip" "$dir"; \
    python -c "from nltk.corpus import stopwords; assert stopwords.words('english')"

COPY wrapper /app/

# pyJedAI creates ./.dm on every run (nothing is stored in it). Creating it here
# lets the container also run as an unprivileged user.
RUN mkdir /app/.dm
