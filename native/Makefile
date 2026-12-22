CC ?= cc
PKG_CONFIG ?= pkg-config
WAYLAND_SCANNER ?= wayland-scanner
CFLAGS ?= -O2 -g
CFLAGS += -std=c11 -Wall -Wextra -Werror -fPIC
CPPFLAGS += $(shell $(PKG_CONFIG) --cflags wayland-client)
LDLIBS += $(shell $(PKG_CONFIG) --libs wayland-client)
PROTOCOL = ../protocols/wlr-virtual-pointer-unstable-v1.xml
GENERATED = wlr-virtual-pointer-unstable-v1-client-protocol.h wlr-virtual-pointer-unstable-v1-protocol.c

.PHONY: all clean
all: libmousekeybind-pointer.so libmousekeybind-pointer.a

wlr-virtual-pointer-unstable-v1-client-protocol.h: $(PROTOCOL)
	$(WAYLAND_SCANNER) client-header $< $@

wlr-virtual-pointer-unstable-v1-protocol.c: $(PROTOCOL)
	$(WAYLAND_SCANNER) private-code $< $@

libmousekeybind-pointer.so: pointer.c $(GENERATED)
	$(CC) $(CPPFLAGS) $(CFLAGS) -shared -o $@ pointer.c wlr-virtual-pointer-unstable-v1-protocol.c $(LDFLAGS) $(LDLIBS)

pointer.o: pointer.c $(GENERATED)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c -o $@ pointer.c

wlr-virtual-pointer-unstable-v1-protocol.o: wlr-virtual-pointer-unstable-v1-protocol.c $(GENERATED)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c -o $@ wlr-virtual-pointer-unstable-v1-protocol.c

libmousekeybind-pointer.a: pointer.o wlr-virtual-pointer-unstable-v1-protocol.o
	ar rcs $@ $^

clean:
	rm -f libmousekeybind-pointer.so libmousekeybind-pointer.a pointer.o wlr-virtual-pointer-unstable-v1-protocol.o $(GENERATED)
