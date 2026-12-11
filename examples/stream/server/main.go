package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"strings"
	"time"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"
)

var broken bool

// echoes each chat message with a count and a timestamp (noise)
func chat(w http.ResponseWriter, r *http.Request) {
	c, err := websocket.Accept(w, r, nil)
	if err != nil {
		return
	}
	defer c.CloseNow()
	ctx := r.Context()
	for n := 1; ; n++ {
		var msg struct{ Text string }
		if err := wsjson.Read(ctx, c, &msg); err != nil {
			return
		}
		if broken {
			msg.Text = strings.ToUpper(msg.Text)
		}
		out := map[string]any{"echo": msg.Text, "n": n, "at": time.Now().UnixNano()}
		if err := wsjson.Write(ctx, c, out); err != nil {
			return
		}
	}
}

// sends three progress events, then ends
func events(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "text/event-stream")
	for i := 1; i <= 3; i++ {
		total := i * 10
		if broken && i == 3 {
			total = 99
		}
		b, _ := json.Marshal(map[string]int{"step": i, "total": total})
		fmt.Fprintf(w, "event: progress\nid: %d\ndata: %s\n\n", i, b)
		w.(http.Flusher).Flush()
		time.Sleep(20 * time.Millisecond)
	}
}

func main() {
	addr := flag.String("listen", "127.0.0.1:8090", "address")
	flag.BoolVar(&broken, "broken", false, "uppercase echoes and send a wrong last total, like a bad port")
	flag.Parse()
	http.HandleFunc("/chat", chat)
	http.HandleFunc("/events", events)
	log.Fatal(http.ListenAndServe(*addr, nil))
}
