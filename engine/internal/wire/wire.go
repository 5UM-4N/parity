package wire

import (
	"net/http"
	"strings"
)

// Transport speaks cleartext HTTP/2 for gRPC and HTTP/1.1 for everything else.
type Transport struct{ H1, H2C http.RoundTripper }

func New() *Transport {
	h2c := &http.Transport{DisableCompression: true, Protocols: new(http.Protocols)}
	h2c.Protocols.SetUnencryptedHTTP2(true)
	return &Transport{
		H1:  &http.Transport{DisableCompression: true, MaxIdleConnsPerHost: 4},
		H2C: h2c,
	}
}

func IsGRPC(h http.Header) bool {
	return strings.HasPrefix(h.Get("Content-Type"), "application/grpc")
}

func (t *Transport) RoundTrip(r *http.Request) (*http.Response, error) {
	if IsGRPC(r.Header) {
		return t.H2C.RoundTrip(r)
	}
	return t.H1.RoundTrip(r)
}

// ServerProtocols accepts HTTP/1.1 and cleartext HTTP/2, which gRPC clients use.
func ServerProtocols() *http.Protocols {
	p := new(http.Protocols)
	p.SetHTTP1(true)
	p.SetUnencryptedHTTP2(true)
	return p
}

// WithTrailers adds trailers (gRPC's grpc-status, grpc-message) to flattened headers.
func WithTrailers(h map[string]string, t http.Header) map[string]string {
	for k, v := range t {
		h[strings.ToLower(k)] = strings.Join(v, ", ")
	}
	return h
}
