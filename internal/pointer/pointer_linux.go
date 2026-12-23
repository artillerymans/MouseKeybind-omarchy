//go:build linux

package pointer

/*
#cgo CFLAGS: -I${SRCDIR}/../../native
#cgo LDFLAGS: ${SRCDIR}/../../native/libmousekeybind-pointer.a -Wl,-rpath,$ORIGIN:$ORIGIN/../lib/mousekeybind-omarchy
#cgo pkg-config: wayland-client
#include <stdint.h>
#include <stdlib.h>

struct mm_pointer;
struct mm_pointer *mm_pointer_open(char *error, size_t size);
void mm_pointer_close(struct mm_pointer *pointer);
int mm_pointer_sync(struct mm_pointer *pointer);
int mm_pointer_button(struct mm_pointer *pointer, uint32_t button, int pressed);
*/
import "C"

import (
	"fmt"
)

// Pointer sends compositor-owned pointer button events through wlr-virtual-pointer.
type Pointer struct {
	handle *C.struct_mm_pointer
}

func Open() (*Pointer, error) {
	message := C.malloc(512)
	defer C.free(message)
	handle := C.mm_pointer_open((*C.char)(message), 512)
	if handle == nil {
		return nil, fmt.Errorf("%s", C.GoString((*C.char)(message)))
	}
	return &Pointer{handle: handle}, nil
}

func (p *Pointer) Button(button string, pressed bool) error {
	if p == nil || p.handle == nil {
		return fmt.Errorf("pointer is closed")
	}
	code, ok := map[string]C.uint32_t{"left": 272, "right": 273, "middle": 274}[button]
	if !ok {
		return fmt.Errorf("unknown mouse button %q", button)
	}
	state := C.int(0)
	if pressed {
		state = 1
	}
	if C.mm_pointer_button(p.handle, code, state) < 0 {
		return fmt.Errorf("Wayland pointer button failed")
	}
	return nil
}

func (p *Pointer) Sync() error {
	if p == nil || p.handle == nil {
		return fmt.Errorf("pointer is closed")
	}
	if C.mm_pointer_sync(p.handle) < 0 {
		return fmt.Errorf("Wayland pointer synchronization failed")
	}
	return nil
}

func (p *Pointer) Close() {
	if p != nil && p.handle != nil {
		C.mm_pointer_close(p.handle)
		p.handle = nil
	}
}
