from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="RB_")

    database_url: str = "postgresql://rivalbrief@127.0.0.1:5433/rivalbrief"
    cookie_secure: bool = False          # true on EC2 behind Caddy (HTTPS)
    allowed_origins: str = "http://localhost:5190,http://127.0.0.1:5190,http://localhost:5180,http://127.0.0.1:5180"   # browser origins allowed to change data
    session_days: int = 30
    signup_open: bool = True             # false = invite-only (owners add teammates who already have accounts)
    signup_domains: str = ""             # e.g. "schbang.com"; empty = anyone may sign up
    max_competitors: int = 12
    meta_max_ads: int = 600            # per brand per build; Facebook rate-limits heavy walks
    ig_sessionid: str = ""             # Instagram session (secret: keep only in the env file)
    ig_ds_user_id: str = ""
    ig_legacy_dir: str = ""            # or: path to a partnership_ads_Insta checkout to reuse its session
    ig_days: int = 180                 # collab window on the brand's feed
    ig_max_creators: int = 40          # per brand per build; the session is block-prone
    refresh_days: int = 7              # automatic re-collection for finished workspaces
    worker_poll_seconds: float = 2.0
    user_agent: str = "RivalBriefBot/0.1 (+brand detection)"


settings = Settings()
