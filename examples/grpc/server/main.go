package main

import (
	"flag"
	"log"
	"net"

	"google.golang.org/grpc"
	"google.golang.org/grpc/health"
	healthpb "google.golang.org/grpc/health/grpc_health_v1"
)

func main() {
	addr := flag.String("listen", "127.0.0.1:50051", "address")
	broken := flag.Bool("broken", false, "report orders as NOT_SERVING, like a bad port")
	flag.Parse()

	h := health.NewServer()
	h.SetServingStatus("", healthpb.HealthCheckResponse_SERVING)
	status := healthpb.HealthCheckResponse_SERVING
	if *broken {
		status = healthpb.HealthCheckResponse_NOT_SERVING
	}
	h.SetServingStatus("orders", status)

	lis, err := net.Listen("tcp", *addr)
	if err != nil {
		log.Fatal(err)
	}
	s := grpc.NewServer()
	healthpb.RegisterHealthServer(s, h)
	log.Fatal(s.Serve(lis))
}
