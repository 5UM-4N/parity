package replayer

import (
	"encoding/json"
	"sort"
	"strings"
)

// minLen avoids rewriting short common strings like "ok" or "true".
const minLen = 6

// Mapper rewrites recorded values (tokens, ids) to the ones the replayed service issued.
type Mapper struct {
	pairs map[string]string
}

func NewMapper() *Mapper { return &Mapper{pairs: map[string]string{}} }

func (m *Mapper) Learn(recorded, actual []byte) {
	var a, b any
	if json.Unmarshal(recorded, &a) != nil || json.Unmarshal(actual, &b) != nil {
		m.learnHTML(recorded, actual)
		return
	}
	m.walk(a, b, "")
}

func (m *Mapper) walk(a, b any, key string) {
	switch av := a.(type) {
	case map[string]any:
		bv, ok := b.(map[string]any)
		if !ok {
			return
		}
		for k, x := range av {
			if y, ok := bv[k]; ok {
				m.walk(x, y, k)
			}
		}
	case []any:
		bv, ok := b.([]any)
		if !ok {
			return
		}
		for i := 0; i < len(av) && i < len(bv); i++ {
			m.walk(av[i], bv[i], key)
		}
	case string:
		bv, ok := b.(string)
		if ok && av != bv && (generated(av, bv) || tokenKey(key) && len(av) >= minLen) {
			m.pairs[av] = bv
		}
	}
}

// generated reports whether a/b look like issued values (tokens, ids), not content.
// Content such as tag names may differ only because the new side is wrong; mapping
// those would corrupt later requests.
func generated(a, b string) bool {
	if len(a) < minLen {
		return false
	}
	if tokenLike(a) && tokenLike(b) {
		return true
	}
	return digitMask(a) == digitMask(b)
}

// tokenKey catches short issued tokens (e.g. Gotify's 15 chars) by their field name.
func tokenKey(k string) bool { return strings.Contains(strings.ToLower(k), "token") }

func tokenLike(s string) bool {
	if len(s) < 20 || strings.ContainsAny(s, " \t\n") {
		return false
	}
	return strings.ContainsAny(s, "0123456789") &&
		strings.IndexFunc(s, func(r rune) bool { return r >= 'A' && r <= 'z' }) >= 0
}

func digitMask(s string) string {
	return strings.Map(func(r rune) rune {
		if r >= '0' && r <= '9' {
			return '9'
		}
		return r
	}, s)
}

func (m *Mapper) Apply(s string) string {
	if len(m.pairs) == 0 || s == "" {
		return s
	}
	keys := make([]string, 0, len(m.pairs))
	for k := range m.pairs {
		if strings.Contains(s, k) {
			keys = append(keys, k)
		}
	}
	// longest first so a token is not broken by a shorter overlapping value
	sort.Slice(keys, func(i, j int) bool { return len(keys[i]) > len(keys[j]) })
	for _, k := range keys {
		s = strings.ReplaceAll(s, k, m.pairs[k])
	}
	return s
}

func (m *Mapper) Len() int { return len(m.pairs) }
