package config

import "testing"

func TestValidateRequiresJWTSecret(t *testing.T) {
	if err := (Config{Environment: "development"}).Validate(); err == nil {
		t.Fatal("Validate() accepted an empty JWT secret")
	}
}

func TestValidateRejectsWeakProductionJWTSecrets(t *testing.T) {
	for _, secret := range []string{
		developmentJWTSecret,
		"short-production-secret",
	} {
		if err := (Config{Environment: "production", JWTSecret: secret}).Validate(); err == nil {
			t.Errorf("Validate() accepted a weak production JWT secret")
		}
	}
}

func TestValidateAcceptsStrongProductionJWTSecret(t *testing.T) {
	config := Config{
		Environment: "production",
		JWTSecret:   "0123456789abcdef0123456789abcdef",
	}
	if err := config.Validate(); err != nil {
		t.Fatalf("Validate() rejected a strong production JWT secret: %v", err)
	}
}

func TestValidateAllowsNonemptyDevelopmentJWTSecret(t *testing.T) {
	config := Config{Environment: "development", JWTSecret: "local-secret"}
	if err := config.Validate(); err != nil {
		t.Fatalf("Validate() rejected a local development JWT secret: %v", err)
	}
}
