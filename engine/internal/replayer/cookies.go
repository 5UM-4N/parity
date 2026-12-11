package replayer

import (
	"regexp"
	"strings"
)

// Jar keeps the cookies a replayed side set, and swaps them into recorded Cookie headers.
type Jar map[string]string

func (j Jar) Store(setCookie string) {
	for _, line := range strings.Split(setCookie, "\n") {
		kv, _, _ := strings.Cut(line, ";")
		if k, v, ok := strings.Cut(strings.TrimSpace(kv), "="); ok && k != "" {
			j[k] = v
		}
	}
}

func (j Jar) Apply(cookie string) string {
	parts := strings.Split(cookie, ";")
	for i, p := range parts {
		p = strings.TrimSpace(p)
		if k, _, ok := strings.Cut(p, "="); ok {
			if v, has := j[k]; has {
				p = k + "=" + v
			}
		}
		parts[i] = p
	}
	return strings.Join(parts, "; ")
}

var (
	formTag = regexp.MustCompile(`(?i)<(?:input|meta)\b[^>]*>`)
	attr    = regexp.MustCompile(`(?i)\b(name|value|content)\s*=\s*["']([^"']*)["']`)
)

// secretFields finds CSRF-style values in HTML: <input name=csrf value=..>, <meta name=csrf-token content=..>.
func secretFields(body []byte) map[string]string {
	out := map[string]string{}
	for _, tag := range formTag.FindAll(body, -1) {
		var name, val string
		for _, m := range attr.FindAllSubmatch(tag, -1) {
			if strings.EqualFold(string(m[1]), "name") {
				name = string(m[2])
			} else {
				val = string(m[2])
			}
		}
		if secretName(name) {
			out[name] = val
		}
	}
	return out
}

func secretName(k string) bool {
	k = strings.ToLower(k)
	return strings.Contains(k, "csrf") || strings.Contains(k, "xsrf") || tokenKey(k)
}

func cookies(setCookie string) Jar {
	j := Jar{}
	j.Store(setCookie)
	return j
}

// LearnHeaders maps cookie values, CSRF headers and Location ids the replayed side issued.
func (m *Mapper) LearnHeaders(recorded, actual map[string]string) {
	rc, ac := cookies(recorded["set-cookie"]), cookies(actual["set-cookie"])
	for k, v := range rc {
		if w, ok := ac[k]; ok && v != w && len(v) >= minLen {
			m.pairs[v] = w
		}
	}
	for k, v := range recorded {
		w, ok := actual[k]
		if !ok || v == w || k == "set-cookie" {
			continue
		}
		if secretName(k) && len(v) >= minLen || k == "location" && generated(v, w) {
			m.pairs[v] = w
		}
	}
}

func (m *Mapper) learnHTML(recorded, actual []byte) {
	rf, af := secretFields(recorded), secretFields(actual)
	for k, v := range rf {
		if w, ok := af[k]; ok && v != w && len(v) >= minLen {
			m.pairs[v] = w
		}
	}
}
