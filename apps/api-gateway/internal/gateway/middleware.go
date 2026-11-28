package gateway

import (
	"encoding/json"
	"log/slog"
	"net"
	"net/http"
	"strings"
	"sync"
	"time"

	"github.com/golang-jwt/jwt/v5"
	"golang.org/x/time/rate"
)

type apiError struct {
	Code    string `json:"code"`
	Message string `json:"message"`
}

func writeJSONError(w http.ResponseWriter, status int, code, message string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(apiError{Code: code, Message: message})
}

// requestLogger logs method, path, status, and latency for every request.
func requestLogger(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		sw := &statusWriter{ResponseWriter: w, status: http.StatusOK}
		next.ServeHTTP(sw, r)
		slog.Info("request",
			"method", r.Method,
			"path", r.URL.Path,
			"status", sw.status,
			"duration_ms", time.Since(start).Milliseconds(),
		)
	})
}

type statusWriter struct {
	http.ResponseWriter
	status int
}

func (w *statusWriter) WriteHeader(status int) {
	w.status = status
	w.ResponseWriter.WriteHeader(status)
}

// ipLimiterEntry tracks a client's limiter and last activity.
type ipLimiterEntry struct {
	limiter  *rate.Limiter
	lastSeen time.Time
}

// ipRateLimiter applies a per-client-IP token bucket with bounded storage.
type ipRateLimiter struct {
	mu              sync.Mutex
	limiters        map[string]*ipLimiterEntry
	rps             rate.Limit
	burst           int
	maxEntries      int
	idleTimeout     time.Duration
	cleanupInterval time.Duration
	lastCleanup     time.Time
}

func newIPRateLimiter(rps float64, burst int) *ipRateLimiter {
	return &ipRateLimiter{
		limiters:        make(map[string]*ipLimiterEntry),
		rps:             rate.Limit(rps),
		burst:           burst,
		maxEntries:      10000,
		idleTimeout:     10 * time.Minute,
		cleanupInterval: time.Minute,
		lastCleanup:     time.Now(),
	}
}

func (l *ipRateLimiter) get(ip string) *rate.Limiter {
	now := time.Now()

	l.mu.Lock()
	defer l.mu.Unlock()

	if entry, ok := l.limiters[ip]; ok {
		entry.lastSeen = now
		return entry.limiter
	}

	// Periodically remove clients that have been idle for too long.
	if now.Sub(l.lastCleanup) >= l.cleanupInterval {
		for key, entry := range l.limiters {
			if now.Sub(entry.lastSeen) >= l.idleTimeout {
				delete(l.limiters, key)
			}
		}
		l.lastCleanup = now
	}

	// Enforce a hard memory bound by evicting the least recently used entry.
	if len(l.limiters) >= l.maxEntries {
		oldestIP := ""
		var oldestTime time.Time

		for key, entry := range l.limiters {
			if oldestIP == "" || entry.lastSeen.Before(oldestTime) {
				oldestIP = key
				oldestTime = entry.lastSeen
			}
		}

		if oldestIP != "" {
			delete(l.limiters, oldestIP)
		}
	}

	limiter := rate.NewLimiter(l.rps, l.burst)
	l.limiters[ip] = &ipLimiterEntry{
		limiter:  limiter,
		lastSeen: now,
	}

	return limiter
}
func (l *ipRateLimiter) middleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ip := clientIP(r)
		if !l.get(ip).Allow() {
			writeJSONError(w, http.StatusTooManyRequests, "rate_limited", "too many requests")
			return
		}
		next.ServeHTTP(w, r)
	})
}

func clientIP(r *http.Request) string {
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err == nil && host != "" {
		return host
	}
	return r.RemoteAddr
}

// jwtAuth validates the Bearer token on every request except paths in
// publicPaths (health checks and the login/register endpoints).
func jwtAuth(secret string, publicPaths []string) func(http.Handler) http.Handler {
	isPublic := func(path string) bool {
		for _, p := range publicPaths {
			if path == p {
				return true
			}
		}
		return false
	}

	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if isPublic(r.URL.Path) {
				next.ServeHTTP(w, r)
				return
			}

			authHeader := r.Header.Get("Authorization")
			if !strings.HasPrefix(authHeader, "Bearer ") {
				writeJSONError(w, http.StatusUnauthorized, "unauthorized", "missing bearer token")
				return
			}
			tokenStr := strings.TrimPrefix(authHeader, "Bearer ")

			token, err := jwt.Parse(tokenStr, func(t *jwt.Token) (interface{}, error) {
				return []byte(secret), nil
			}, jwt.WithValidMethods([]string{"HS256"}))
			if err != nil || !token.Valid {
				writeJSONError(w, http.StatusUnauthorized, "unauthorized", "invalid or expired token")
				return
			}

			// Strip caller-controlled scope headers before forwarding claims-derived
			// identity to tenant-aware downstream services.
			r.Header.Del("X-Authenticated-Organization-ID")
			r.Header.Del("X-Authenticated-Workspace-ID")
			if claims, ok := token.Claims.(jwt.MapClaims); ok {
				if organization, ok := claimString(claims, "organization_id", "organizationId"); ok {
					r.Header.Set("X-Authenticated-Organization-ID", organization)
				}
				if workspace, ok := claimString(claims, "workspace_id", "workspaceId"); ok {
					r.Header.Set("X-Authenticated-Workspace-ID", workspace)
				}
			}

			next.ServeHTTP(w, r)
		})
	}
}

func claimString(claims jwt.MapClaims, names ...string) (string, bool) {
	for _, name := range names {
		if value, ok := claims[name].(string); ok && value != "" {
			return value, true
		}
	}
	return "", false
}
