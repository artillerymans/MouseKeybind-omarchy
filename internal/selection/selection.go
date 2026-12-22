package selection

import (
	"fmt"
	"math"
)

type Rect struct{ X, Y, Width, Height float64 }

func (r Rect) Center() (float64, float64) { return r.X + r.Width/2, r.Y + r.Height/2 }

type Hint struct {
	Label string
	Rect  Rect
}

type Session struct {
	Rect   Rect
	Cols   int
	Rows   int
	Alpha  string
	Prefix string
	Hints  []Hint
}

func NewSession(rect Rect, cols, rows int, alphabet string) Session {
	hints := make([]Hint, cols*rows)
	for index := range hints {
		hints[index] = Hint{Label: string(alphabet[index]), Rect: subdivide(rect, index, cols, rows)}
	}
	return Session{Rect: rect, Cols: cols, Rows: rows, Alpha: alphabet, Hints: hints}
}

func (s *Session) Matches() []Hint {
	result := make([]Hint, 0, len(s.Hints))
	for _, hint := range s.Hints {
		if len(s.Prefix) == 0 || len(hint.Label) >= len(s.Prefix) && hint.Label[:len(s.Prefix)] == s.Prefix {
			result = append(result, hint)
		}
	}
	return result
}

func (s *Session) Feed(char byte) (Hint, bool) {
	if !stringsContains(s.Alpha, char) {
		return Hint{}, false
	}
	candidate := s.Prefix + string(char)
	for _, hint := range s.Hints {
		if hint.Label == candidate {
			s.Prefix = ""
			return hint, true
		}
	}
	for _, hint := range s.Hints {
		if len(hint.Label) > len(candidate) && hint.Label[:len(candidate)] == candidate {
			s.Prefix = candidate
			return Hint{}, false
		}
	}
	return Hint{}, false
}

func (s *Session) Backspace() { s.Prefix = s.Prefix[:max(0, len(s.Prefix)-1)] }

type State struct {
	Root             Rect
	Alphabet         string
	Level            int
	Session          Session
	CoarseColumns    int
	CoarseRows       int
	FineColumns      int
	FineRows         int
	LevelHistory     []Session
	PrecisionHistory []Session
	Precision        bool
}

func New(rect Rect, columns, rows int, alphabet string) *State {
	coarseColumns, coarseRows := singleLetterDimensions(columns, rows, alphabet)
	fineColumns, fineRows := singleLetterDimensions(6, 6, alphabet)
	return &State{
		Root:          rect,
		Alphabet:      alphabet,
		Level:         1,
		CoarseColumns: coarseColumns,
		CoarseRows:    coarseRows,
		FineColumns:   fineColumns,
		FineRows:      fineRows,
		Session:       NewSession(rect, coarseColumns, coarseRows, alphabet),
	}
}

func (s *State) Type(char byte, refine bool) (float64, float64, bool) {
	if s.Precision && max(s.Session.Rect.Width, s.Session.Rect.Height) <= 1 {
		return 0, 0, false
	}
	hint, ok := s.Session.Feed(char)
	if !ok {
		return 0, 0, false
	}
	if s.Precision {
		s.PrecisionHistory = append(s.PrecisionHistory, s.Session)
		s.Session = NewSession(hint.Rect, 3, 3, "123456789")
		return 0, 0, false
	}
	if refine && s.Level >= 2 {
		s.Precision = true
		s.PrecisionHistory = append(s.PrecisionHistory, s.Session)
		s.Session = NewSession(hint.Rect, 3, 3, "123456789")
		return 0, 0, false
	}
	if s.Level < 3 {
		s.LevelHistory = append(s.LevelHistory, s.Session)
		s.Level++
		s.Session = NewSession(hint.Rect, s.FineColumns, s.FineRows, s.Alphabet)
		return 0, 0, false
	}
	x, y := hint.Rect.Center()
	return x, y, true
}

func (s *State) Back() {
	if s.Session.Prefix != "" {
		s.Session.Backspace()
		return
	}
	if s.Precision {
		s.Session = s.PrecisionHistory[len(s.PrecisionHistory)-1]
		s.PrecisionHistory = s.PrecisionHistory[:len(s.PrecisionHistory)-1]
		s.Precision = len(s.PrecisionHistory) > 0
		return
	}
	if s.Level > 1 {
		s.Session = s.LevelHistory[len(s.LevelHistory)-1]
		s.LevelHistory = s.LevelHistory[:len(s.LevelHistory)-1]
		s.Level--
	}
}

func singleLetterDimensions(columns, rows int, alphabet string) (int, int) {
	capacity := len(alphabet)
	if columns*rows <= capacity {
		return columns, rows
	}
	ratio := max(float64(columns)/float64(rows), 1/float64(capacity))
	bestColumns, bestRows := 1, 1
	bestScore := math.Inf(1)
	for candidateColumns := 1; candidateColumns <= capacity; candidateColumns++ {
		for candidateRows := 1; candidateRows <= capacity; candidateRows++ {
			area := candidateColumns * candidateRows
			if area > capacity {
				continue
			}
			score := math.Abs(math.Log(float64(candidateColumns)/float64(candidateRows)/ratio)) + .4*float64(capacity-area)/float64(capacity)
			if score < bestScore {
				bestColumns, bestRows, bestScore = candidateColumns, candidateRows, score
			}
		}
	}
	return bestColumns, bestRows
}

func subdivide(rect Rect, index, columns, rows int) Rect {
	width, height := rect.Width/float64(columns), rect.Height/float64(rows)
	return Rect{X: rect.X + float64(index%columns)*width, Y: rect.Y + float64(index/columns)*height, Width: width, Height: height}
}

func stringsContains(value string, char byte) bool {
	for index := range value {
		if value[index] == char {
			return true
		}
	}
	return false
}

func (r Rect) String() string { return fmt.Sprintf("%.2f,%.2f %.2fx%.2f", r.X, r.Y, r.Width, r.Height) }
