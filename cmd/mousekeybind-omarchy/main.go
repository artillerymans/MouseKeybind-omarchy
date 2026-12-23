package main

import (
	"errors"
	"fmt"
	"log"
	"math"
	"net"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/artillerymans/MouseKeybind-omarchy/internal/desktop"
	"github.com/artillerymans/MouseKeybind-omarchy/internal/pointer"
	"github.com/artillerymans/MouseKeybind-omarchy/internal/selection"
	"github.com/egoist/mygo"
	"github.com/egoist/mygo/ui"
)

const defaultAlphabet = "asdfghjklqwertyuiopzxcvbnm"

type config struct {
	Columns       int
	Rows          int
	Alphabet      string
	FontSize      float32
	IdleTimeout   time.Duration
	ActivationKey string
}

func loadConfig() config {
	result := config{Columns: 24, Rows: 14, Alphabet: defaultAlphabet, FontSize: 80, IdleTimeout: 120 * time.Second, ActivationKey: "Super+B"}
	path, err := os.UserConfigDir()
	if err != nil {
		return result
	}
	data, err := os.ReadFile(filepath.Join(path, "mousekeybind-omarchy", "config.toml"))
	if err != nil {
		return result
	}
	for line := range strings.SplitSeq(string(data), "\n") {
		key, value, ok := strings.Cut(line, "=")
		if !ok {
			continue
		}
		key, value = strings.TrimSpace(key), strings.Trim(strings.TrimSpace(value), "\"")
		switch key {
		case "columns":
			if parsed, err := strconv.Atoi(value); err == nil && parsed > 0 {
				result.Columns = parsed
			}
		case "rows":
			if parsed, err := strconv.Atoi(value); err == nil && parsed > 0 {
				result.Rows = parsed
			}
		case "alphabet":
			if len(value) >= 2 {
				result.Alphabet = value
			}
		case "font_size":
			if parsed, err := strconv.ParseFloat(value, 32); err == nil && parsed >= 4 {
				result.FontSize = float32(parsed)
			}
		case "idle_timeout":
			if parsed, err := strconv.ParseFloat(value, 64); err == nil && parsed >= 0 {
				result.IdleTimeout = time.Duration(parsed * float64(time.Second))
			}
		case "activation_key":
			result.ActivationKey = strings.ReplaceAll(strings.ReplaceAll(value, "SUPER", "Super"), " + ", "+")
		}
	}
	return result
}

func saveActivationKey(value string) error {
	configDir, err := os.UserConfigDir()
	if err != nil {
		return err
	}
	directory := filepath.Join(configDir, "mousekeybind-omarchy")
	if err := os.MkdirAll(directory, 0o755); err != nil {
		return err
	}
	path := filepath.Join(directory, "config.toml")
	current := loadConfig()
	content := fmt.Sprintf("columns = %d\nrows = %d\nalphabet = %q\nfont_size = %.1f\nidle_timeout = %.1f\nactivation_key = %q\n",
		current.Columns, current.Rows, current.Alphabet, current.FontSize, current.IdleTimeout.Seconds(), value)
	return os.WriteFile(path, []byte(content), 0o600)
}

func registerOverlayLayerRule() {
	// Hyprland's alpha handling can otherwise turn a transparent GTK surface
	// into an opaque black layer. The rule is session-local and harmless when
	// the compositor does not support it.
	if _, err := desktop.Eval("hl.layer_rule({ match = { namespace = \"^mousekeybind-omarchy$\" }, blur = false, ignore_alpha = 1 })"); err != nil {
		log.Printf("overlay layer rule: %v", err)
	}
}

