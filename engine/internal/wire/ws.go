package wire

import (
	"bytes"
	"crypto/rand"
	"encoding/base64"
	"encoding/binary"
	"io"
	"net/http"
	"strings"
)

// Message is one WebSocket message; binary data is base64.
type Message struct {
	Type string `json:"type"`
	Data string `json:"data"`
}

func IsWebSocket(h map[string]string) bool {
	return strings.EqualFold(h["upgrade"], "websocket")
}

func IsEventStream(h http.Header) bool {
	return strings.HasPrefix(h.Get("Content-Type"), "text/event-stream")
}

// CountEvents counts SSE events (blocks ending in a blank line).
func CountEvents(b []byte) int {
	return bytes.Count(bytes.ReplaceAll(b, []byte("\r\n"), []byte("\n")), []byte("\n\n"))
}

// ParseFrames turns raw frames from one direction into data messages, joining fragments.
func ParseFrames(b []byte) []Message {
	var out []Message
	var buf []byte
	var op byte
	for {
		fin, opcode, payload, rest, ok := readFrame(b)
		if !ok {
			return out
		}
		b = rest
		switch {
		case opcode == 0:
			buf = append(buf, payload...)
		case opcode < 8:
			op, buf = opcode, append([]byte(nil), payload...)
		default:
			continue // close, ping, pong
		}
		if fin {
			out = append(out, message(op, buf))
			buf = nil
		}
	}
}

func message(op byte, data []byte) Message {
	if op == 2 {
		return Message{Type: "binary", Data: base64.StdEncoding.EncodeToString(data)}
	}
	return Message{Type: "text", Data: string(data)}
}

func readFrame(b []byte) (fin bool, op byte, payload, rest []byte, ok bool) {
	if len(b) < 2 {
		return
	}
	fin, op = b[0]&0x80 != 0, b[0]&0x0f
	masked, n, i := b[1]&0x80 != 0, uint64(b[1]&0x7f), 2
	switch n {
	case 126:
		if len(b) < 4 {
			return
		}
		n, i = uint64(binary.BigEndian.Uint16(b[2:])), 4
	case 127:
		if len(b) < 10 {
			return
		}
		n, i = binary.BigEndian.Uint64(b[2:]), 10
	}
	var key []byte
	if masked {
		if len(b) < i+4 {
			return
		}
		key, i = b[i:i+4], i+4
	}
	if uint64(len(b)-i) < n {
		return
	}
	payload = append([]byte(nil), b[i:i+int(n)]...)
	for j := range payload {
		if masked {
			payload[j] ^= key[j%4]
		}
	}
	return fin, op, payload, b[i+int(n):], true
}

// WriteFrame sends one masked client frame.
func WriteFrame(w io.Writer, m Message) error {
	op, data := byte(1), []byte(m.Data)
	switch m.Type {
	case "binary":
		op = 2
		data, _ = base64.StdEncoding.DecodeString(m.Data)
	case "close":
		op, data = 8, []byte{0x03, 0xe8}
	}
	head := []byte{0x80 | op}
	switch n := len(data); {
	case n < 126:
		head = append(head, 0x80|byte(n))
	case n < 1<<16:
		head = append(head, 0x80|126, byte(n>>8), byte(n))
	default:
		head = append(head, 0x80|127)
		head = binary.BigEndian.AppendUint64(head, uint64(n))
	}
	key := make([]byte, 4)
	rand.Read(key)
	masked := make([]byte, len(data))
	for i := range data {
		masked[i] = data[i] ^ key[i%4]
	}
	_, err := w.Write(append(append(head, key...), masked...))
	return err
}
