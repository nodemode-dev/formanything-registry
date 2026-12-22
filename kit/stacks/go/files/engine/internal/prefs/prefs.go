package prefs

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"sync"
	"unicode/utf8"

	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/userfile"
)

const (
	fileName = "preferences.json"
	keysMax  = 200
	textMax  = 2000
)

var keyShape = regexp.MustCompile(`^[a-z][A-Za-z0-9.]{0,63}$`)

var (
	ErrName  = errors.New("A preference's name is a letter followed by letters, digits and dots, 64 at most.")
	ErrValue = fmt.Errorf("A preference is a yes or no, a number, or a text of at most %d characters.", textMax)
	ErrFull  = fmt.Errorf("There is room for %d preferences.", keysMax)
)

func Misfit(err error) bool {
	return errors.Is(err, ErrName) || errors.Is(err, ErrValue) || errors.Is(err, ErrFull)
}

type Store struct {
	mu      sync.Mutex
	path    string
	publish func(any)
}

func New(folder string, publish func(any)) *Store {
	return &Store{path: filepath.Join(folder, fileName), publish: publish}
}

func (s *Store) read() map[string]any {
	found := map[string]any{}
	if raw, err := os.ReadFile(s.path); err == nil && json.Unmarshal(raw, &found) == nil && found != nil {
		return found
	}
	return map[string]any{}
}

func (s *Store) All() map[string]any {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.read()
}

func fits(value any) bool {
	switch v := value.(type) {
	case nil, bool, float64:
		return true
	case string:
		return utf8.RuneCountInString(v) <= textMax
	}
	return false
}

func (s *Store) Merge(given map[string]any) (map[string]any, error) {
	for name, value := range given {
		if !keyShape.MatchString(name) {
			return nil, ErrName
		}
		if !fits(value) {
			return nil, ErrValue
		}
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	values, changed := s.read(), map[string]any{}
	for name, value := range given {
		had, ok := values[name]
		switch {
		case value == nil && ok:
			delete(values, name)
			changed[name] = nil
		case value != nil && (!ok || !reflect.DeepEqual(had, value)):
			values[name] = value
			changed[name] = value
		}
	}
	if len(changed) == 0 {
		return values, nil
	}
	if len(values) > keysMax {
		return nil, ErrFull
	}
	if err := userfile.Write(s.path, []byte(jsonx.Pretty(values)+"\n")); err != nil {
		return nil, err
	}
	s.publish(map[string]any{"type": "preferences", "values": changed})
	return values, nil
}