func registerActivationBinding(value string) bool {
	executable, err := os.Executable()
	if err != nil {
		log.Printf("activation binding path: %v", err)
		return false
	}
	parts := strings.Split(value, "+")
	for index := range parts {
		parts[index] = strings.ToUpper(strings.TrimSpace(parts[index]))
	}
	value = strings.Join(parts, " + ")
	command := fmt.Sprintf("o.rebind(%q, %q, %q)", value, "MouseKeybind-omarchy", executable+" --activate")
	if _, err := desktop.Eval(command); err != nil {
		// MyGo's portal-backed global shortcut remains available as a fallback.
		// Omarchy installations expose o.rebind, while plain Hyprland sessions
		// may not have that helper loaded.
		log.Printf("Hyprland activation binding: %v", err)
		return false
	}
	return true
}

func requireLayerShell() error {
	for _, path := range []string{
		"/usr/lib/libgtk-layer-shell.so.0",
		"/usr/lib64/libgtk-layer-shell.so.0",
	} {
		if _, err := os.Stat(path); err == nil {
			return nil
		}
	}
	return fmt.Errorf("missing GTK3 layer-shell library; install gtk-layer-shell (for example: sudo pacman -S gtk-layer-shell)")
}

func runtimeDirectory() string {
	candidate := os.Getenv("XDG_RUNTIME_DIR")
	if candidate == "" {
		return os.TempDir()
	}
	testPath := filepath.Join(candidate, ".mousekeybind-omarchy-write-test")
	test, err := os.OpenFile(testPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err == nil {
		_ = test.Close()
		_ = os.Remove(testPath)
		return candidate
	}
	return os.TempDir()
}

func controlSocketPath() string {
	return filepath.Join(runtimeDirectory(), "mousekeybind-omarchy.control")
}

func sendControl(message string) (bool, error) {
	address := &net.UnixAddr{Name: controlSocketPath(), Net: "unixgram"}
	connection, err := net.DialUnix("unixgram", nil, address)
	if err != nil {
		if os.IsNotExist(err) || errors.Is(err, syscall.EPERM) || strings.Contains(err.Error(), "connection refused") {
			return false, nil
		}
		return false, err
	}
	defer connection.Close()
	if _, err := connection.Write([]byte(message)); err != nil {
		return false, err
	}
	_ = connection.SetReadDeadline(time.Now().Add(2 * time.Second))
	response := make([]byte, 16)
	n, err := connection.Read(response)
	if err != nil {
		return false, fmt.Errorf("selector did not confirm control request: %w", err)
	}
	return string(response[:n]) == "ok", nil
}

func startControlServer(selector *selector) (func(), error) {
	path := controlSocketPath()
	if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
		return nil, err
	}
	_ = os.Remove(path)
	connection, err := net.ListenUnixgram("unixgram", &net.UnixAddr{Name: path, Net: "unixgram"})
	if err != nil {
		return nil, err
	}
	if err := os.Chmod(path, 0o600); err != nil {
		connection.Close()
		os.Remove(path)
		return nil, err
	}
	stop := make(chan struct{})
	go func() {
		buffer := make([]byte, 32)
		for {
			_ = connection.SetReadDeadline(time.Now().Add(500 * time.Millisecond))
			n, address, readErr := connection.ReadFromUnix(buffer)
			select {
			case <-stop:
				return
			default:
			}
			if readErr != nil {
				if timeout, ok := readErr.(net.Error); ok && timeout.Timeout() {
					continue
				}
				return
			}
			message := string(buffer[:n])
			mygo.RunOnMain(func() {
				switch message {
				case "activate":
					selector.show()
				case "toggle":
					if selector.window != nil && selector.window.IsVisible() {
						selector.hide()
					} else {
						selector.show()
					}
				case "quit":
					selector.hide()
				}
				_, _ = connection.WriteToUnix([]byte("ok"), address)
			})
		}
	}()
	return func() {
		close(stop)
		_ = connection.Close()
		_ = os.Remove(path)
	}, nil
}

func acquireInstanceLock() (*os.File, error) {
	path := filepath.Join(filepath.Dir(controlSocketPath()), "mousekeybind-omarchy.lock")
	lock, err := os.OpenFile(path, os.O_CREATE|os.O_RDWR, 0o600)
	if err != nil {
		return nil, err
	}
	if err := syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		lock.Close()
		return nil, err
	}
	return lock, nil
}

