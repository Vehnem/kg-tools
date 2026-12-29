IMAGE ?= kgt/corenlp
TAG ?= latest

INSTALL_DIR := $(CURDIR)/bin

.PHONY: download test clean docker_build docker_test docker_tag_legacy docker_help

all: download test

download:
	@wget -P $(INSTALL_DIR) https://nlp.stanford.edu/software/stanford-corenlp-4.5.8.zip
	@unzip $(INSTALL_DIR)/stanford-corenlp-4.5.8.zip -d $(INSTALL_DIR)
	@rm $(INSTALL_DIR)/stanford-corenlp-4.5.8.zip

test:
	cd $(INSTALL_DIR)/stanford-corenlp-4.5.8 && \
	java -mx1g -cp "*" edu.stanford.nlp.naturalli.OpenIE

clean:
	rm -rf $(INSTALL_DIR)

docker_build:
	docker build -t $(IMAGE):$(TAG) .

docker_help:
	echo "Example usage of CoreNLP Docker"; \
	echo "=== Usage 1 ==="; \
	echo "docker run --rm kgt/corenlp bash corenlp.sh $$input_path $$output_file"; \
	echo "=== Usage 2 ==="; \
	echo "docker run --rm kgt/corenlp bash kbp.sh $$input_path $$output_file"; \
	echo "=== Usage 3 ==="; \
	echo "docker run --rm kgt/corenlp bash openie.sh $$input_path $$output_file";


docker_test:
	python3 test/smoke_test.py --image $(IMAGE):$(TAG)

# KGpipe's corenlp_kbp_extraction asks for the old name. Replaces a local
# kgtool/corenlp:latest, so it is not part of docker_build.
docker_tag_legacy:
	docker tag $(IMAGE):$(TAG) kgtool/corenlp:latest
