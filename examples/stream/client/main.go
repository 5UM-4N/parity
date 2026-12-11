package main

import (
	"context"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"
)

func main() {
	addr := flag.String("addr", "127.0.0.1:3100", "recorder address")
	sessions := flag.Int("sessions", 3, "sessions to send")
	flag.Parse()
	ctx := context.Background()
	for i := range *sessions {
		h := http.Header{"X-Parity-Session": {fmt.Sprint("s", i)}}
		c, _, err := websocket.Dial(ctx, "ws://"+*addr+"/chat", &websocket.DialOptions{HTTPHeader: h})
		if err != nil {
			log.Fatal(err)
		}
		for _, text := range []string{"hi", "order 7", "bye"} {
			if err := wsjson.Write(ctx, c, map[string]string{"text": text}); err != nil {
				log.Fatal(err)
			}
			var reply map[string]any
			if err := wsjson.Read(ctx, c, &reply); err != nil {
				log.Fatal(err)
			}
			fmt.Println(reply["echo"], reply["n"])
		}
		c.Close(websocket.StatusNormalClosure, "")

		req, _ := http.NewRequest("GET", "http://"+*addr+"/events", nil)
		req.Header = h
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			log.Fatal(err)
		}
		b, _ := io.ReadAll(resp.Body)
		resp.Body.Close()
		fmt.Printf("%d bytes of events\n", len(b))
	}
}