func runSettings() {
	settings := loadConfig()
	binding := settings.ActivationKey
	var window *mygo.Window
	window = mygo.NewWindow(mygo.WindowOptions{
		Title: "MouseKeybind 设置",
		Width: 720, Height: 520,
		Content: ui.View(func(c *ui.Context) {
			ui.Box(c).Fill().Background(ui.Hex("#e8edf3")).Padding(40).Center().Children(func() {
				ui.Column(c).Width(560).Gap(18).Padding(30).Radius(24).Background(ui.Hex("#f3f6fa")).Children(func() {
					ui.Text(c, "MOUSEKEYBIND / 控制中心").FontSize(12).TextColor(ui.Hex("#6d7b8d"))
					ui.Text(c, "唤起设置").FontSize(34).Bold().TextColor(ui.Hex("#172033"))
					ui.Text(c, "使用 MyGo 原生 UI 配置全局唤起按键").FontSize(14).TextColor(ui.Hex("#6d7b8d"))
					ui.Text(c, "全局唤起键").FontSize(18).Bold().TextColor(ui.Hex("#172033"))
					ui.TextInput(c, &binding).Placeholder("例如 Super+B").FontSize(18).Padding(14).Background(ui.Hex("#e8edf3"))
					ui.Row(c).Gap(12).AlignItems(ui.Center).Children(func() {
						ui.Text(c, "默认按键为 Super+B").FontSize(12).TextColor(ui.Hex("#6d7b8d")).Grow(1)
						ui.Button(c, "保存").OnClick(func() {
							if err := saveActivationKey(binding); err != nil {
								log.Printf("save settings: %v", err)
								return
							}
							registerActivationBinding(binding)
							window.Close()
						})
					})
				})
			})
		}),
	})
	window.Show()
	mygo.App.Run()
}

type selector struct {
	window              *mygo.Window
	state               *selection.State
	monitors            []desktop.Monitor
	monitor             desktop.Monitor
	monitorIndex        int
	config              config
	pointer             *pointer.Pointer
	lastTap             string
	tapTimer            *time.Timer
	idleTimer           *time.Timer
	startedAt           time.Time
	located             bool
	targetX             float64
	targetY             float64
	layerRuleRegistered bool
	arrowStarted        time.Time
	arrowLastEvent      time.Time
	arrowDirectionX     float64
	arrowDirectionY     float64
	arrowOriginX        float64
	arrowOriginY        float64
}

func (s *selector) show() {
	if s.window != nil {
		if s.window.IsVisible() {
			s.hide()
			return
		}
		s.reset()
		s.window.Show()
		s.window.Focus()
		s.armTimeout()
		return
	}
	_, _, logicalWidth, logicalHeight := desktop.LogicalRect(s.monitor)
	if !s.layerRuleRegistered {
		registerOverlayLayerRule()
		s.layerRuleRegistered = true
	}
	// MyGo's GL path can expose an opaque framebuffer on some GTK/driver
	// combinations. Cairo keeps the alpha channel of the native layer surface
	// deterministic for this overlay.
	_ = os.Setenv("MYGO_GPU", "0")
	s.window = mygo.NewWindow(mygo.WindowOptions{
		Title:       "MouseKeybind-omarchy",
		X:           s.monitor.X,
		Y:           s.monitor.Y,
		Width:       int(logicalWidth),
		Height:      int(logicalHeight),
		Frameless:   true,
		Panel:       true,
		Transparent: true,
		AlwaysOnTop: true,
		SkipTaskbar: true,
		Content:     ui.View(s.view),
	})
	s.window.SetBounds(mygo.Rectangle{
		X: s.monitor.X, Y: s.monitor.Y,
		Width: int(logicalWidth), Height: int(logicalHeight),
	})
	s.window.Show()
	if !desktop.ConfigureOverlayLayer("MouseKeybind-omarchy") {
		log.Printf("overlay layer: could not configure all output anchors")
	}
	// Reapply the monitor bounds after the layer is mapped so the selector
	// includes the compositor's top panel area as well.
	s.window.SetBounds(mygo.Rectangle{
		X: s.monitor.X, Y: s.monitor.Y,
		Width: int(logicalWidth), Height: int(logicalHeight),
	})
	s.window.Focus()
	// The selector is a keyboard layer, but it must not block the application
	// underneath from receiving the eventual virtual-pointer click.
	s.window.SetInputRegion([]mygo.Rectangle{})
	s.armTimeout()
}

