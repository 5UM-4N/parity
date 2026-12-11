package main

import (
	"context"
	"flag"
	"fmt"
	"log"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	healthpb "google.golang.org/grpc/health/grpc_health_v1"
	"google.golang.org/grpc/metadata"
)

func main() {
	addr := flag.String("addr", "127.0.0.1:3100", "recorder address")
	sessions := flag.Int("sessions", 3, "sessions to send")
	flag.Parse()

	conn, err := grpc.NewClient(*addr, grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		log.Fatal(err)
	}
	defer conn.Close()
	c := healthpb.NewHealthClient(conn)
	for i := range *sessions {
		ctx := metadata.AppendToOutgoingContext(context.Background(), "x-parity-session", fmt.Sprint("s", i))
		for _, svc := range []string{"", "orders", "missing"} {
			r, err := c.Check(ctx, &healthpb.HealthCheckRequest{Service: svc})
			fmt.Printf("%q -> %v %v\n", svc, r.GetStatus(), err)
		}
	}
}
