//go:build !linux

package pointer

import "fmt"

type Pointer struct{}

func Open() (*Pointer, error) { return nil, fmt.Errorf("virtual pointer is only supported on Linux") }
func (*Pointer) Button(string, bool) error {
	return fmt.Errorf("virtual pointer is only supported on Linux")
}
func (*Pointer) Sync() error { return fmt.Errorf("virtual pointer is only supported on Linux") }
func (*Pointer) Close()      {}