func (s *selector) hide() {
	if s.window != nil {
		s.window.Hide()
	}
	if s.tapTimer != nil {
		s.tapTimer.Stop()
		s.tapTimer = nil
	}
	if s.idleTimer != nil {
		s.idleTimer.Stop()
		s.idleTimer = nil
	}
	s.lastTap = ""
	s.arrowStarted = time.Time{}
	s.arrowLastEvent = time.Time{}
}

func (s *selector) armTimeout() {
	if s.idleTimer != nil {
		s.idleTimer.Stop()
	}
	if s.config.IdleTimeout <= 0 {
		return
	}
	s.idleTimer = time.AfterFunc(s.config.IdleTimeout, func() {
		mygo.RunOnMain(s.hide)
	})
}

func (s *selector) reset() {
	x, y, width, height := desktop.LogicalRect(s.monitor)
	s.state = selection.New(selection.Rect{X: x, Y: y, Width: width, Height: height}, s.config.Columns, s.config.Rows, s.config.Alphabet)
	s.startedAt = time.Now()
	s.located = false
	s.arrowStarted = time.Time{}
	s.arrowLastEvent = time.Time{}
}

func (s *selector) view(c *ui.Context) {
	c.Root().Background(ui.Transparent)
	c.OnWindowShortcut(0, ui.KeyEscape, s.hide)
	for key, letter := range keyMap {
		letter, key := letter, key
		if letter == 'j' || letter == 'k' || letter == 'l' {
			c.OnWindowShortcut(0, key, func() { s.handleClickKey(letter) })
		} else {
			c.OnWindowShortcut(0, key, func() { s.typeLetter(letter, false) })
		}
		c.OnWindowShortcut(ui.Shift, key, func() { s.typeLetter(letter, true) })
	}
	for key, digit := range digitMap {
		key, digit := key, digit
		c.OnWindowShortcut(0, key, func() { s.typeDigit(digit) })
	}
	c.OnWindowShortcut(0, ui.KeyBackspace, s.back)
	c.OnWindowShortcut(0, ui.KeyEnter, s.confirmPrecision)
	c.OnWindowShortcut(0, ui.KeyLeft, func() { s.nudge(-1, 0) })
	c.OnWindowShortcut(0, ui.KeyRight, func() { s.nudge(1, 0) })
	c.OnWindowShortcut(0, ui.KeyUp, func() { s.nudge(0, -1) })
	c.OnWindowShortcut(0, ui.KeyDown, func() { s.nudge(0, 1) })
	c.OnWindowShortcut(0, ui.KeyTab, func() { s.switchMonitor(1) })
	c.OnWindowShortcut(ui.Shift, ui.KeyTab, func() { s.switchMonitor(-1) })
	ui.Box(c).Fill().Background(ui.Transparent).Draw(func(p *ui.Painter, r ui.Rect) { s.draw(p, r) })
}

func (s *selector) switchMonitor(delta int) {
	if len(s.monitors) < 2 {
		return
	}
	s.monitorIndex = (s.monitorIndex + delta + len(s.monitors)) % len(s.monitors)
	s.monitor = s.monitors[s.monitorIndex]
	s.reset()
	if s.window != nil {
		s.window.Close()
		s.window = nil
	}
	s.show()
}

