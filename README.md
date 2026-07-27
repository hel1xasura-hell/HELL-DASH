# Guild Glory Bot 🏆

A production-ready Telegram bot for managing a Free Fire esports/gaming guild:
members, glory points, attendance, custom matches, reports, and leaderboards —
all through a button-driven UI backed by PostgreSQL.

## Features

- **Member management** — add, edit, remove, search, list, export (CSV)
- **Guild Glory points** — award/deduct points, daily/weekly/monthly/lifetime
  totals, history, leaderboards
- **Attendance tracking** — present/absent/late/excused, history, percentage,
  leaderboard
- **Custom matches** — room ID/password, host, winner, runner-up, MVP, kills,
  map, mode, history
- **Join/leave logs** — automatic history whenever a member is added or removed
- **Reports** — daily, weekly, monthly, guild, member, attendance, glory
- **Admin system** — owner/admin/moderator roles, permission-gated commands
- **Polished UI** — inline keyboards, pagination, back/cancel buttons,
  confirmation dialogs — minimal typing required
- **Security** — env-based secrets, input validation, rate limiting,
  permission decorators, structured logging

## Tech Stack

- Python 3.11, `python-telegram-bot` v22
- PostgreSQL via `psycopg` (v3) — no ORM, raw SQL in `db/queries.py`
- Railway for hosting + managed Postgres
- `python-dotenv` for local environment loading

## Project Structure

```
guild-glory-bot/
├── bot.py                  # Entrypoint — wires up all handlers
├── config.py                # Environment variable loader (Settings)
├── database.py               # psycopg connection pool wrapper
├── requirements.txt
├── runtime.txt
├── Procfile
├── .env.example
├── handlers/                 # One module per feature area
│   ├── start.py
│   ├── admin.py
│   ├── members.py
│   ├── glory.py
│   ├── attendance.py
│   ├── customs.py
│   ├── leaderboard.py
│   ├── reports.py
│   └── settings.py
├── db/
│   ├── schema.sql             # Full Postgres schema (idempotent)
│   └── queries.py             # All raw SQL lives here
├── services/                  # Business logic between handlers and db
│   ├── member_service.py
│   ├── glory_service.py
│   ├── attendance_service.py
│   └── custom_service.py
├── utils/
│   ├── keyboards.py            # InlineKeyboardMarkup builders
│   ├── decorators.py            # admin_only / owner_only / rate_limit
│   ├── logger.py
│   ├── formatter.py             # Message text rendering
│   └── validation.py
└── logs/                       # Rotating log files (gitignored)
```

> **Note:** the on-disk SQL package is named `db/` (not `database/`) to avoid
> a Python import collision with the top-level `database.py` module.

## Commands

| Command | Description |
|---|---|
| `/start` | Welcome message + main menu |
| `/help` | List all commands |
| `/admin` | Admin panel (owner only) |
| `/addadmin <id> [role]` | Add an admin (owner only) |
| `/removeadmin <id>` | Remove an admin (owner only) |
| `/admins` | List all admins |
| `/addmember` | Start the add-member wizard (admin only) |
| `/removemember <uid>` | Remove a member (admin only) |
| `/editmember <uid>` | Edit a member's fields (admin only) |
| `/member <uid>` | View a member's profile |
| `/members` | List all members |
| `/search <term>` | Search members by IGN/UID/name |
| `/export` | Export the roster as CSV (admin only) |
| `/addglory <uid> <amount> [reason]` | Award/deduct glory (admin only) |
| `/glory [uid]` | Leaderboard, or one member's glory history |
| `/attendance [uid] [status]` | Mark attendance, or open the menu |
| `/custom` | Start the custom-match wizard (admin only) |
| `/leaderboard` | Combined glory/attendance/MVP leaderboard |
| `/report <type>` | Generate a report (admin only) |
| `/settings [key] [value]` | View or set guild settings (admin only) |

## Local Setup

1. **Clone and install:**
   ```bash
   git clone <your-repo-url> guild-glory-bot
   cd guild-glory-bot
   python3.11 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env: set BOT_TOKEN, OWNER_IDS, DATABASE_URL
   ```

3. **Get a bot token:** message [@BotFather](https://t.me/BotFather) on
   Telegram, run `/newbot`, and copy the token into `.env`.

4. **Get your Telegram ID:** message [@userinfobot](https://t.me/userinfobot)
   and copy your numeric ID into `OWNER_IDS`.

5. **Run a local Postgres** (or point `DATABASE_URL` at any reachable
   instance), then run the bot:
   ```bash
   python bot.py
   ```
   The schema is applied automatically on startup — no manual migration step.

## Deploying to Railway

1. **Push this repository to GitHub.**

2. **Create a new Railway project** → "Deploy from GitHub repo" → select
   your repo.

3. **Add a PostgreSQL database:** in the Railway project, click
   "+ New" → "Database" → "PostgreSQL". Railway automatically creates a
   `DATABASE_URL` variable on that plugin.

4. **Configure the bot service's variables** (Service → Variables):
   - `BOT_TOKEN` — from @BotFather
   - `OWNER_IDS` — your Telegram numeric ID(s), comma-separated
   - `DATABASE_URL` — reference the Postgres plugin's variable, e.g.
     `${{Postgres.DATABASE_URL}}`
   - Optionally override `GUILD_NAME`, `GUILD_TIMEZONE`, `GUILD_LANGUAGE`,
     `LOG_LEVEL`, `RATE_LIMIT_MAX_CALLS`, `RATE_LIMIT_WINDOW_SECONDS`,
     `PAGE_SIZE`

5. **Deploy.** Railway detects `requirements.txt` + `Procfile` and runs
   `python bot.py` as a worker process automatically. No web port is needed
   since the bot uses long polling.

6. **Verify:** check the Railway deploy logs for
   `Bot polling started.`, then message your bot on Telegram with `/start`.

### Automatic deployment on every push (optional)

`.github/workflows/deploy.yml` redeploys automatically whenever you push to
`main`, using the Railway CLI. To enable it:

1. In Railway: Project Settings → Tokens → generate a token.
2. In GitHub: repo Settings → Secrets and variables → Actions →
   New repository secret → name it `RAILWAY_TOKEN`, paste the token.
3. Push to `main` — the workflow runs `railway up` automatically.

## Security Notes

- No secrets are hardcoded anywhere; everything comes from environment
  variables (see `config.py`).
- All admin/owner commands are gated by the `@admin_only` / `@owner_only`
  decorators in `utils/decorators.py`.
- All user text input is validated in `utils/validation.py` before it
  reaches the database.
- A sliding-window rate limiter (`@rate_limit`) protects every command from
  spam/abuse.
- SQL is 100% parameterized — no string-formatted user input ever reaches
  a query (the one dynamic-column update in `db/queries.py` only accepts
  values from a hardcoded whitelist in `services/member_service.py`).

## License

This project is provided as-is for guild management purposes. Adapt freely.
