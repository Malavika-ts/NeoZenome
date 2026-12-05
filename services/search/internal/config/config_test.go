package config

import "testing"

func TestValidateRejectsMissingAndKnownDefaultOpenSearchPasswords(t *testing.T) {
	for _, password := range []string{"", "AiRxOS_Admin1!"} {
		cfg := Config{OpenSearchPassword: password}
		if err := cfg.Validate(); err == nil {
			t.Fatalf("expected password %q to be rejected", password)
		}
	}
}

func TestValidateAcceptsConfiguredOpenSearchPassword(t *testing.T) {
	cfg := Config{OpenSearchPassword: "configured-secret"}
	if err := cfg.Validate(); err != nil {
		t.Fatalf("expected configured password to be accepted: %v", err)
	}
}