func (s *selector) draw(p *ui.Painter, area ui.Rect) {
	if s.state == nil {
		return
	}
	for hintIndex, hint := range s.state.Session.Matches() {
		x := float32(hint.Rect.X - float64(s.monitor.X))
		y := float32(hint.Rect.Y - float64(s.monitor.Y))
		w, h := float32(hint.Rect.Width), float32(hint.Rect.Height)
		cell := ui.Rect{X: x, Y: y, W: w, H: h}
		if s.state.Level == 1 && !s.state.Precision {
			// Keep the coarse grid readable over bright and dark desktop content.
			// The dark outer stroke separates cells, while the colored inner stroke
			// keeps each frame visible without filling the transparent overlay.
			p.Stroke(cell, ui.RGBA(8, 15, 28, .84), 0, 3)
			if w > 4 && h > 4 {
				p.Stroke(ui.Rect{X: x + 1, Y: y + 1, W: w - 2, H: h - 2}, ui.RGBA(34, 211, 238, .82), 0, 1.4)
			}
		} else {
			p.Stroke(ui.Rect{X: x, Y: y, W: w, H: h}, ui.RGBA(34, 211, 238, .58), 0, 1.2)
		}
		if s.state.Level == 1 && !s.state.Precision {
			drawLevelTwoPreview(p, s.state, hint, s.monitor)
		}
		size := labelFontSize(s.state.Level)
		textX, textY := x+w/2-size/3, y+h/2-size/2
		if s.state.Level == 1 {
			drawBoldLabel(p, textX, textY, strings.ToUpper(hint.Label), size, levelOneLabelColor(hintIndex))
		} else {
			p.Text(textX, textY, strings.ToUpper(hint.Label), size, ui.RGB(248, 250, 252))
		}
	}
	if s.state.Level > 1 || s.state.Precision {
		p.Stroke(ui.Rect{X: 0, Y: 0, W: area.W, H: area.H}, ui.RGBA(34, 211, 238, .58), 0, 1.2)
	}
	if s.located {
		x := float32(s.targetX - float64(s.monitor.X))
		y := float32(s.targetY - float64(s.monitor.Y))
		p.Stroke(ui.Rect{X: x - 9, Y: y - 9, W: 18, H: 18}, ui.RGB(23, 32, 51), 9, 4)
		p.Stroke(ui.Rect{X: x - 9, Y: y - 9, W: 18, H: 18}, ui.RGB(251, 191, 36), 9, 2)
		p.Fill(ui.Rect{X: x - 2, Y: y - 2, W: 4, H: 4}, ui.RGB(251, 191, 36), 2)
	}
}

// drawLevelTwoPreview shows the exact subregions that will be used after the
// surrounding level-one hint is selected. The preview labels are fitted to
// their cells so all of them remain visible beside the large level-one label.
func drawLevelTwoPreview(p *ui.Painter, state *selection.State, hint selection.Hint, monitor desktop.Monitor) {
	preview := selection.NewSession(hint.Rect, state.FineColumns, state.FineRows, state.Alphabet)
	for _, subHint := range preview.Hints {
		x := float32(subHint.Rect.X - float64(monitor.X))
		y := float32(subHint.Rect.Y - float64(monitor.Y))
		w := float32(subHint.Rect.Width)
		h := float32(subHint.Rect.Height)
		p.Stroke(ui.Rect{X: x, Y: y, W: w, H: h}, ui.RGBA(34, 211, 238, .38), 0, 1)

		size := float32(math.Min(float64(labelFontSize(2)), math.Min(float64(w), float64(h))*0.9))
		textX, textY := x+w/2-size/3, y+h/2-size/2
		p.Text(textX-0.55, textY, strings.ToUpper(subHint.Label), size, ui.RGBA(8, 15, 28, .9))
		p.Text(textX+0.55, textY, strings.ToUpper(subHint.Label), size, ui.RGBA(8, 15, 28, .9))
		p.Text(textX, textY, strings.ToUpper(subHint.Label), size, ui.RGBA(248, 250, 252, .82))
	}
}

