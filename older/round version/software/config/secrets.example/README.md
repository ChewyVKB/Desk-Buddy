One file per service, in `~/.config/deskbuddy/secrets/`, readable only by you (`chmod 600`). Leave out what you don't use.

| File | Lines in it | Where they come from |
|---|---|---|
| `brain.env` | `ANTHROPIC_API_KEY=`, and any name you used for `api_key` in `brain.others` | console.anthropic.com |
| `phone.env` | `NTFY_TOPIC=` a long random word | make it up; subscribe to it in the ntfy app |
| `mail.env` | `MAIL_PASSWORD=` | your mail account's app password, not your normal one |
| `calendar.env` | `GOOGLE_CLIENT_ID=`, `GOOGLE_CLIENT_SECRET=`, and private links for `feeds` | Google Cloud console, OAuth client of type "Desktop app" |
| `messages.env` | `MATRIX_TOKEN=` | your Matrix account |
| `media.env` | `JELLYFIN_KEY=`, `YOUTUBE_KEY=` | Jellyfin dashboard; Google Cloud console |
| `mcp.env` | the names you used for `token` under `mcp` | that server |
| `agents.env` | `BRIDGE_KEY=` | `openssl rand -hex 24`; the same value on the bridge machine |

Each tool server reads only its own file, and the language model sees none of them.
