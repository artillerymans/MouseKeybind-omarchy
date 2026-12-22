package main

import (
	"fmt"
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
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
	result := config{Columns: 24, Rows: 14, Alphabet: defaultAlphabet, FontSize: 14, IdleTimeout: 120 * time.Second, ActivationKey: "Super+B"}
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
	window    *mygo.Window
	state     *selection.State
	monitor   desktop.Monitor
	config    config
	pointer   *pointer.Pointer
	lastTap   string
	tapTimer  *time.Timer
	idleTimer *time.Timer
	startedAt time.Time
	located   bool
	targetX   float64
	targetY   float64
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
	width, height := s.monitor.Width, s.monitor.Height
	if s.monitor.Transform%2 != 0 {
		width, height = height, width
	}
	s.window = mygo.NewWindow(mygo.WindowOptions{
		Title:           "MouseKeybind-omarchy",
		X:               s.monitor.X,
		Y:               s.monitor.Y,
		Width:           width,
		Height:          height,
		Frameless:       true,
		Transparent:     true,
		BackgroundColor: "#00000000",
		AlwaysOnTop:     true,
		FullScreen:      true,
		SkipTaskbar:     true,
		Content:         ui.View(s.view),
	})
	s.window.OnShow(func() {
		s.window.SetFullScreen(true)
		go func() {
			time.Sleep(120 * time.Millisecond)
			if output, err := exec.Command("hyprctl", "dispatch", "fullscreen", "1").CombinedOutput(); err != nil {
				log.Printf("force fullscreen: %v: %s", err, output)
			}
		}()
	})
	s.window.Show()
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
	s.state = selection.New(selection.Rect{X: float64(s.monitor.X), Y: float64(s.monitor.Y), Width: float64(s.monitor.Width), Height: float64(s.monitor.Height)}, s.config.Columns, s.config.Rows, s.config.Alphabet)
	s.startedAt = time.Now()
	s.located = false
}

func (s *selector) view(c *ui.Context) {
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
	c.OnWindowShortcut(0, ui.KeyBackspace, s.back)
	c.OnWindowShortcut(0, ui.KeyQ, s.hide)
	c.OnWindowShortcut(0, ui.KeyP, s.hide)
	c.OnWindowShortcut(0, ui.KeyLeft, func() { s.nudge(-1, 0) })
	c.OnWindowShortcut(0, ui.KeyRight, func() { s.nudge(1, 0) })
	c.OnWindowShortcut(0, ui.KeyUp, func() { s.nudge(0, -1) })
	c.OnWindowShortcut(0, ui.KeyDown, func() { s.nudge(0, 1) })
	ui.Box(c).Fill().Background(ui.Transparent).Draw(func(p *ui.Painter, r ui.Rect) { s.draw(p, r) })
}

func (s *selector) draw(p *ui.Painter, area ui.Rect) {
	if s.state == nil {
		return
	}
	if s.state.Level == 1 && !s.state.Precision {
		p.Fill(area, ui.RGBA(12, 18, 32, .14), 0)
	}
	for _, hint := range s.state.Session.Matches() {
		x := float32(hint.Rect.X - float64(s.monitor.X))
		y := float32(hint.Rect.Y - float64(s.monitor.Y))
		w, h := float32(hint.Rect.Width), float32(hint.Rect.Height)
		if s.state.Level > 1 || s.state.Precision {
			p.Stroke(ui.Rect{X: x, Y: y, W: w, H: h}, ui.RGBA(170, 190, 215, .35), 0, 1)
		}
		size := s.config.FontSize * map[int]float32{1: 1.33, 2: 1, 3: .75}[s.state.Level]
		p.Text(x+w/2-size/3, y+h/2-size/2, strings.ToUpper(hint.Label), size, ui.RGB(248, 250, 252))
	}
	if s.state.Level > 1 || s.state.Precision {
		p.Stroke(ui.Rect{X: 0, Y: 0, W: area.W, H: area.H}, ui.RGBA(56, 189, 248, .35), 0, 1)
	}
}

func (s *selector) typeLetter(letter byte, refine bool) {
	s.armTimeout()
	if s.located {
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
	s.targetX += dx
	s.targetY += dy
	if err := desktop.MoveTo(s.targetX, s.targetY); err != nil {
		log.Printf("nudge cursor: %v", err)
		return
	}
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
	for range count {
		if err := s.pointer.Button(button, true); err != nil {
			log.Printf("click: %v", err)
			return
		}
		if err := s.pointer.Button(button, false); err != nil {
			log.Printf("release click: %v", err)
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

func main() {
	monitorName := ""
	timeoutOverride := -1.0
	for index := 1; index < len(os.Args); index++ {
		argument := os.Args[index]
		if argument == "--help" || argument == "-h" {
			fmt.Println("mousekeybind-omarchy [--settings|--doctor|--monitor NAME|--timeout SECONDS]")
			return
		}
		if argument == "--settings" {
			runSettings()
			return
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
	monitors, err := desktop.Monitors()
	if err != nil || len(monitors) == 0 {
		log.Fatal(err)
	}
	cfg := loadConfig()
	if timeoutOverride >= 0 {
		cfg.IdleTimeout = time.Duration(timeoutOverride * float64(time.Second))
	}
	monitor := monitors[0]
	if monitorName != "" {
		for _, candidate := range monitors {
			if candidate.Name == monitorName {
				monitor = candidate
				break
			}
		}
	}
	s := &selector{monitor: monitor, config: cfg}
	s.reset()
	mygo.App.WhenReady(func() {
		if err := mygo.GlobalShortcut.Register(cfg.ActivationKey, s.show); err != nil {
			log.Printf("register global shortcut %q: %v", cfg.ActivationKey, err)
		}
		s.show()
	})
	if err := mygo.App.Run(); err != nil {
		log.Fatal(fmt.Errorf("MyGo: %w", err))
	}
}