// labelFontSize keeps the three selection levels independent. Adjusting one
// branch does not change the size used by the other levels.
func labelFontSize(level int) float32 {
	switch level {
	case 1:
		return 106.4
	case 2:
		return 40
	case 3:
		return 15
	default:
		return 15
	}
}

var levelOneLabelPalette = [...]ui.Color{
	ui.RGB(251, 191, 36),  // amber
	ui.RGB(34, 211, 238),  // cyan
	ui.RGB(52, 211, 153),  // emerald
	ui.RGB(167, 139, 250), // violet
	ui.RGB(251, 113, 133), // rose
	ui.RGB(251, 146, 60),  // orange
	ui.RGB(163, 230, 53),  // lime
	ui.RGB(56, 189, 248),  // sky
	ui.RGB(244, 114, 182), // pink
	ui.RGB(45, 212, 191),  // teal
	ui.RGB(192, 132, 252), // purple
	ui.RGB(250, 204, 21),  // yellow
}

func levelOneLabelColor(index int) ui.Color {
	return levelOneLabelPalette[index%len(levelOneLabelPalette)]
}

func drawBoldLabel(p *ui.Painter, x, y float32, label string, size float32, color ui.Color) {
	// A dark outline preserves contrast over both bright and dark desktop content.
	outline := ui.RGBA(3, 7, 18, .95)
	for _, offset := range [][2]float32{
		{-1.1, 0}, {1.1, 0}, {0, -1.1}, {0, 1.1},
		{-0.8, -0.8}, {0.8, -0.8}, {-0.8, 0.8}, {0.8, 0.8},
	} {
		p.Text(x+offset[0], y+offset[1], label, size, outline)
	}
	p.Text(x, y, label, size, color)
}

func (s *selector) typeLetter(letter byte, refine bool) {
	s.armTimeout()
	if s.located {
		if !refine && (letter == 'q' || letter == 'p') {
			s.hide()
			return
		}
		if letter == 'f' && !refine {
			s.reset()
			s.window.Invalidate()
		}
		return
	}
	x, y, located := s.state.Type(letter, refine)
	if !located {
		s.window.Invalidate()
		return
	}
	if err := desktop.MoveTo(x, y); err != nil {
		log.Printf("move cursor: %v", err)
		return
	}
	s.targetX, s.targetY, s.located = x, y, true
	s.window.Invalidate()
}

func (s *selector) typeDigit(digit byte) {
	s.armTimeout()
	if s.located || !s.state.Precision {
		return
	}
	x, y, located := s.state.Type(digit, false)
	if located {
		s.targetX, s.targetY = x, y
	}
	s.window.Invalidate()
}

func (s *selector) confirmPrecision() {
	s.armTimeout()
	if s.located || !s.state.Precision {
		return
	}
	x, y := s.state.Session.Rect.Center()
	if err := desktop.MoveTo(x, y); err != nil {
		log.Printf("move cursor: %v", err)
		return
	}
	s.targetX, s.targetY, s.located = x, y, true
	s.window.Invalidate()
}

func (s *selector) back() {
	s.armTimeout()
	s.state.Back()
	s.window.Invalidate()
}

func (s *selector) handleClickKey(letter byte) {
	if s.located {
		button := map[byte]string{'j': "left", 'k': "middle", 'l': "right"}[letter]
		s.queueClick(button)
		return
	}
	s.typeLetter(letter, false)
}

