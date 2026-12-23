.PHONY: all build run test desktop-test clean

GO ?= go
GOFLAGS ?= -buildvcs=false
BIN_DIR := build
APP := $(BIN_DIR)/mousekeybind-omarchy
LAYER_SHELL_LINK := $(BIN_DIR)/libgtk-layer-shell.so.0

all: build

build: $(APP) $(LAYER_SHELL_LINK)
	@echo "Built ./$(APP)"

run: $(APP) $(LAYER_SHELL_LINK)
	./$(APP)

$(APP): Makefile go.mod go.sum $(shell find cmd internal -type f -name '*.go')
	$(MAKE) -C native
	mkdir -p $(BIN_DIR)
	$(GO) build $(GOFLAGS) -o $@ ./cmd/mousekeybind-omarchy

$(LAYER_SHELL_LINK): Makefile
	mkdir -p $(BIN_DIR)
	rm -f $@
	@if [ -e /usr/lib/libgtk-layer-shell.so.0 ]; then \
		ln -sfn /usr/lib/libgtk-layer-shell.so.0 $@; \
	else \
		echo "Missing libgtk-layer-shell.so.0. Install gtk-layer-shell (GTK3), not gtk4-layer-shell." >&2; \
		true; \
	fi

test: all
	$(GO) test ./...

desktop-test: all
	$(GO) test ./...
	@echo "Run the built MyGo application in a Hyprland session for supervised desktop validation."

clean:
	$(MAKE) -C native clean
	rm -rf $(BIN_DIR)
