package gateway

import (
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestJWTAuthPublicPathsRequireExactMatch(t *testing.T) {
	publicPaths := []string{
		"/healthz",
		"/readyz",
		"/api/v1/auth/login",
		"/api/v1/auth/register",
		"/api/v1/auth/refresh",
	}

	tests := []struct {
		name       string
		path       string
		wantStatus int
	}{
		{"health is public", "/healthz", http.StatusNoContent},
		{"readiness is public", "/readyz", http.StatusNoContent},
		{"login is public", "/api/v1/auth/login", http.StatusNoContent},
		{"register is public", "/api/v1/auth/register", http.StatusNoContent},
		{"refresh is public", "/api/v1/auth/refresh", http.StatusNoContent},
		{"login suffix is protected", "/api/v1/auth/login-extra", http.StatusUnauthorized},
		{"register suffix is protected", "/api/v1/auth/register-extra", http.StatusUnauthorized},
		{"nested login is protected", "/api/v1/auth/login/extra", http.StatusUnauthorized},
		{"logout is protected", "/api/v1/auth/logout", http.StatusUnauthorized},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			next := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				w.WriteHeader(http.StatusNoContent)
			})

			handler := jwtAuth("test-secret", publicPaths)(next)
			req := httptest.NewRequest(http.MethodGet, tt.path, nil)
			rec := httptest.NewRecorder()

			handler.ServeHTTP(rec, req)

			if rec.Code != tt.wantStatus {
				t.Fatalf("got status %d, want %d", rec.Code, tt.wantStatus)
			}
		})
	}
}

func TestClientIPIgnoresForwardedHeaders(t *testing.T) {
	tests := []struct {
		name       string
		remoteAddr string
		forwarded  string
		want       string
	}{
		{
			name:       "ignores forged forwarded IP",
			remoteAddr: "203.0.113.10:54321",
			forwarded:  "198.51.100.99",
			want:       "203.0.113.10",
		},
		{
			name:       "ignores multiple forwarded IPs",
			remoteAddr: "203.0.113.20:12345",
			forwarded:  "198.51.100.1, 198.51.100.2",
			want:       "203.0.113.20",
		},
		{
			name:       "supports IPv6 remote address",
			remoteAddr: "[2001:db8::1]:54321",
			forwarded:  "198.51.100.99",
			want:       "2001:db8::1",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			req := httptest.NewRequest(http.MethodGet, "/", nil)
			req.RemoteAddr = tt.remoteAddr
			req.Header.Set("X-Forwarded-For", tt.forwarded)

			got := clientIP(req)
			if got != tt.want {
				t.Fatalf("clientIP() = %q, want %q", got, tt.want)
			}
		})
	}
}

func TestIPRateLimiterEvictsOldestEntryAtCapacity(t *testing.T) {
	limiter := newIPRateLimiter(20, 40)
	limiter.maxEntries = 2

	limiter.get("192.0.2.1")
	limiter.get("192.0.2.2")
	limiter.get("192.0.2.3")

	if got := len(limiter.limiters); got != 2 {
		t.Fatalf("limiter entries = %d, want 2", got)
	}

	if _, exists := limiter.limiters["192.0.2.1"]; exists {
		t.Fatal("oldest entry was not evicted")
	}
}

func TestIPRateLimiterRemovesIdleEntries(t *testing.T) {
	limiter := newIPRateLimiter(20, 40)
	limiter.idleTimeout = time.Minute
	limiter.cleanupInterval = 0
	limiter.lastCleanup = time.Now().Add(-time.Minute)

	limiter.get("192.0.2.10")

	limiter.mu.Lock()
	limiter.limiters["192.0.2.10"].lastSeen = time.Now().Add(-2 * time.Minute)
	limiter.mu.Unlock()

	limiter.get("192.0.2.11")

	if _, exists := limiter.limiters["192.0.2.10"]; exists {
		t.Fatal("idle entry was not removed")
	}
}