func (s *selector) nudge(dx, dy float64) {
	s.armTimeout()
	if !s.located {
		return
	}
	now := time.Now()
	if s.arrowStarted.IsZero() || now.Sub(s.arrowLastEvent) > 220*time.Millisecond ||
		s.arrowDirectionX != dx || s.arrowDirectionY != dy {
		s.arrowStarted = now
		s.arrowOriginX, s.arrowOriginY = math.Round(s.targetX), math.Round(s.targetY)
		s.arrowDirectionX, s.arrowDirectionY = dx, dy
	}
	s.arrowLastEvent = now
	elapsed := now.Sub(s.arrowStarted).Seconds()
	distance := math.Max(1, math.Round(20*elapsed+120*elapsed*elapsed))
	x := s.arrowOriginX + dx*distance
	y := s.arrowOriginY + dy*distance
	monitorX, monitorY, monitorWidth, monitorHeight := desktop.LogicalRect(s.monitor)
	x = math.Min(math.Max(x, monitorX), monitorX+monitorWidth-1)
	y = math.Min(math.Max(y, monitorY), monitorY+monitorHeight-1)
	if err := desktop.MoveTo(x, y); err != nil {
		log.Printf("nudge cursor: %v", err)
		return
	}
	s.targetX, s.targetY = x, y
}

func (s *selector) queueClick(button string) {
	s.armTimeout()
	if !s.located || s.startedAt.IsZero() {
		return
	}
	if s.lastTap == button {
		if s.tapTimer != nil {
			s.tapTimer.Stop()
		}
		s.lastTap = ""
		s.click(button, 2)
		return
	}
	s.lastTap = button
	s.tapTimer = time.AfterFunc(300*time.Millisecond, func() {
		mygo.RunOnMain(func() {
			if s.lastTap == button {
				s.lastTap = ""
				s.click(button, 1)
			}
		})
	})
}

func (s *selector) click(button string, count int) {
	x, y := s.targetX, s.targetY
	if err := desktop.MoveTo(x, y); err != nil {
		log.Printf("move cursor: %v", err)
		return
	}
	if s.pointer == nil {
		var err error
		s.pointer, err = pointer.Open()
		if err != nil {
			log.Printf("open virtual pointer: %v", err)
			return
		}
	}
	// Layer-shell keyboard focus can otherwise keep the destination window from
	// seeing the virtual pointer event. Let the pointer pass through while the
	// event pair is delivered, then restore the keyboard layer immediately.
	s.window.SetIgnoreMouseEvents(true)
	defer s.window.SetIgnoreMouseEvents(false)
	for range count {
		if err := s.pointer.Button(button, true); err != nil {
			log.Printf("click: %v", err)
			return
		}
		if err := s.pointer.Sync(); err != nil {
			log.Printf("sync press: %v", err)
			return
		}
		if err := s.pointer.Button(button, false); err != nil {
			log.Printf("release click: %v", err)
			return
		}
		if err := s.pointer.Sync(); err != nil {
			log.Printf("sync release: %v", err)
			return
		}
	}
	s.hide()
}

var keyMap = map[ui.Key]byte{
	ui.KeyA: 'a', ui.KeyB: 'b', ui.KeyC: 'c', ui.KeyD: 'd', ui.KeyE: 'e', ui.KeyF: 'f', ui.KeyG: 'g',
	ui.KeyH: 'h', ui.KeyI: 'i', ui.KeyJ: 'j', ui.KeyK: 'k', ui.KeyL: 'l', ui.KeyM: 'm', ui.KeyN: 'n',
	ui.KeyO: 'o', ui.KeyP: 'p', ui.KeyQ: 'q', ui.KeyR: 'r', ui.KeyS: 's', ui.KeyT: 't', ui.KeyU: 'u',
	ui.KeyV: 'v', ui.KeyW: 'w', ui.KeyX: 'x', ui.KeyY: 'y', ui.KeyZ: 'z',
}

var digitMap = map[ui.Key]byte{
	ui.Key1: '1', ui.Key2: '2', ui.Key3: '3', ui.Key4: '4', ui.Key5: '5',
	ui.Key6: '6', ui.Key7: '7', ui.Key8: '8', ui.Key9: '9',
}

