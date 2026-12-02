GO ?= PATH="/usr/local/go/bin:$(PATH)" /usr/local/go/bin/go
BIN_OUT ?= /root/.gemini/antigravity/scratch/all-seeing-eyes/bin/ase

.PHONY: all build test clean

all: build

build:
	@mkdir -p $(dir $(BIN_OUT))
	CGO_ENABLED=1 $(GO) build -buildvcs=false -trimpath -ldflags="-s -w" -o $(BIN_OUT) ./cmd/ase

test: build
	CGO_ENABLED=1 $(GO) test -v ./...
	CGO_ENABLED=1 $(GO) test -C ../tests/engine -v ./...
	python3 ../tests/engine/test_cli_contracts.py

clean:
	rm -f $(BIN_OUT)
