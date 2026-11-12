-- Fixed-window request counters (login, sign-up, site detection). Shared by every API worker.
CREATE TABLE rate_limits (
  key          text NOT NULL,
  window_start timestamptz NOT NULL,
  hits         int NOT NULL DEFAULT 1,
  PRIMARY KEY (key, window_start)
);
