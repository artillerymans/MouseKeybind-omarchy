package desktop

import (
	"encoding/json"
	"fmt"
	"math"
	"os/exec"
	"strings"
)

type Monitor struct {
	Name      string  `json:"name"`
	X         int     `json:"x"`
	Y         int     `json:"y"`
	Width     int     `json:"width"`
	Height    int     `json:"height"`
	Scale     float64 `json:"scale"`
	Transform int     `json:"transform"`
	Disabled  bool    `json:"disabled"`
	MirrorOf  string  `json:"mirrorOf"`
	Focused   bool    `json:"focused"`
}

// LogicalRect returns the monitor bounds in the coordinate space used by
// Hyprland cursor dispatch and GTK layer-shell surfaces. Hyprland reports the
// physical mode size, while a scaled output exposes a smaller logical surface.
func LogicalRect(monitor Monitor) (x, y, width, height float64) {
	width, height = float64(monitor.Width), float64(monitor.Height)
	if monitor.Transform%2 != 0 {
		width, height = height, width
	}
	scale := monitor.Scale
	if scale <= 0 {
		scale = 1
	}
	return float64(monitor.X), float64(monitor.Y), math.Round(width / scale), math.Round(height / scale)
}

func Monitors() ([]Monitor, error) {
	output, err := command("monitors", "-j")
	if err != nil {
		return nil, err
	}
	var monitors []Monitor
	if err := json.Unmarshal([]byte(output), &monitors); err != nil {
		return nil, fmt.Errorf("decode Hyprland monitors: %w", err)
	}
	filtered := monitors[:0]
	for _, monitor := range monitors {
		if !monitor.Disabled && (monitor.MirrorOf == "" || monitor.MirrorOf == "none") {
			filtered = append(filtered, monitor)
		}
	}
	return filtered, nil
}

func MoveTo(x, y float64) error {
	if math.IsNaN(x) || math.IsNaN(y) || math.IsInf(x, 0) || math.IsInf(y, 0) {
		return fmt.Errorf("cursor coordinates must be finite")
	}
	output, err := command("dispatch", fmt.Sprintf("hl.dsp.cursor.move({x = %d, y = %d})", round(x), round(y)))
	if err != nil {
		return err
	}
	if output != "ok" {
		return fmt.Errorf("Hyprland rejected cursor movement: %s", output)
	}
	return nil
}

// Eval sends a Hyprland configuration expression through its IPC interface.
// It is used for transient layer rules and does not invoke a shell.
func Eval(expression string) (string, error) {
	return command("eval", expression)
}

func command(args ...string) (string, error) {
	output, err := exec.Command("hyprctl", args...).CombinedOutput()
	if err != nil {
		return "", fmt.Errorf("hyprctl %v: %w: %s", args, err, output)
	}
	return strings.TrimSpace(string(output)), nil
}

func round(value float64) int {
	if value < 0 {
		return int(value - .5)
	}
	return int(value + .5)
}