func main() {
	monitorName := ""
	timeoutOverride := -1.0
	activate := false
	quit := false
	for index := 1; index < len(os.Args); index++ {
		argument := os.Args[index]
		if argument == "--help" || argument == "-h" {
			fmt.Println("mousekeybind-omarchy [--settings|--doctor|--activate|--quit|--monitor NAME|--timeout SECONDS]")
			return
		}
		if argument == "--settings" {
			runSettings()
			return
		}
		if argument == "--activate" {
			activate = true
		}
		if argument == "--quit" {
			quit = true
		}
		if argument == "--version" {
			fmt.Println("0.1.0")
			return
		}
		if argument == "--doctor" {
			monitors, monitorErr := desktop.Monitors()
			if monitorErr != nil || len(monitors) == 0 {
				log.Printf("Hyprland IPC: %v", monitorErr)
				os.Exit(1)
			}
			device, pointerErr := pointer.Open()
			if pointerErr != nil {
				log.Printf("Wayland virtual-pointer: %v", pointerErr)
				os.Exit(1)
			}
			device.Close()
			fmt.Println("OK: MyGo native UI / Hyprland IPC / Wayland virtual-pointer")
			return
		}
		if argument == "--monitor" && index+1 < len(os.Args) {
			monitorName = os.Args[index+1]
			index++
		}
		if argument == "--timeout" && index+1 < len(os.Args) {
			if parsed, parseErr := strconv.ParseFloat(os.Args[index+1], 64); parseErr == nil && parsed > 0 {
				timeoutOverride = parsed
			}
			index++
		}
	}
	if activate || quit {
		if handled, controlErr := sendControl(map[bool]string{true: "activate", false: "quit"}[activate]); controlErr != nil {
			log.Print(controlErr)
		} else if handled || quit {
			return
		}
	}
	if !activate && !quit {
		if handled, controlErr := sendControl("toggle"); controlErr == nil && handled {
			return
		}
	}
	lock, lockErr := acquireInstanceLock()
	if lockErr != nil {
		if quit {
			return
		}
		log.Fatalf("cannot acquire selector instance lock: %v", lockErr)
	}
	defer lock.Close()
	if layerErr := requireLayerShell(); layerErr != nil {
		log.Fatal(layerErr)
	}
	monitors, err := desktop.Monitors()
	if err != nil || len(monitors) == 0 {
		log.Fatal(err)
	}
	cfg := loadConfig()
	usingHyprlandBinding := registerActivationBinding(cfg.ActivationKey)
	if timeoutOverride >= 0 {
		cfg.IdleTimeout = time.Duration(timeoutOverride * float64(time.Second))
	}
	monitorIndex := 0
	for index, candidate := range monitors {
		if candidate.Focused {
			monitorIndex = index
			break
		}
	}
	if monitorName != "" {
		for index, candidate := range monitors {
			if candidate.Name == monitorName {
				monitorIndex = index
				break
			}
		}
	}
	s := &selector{monitors: monitors, monitor: monitors[monitorIndex], monitorIndex: monitorIndex, config: cfg}
	s.reset()
	cleanupControl, controlErr := startControlServer(s)
	if controlErr != nil {
		log.Printf("control socket: %v", controlErr)
	} else {
		defer cleanupControl()
	}
	mygo.App.WhenReady(func() {
		if !usingHyprlandBinding {
			if err := mygo.GlobalShortcut.Register(cfg.ActivationKey, s.show); err != nil {
				log.Printf("register global shortcut %q: %v", cfg.ActivationKey, err)
			}
		}
		// A direct launch keeps the original on-demand behavior and opens the
		// selector immediately. A --activate launch follows the same path when
		// no resident process was available to receive the control request.
		s.show()
	})
	if err := mygo.App.Run(); err != nil {
		log.Fatal(fmt.Errorf("MyGo: %w", err))
	}
}
