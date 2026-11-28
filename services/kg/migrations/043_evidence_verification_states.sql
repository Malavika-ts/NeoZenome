-- Preserve unknown/unverified evidence explicitly. This migration does not
-- change existing evidence rows or infer verification status.

ALTER TABLE evidence_sources
  ALTER COLUMN is_current DROP NOT NULL,
  ALTER COLUMN is_current SET DEFAULT NULL;

ALTER TABLE evidence_extractions
  DROP CONSTRAINT IF EXISTS evidence_extractions_validation_status_check,
  ADD CONSTRAINT evidence_extractions_validation_status_check
    CHECK (validation_status IN ('unverified', 'validated', 'provisional', 'flagged'));

ALTER TABLE evidence_observations_rich
  DROP CONSTRAINT IF EXISTS evidence_observations_rich_observation_state_check,
  ADD CONSTRAINT evidence_observations_rich_observation_state_check
    CHECK (observation_state IN (
      'unverified',
      'POSITIVE',
      'NEGATIVE',
      'NEUTRAL',
      'UNKNOWN',
      'INSUFFICIENT_EVIDENCE',
      'CONFLICTING_EVIDENCE',
      'AI_INFERENCE',
      'VERIFIED_FACT'
    ));

ALTER TABLE evidence_claims
  DROP CONSTRAINT IF EXISTS evidence_claims_epistemic_status_check,
  ADD CONSTRAINT evidence_claims_epistemic_status_check
    CHECK (epistemic_status IN (
      'unverified',
      'POSITIVE',
      'NEGATIVE',
      'NEUTRAL',
      'UNKNOWN',
      'INSUFFICIENT_EVIDENCE',
      'CONFLICTING_EVIDENCE',
      'AI_INFERENCE',
      'VERIFIED_FACT'
    ));
