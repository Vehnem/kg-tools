

IMAGE ?= kgt/dbpedia-spotlight
TAG ?= latest
UPSTREAM_COMMIT := 49b17ed30348b212e24c6fe9617ebf082958947e

.PHONY: docker_build docker_tag_legacy

.cloned:
	git clone https://github.com/dbpedia-spotlight/spotlight-docker.git bin
	touch $@

docker_build: .cloned
	git -C bin checkout -q $(UPSTREAM_COMMIT) -- nif-21.vm
	cp spotlight.sh bin/
	cp dockerfile bin/
	@cd bin && docker build -t $(IMAGE):$(TAG) .

# KGpipe's docker-compose.yml asks for local/spotlight.
docker_tag_legacy:
	docker tag $(IMAGE):$(TAG) local/spotlight:latest
