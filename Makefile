.PHONY: all build test desktop-test clean

GO ?= go
GOFLAGS ?= -buildvcs=false
BIN_DIR := build
APP := $(BIN_DIR)/mousekeybind-omarchy

all: build

build: $(APP)

$(APP): go.mod go.sum $(shell find cmd internal -type f -name '*.go')
	$(MAKE) -C native
	mkdir -p $(BIN_DIR)
	$(GO) build $(GOFLAGS) -o $@ ./cmd/mousekeybind-omarchy

test: all
	$(GO) test ./...

desktop-test: all
	$(GO) test ./...
	@echo "Run the built MyGo application in a Hyprland session for supervised desktop validation."

clean:
	$(MAKE) -C native clean
	rm -rf $(BIN_DIR)
