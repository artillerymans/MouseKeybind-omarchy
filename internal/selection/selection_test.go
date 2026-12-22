package selection

import "testing"

func TestThreeLetterSelectionUsesOneLetterAtEachLevel(t *testing.T) {
	state := New(Rect{Width: 1920, Height: 1080}, 24, 14, "asdfghjklqwertyuiopzxcvbnm")
	if state.Level != 1 || len(state.Session.Hints) == 0 {
		t.Fatalf("initial selection = level %d with %d hints", state.Level, len(state.Session.Hints))
	}
	first := state.Session.Hints[0]
	if len(first.Label) != 1 {
		t.Fatalf("first-level label %q is not one character", first.Label)
	}
	state.Type(first.Label[0], false)
	if state.Level != 2 {
		t.Fatalf("after first letter level = %d, want 2", state.Level)
	}
	second := state.Session.Hints[0]
	state.Type(second.Label[0], false)
	if state.Level != 3 {
		t.Fatalf("after second letter level = %d, want 3", state.Level)
	}
	third := state.Session.Hints[0]
	if _, _, located := state.Type(third.Label[0], false); !located {
		t.Fatal("third letter did not locate a point")
	}
}

func TestBackRestoresSelectionLevels(t *testing.T) {
	state := New(Rect{Width: 1200, Height: 800}, 24, 14, "asdfghjklqwertyuiopzxcvbnm")
	state.Type('a', false)
	state.Type('a', false)
	state.Back()
	if state.Level != 2 {
		t.Fatalf("first back level = %d, want 2", state.Level)
	}
	state.Back()
	if state.Level != 1 {
		t.Fatalf("second back level = %d, want 1", state.Level)
	}
}
